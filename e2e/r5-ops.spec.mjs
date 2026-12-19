import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { expect, test } from "@playwright/test";
import ts from "typescript";
import { MAIN } from "./guest.mjs";

/**
 * R5. Ops signals from the web process (D76): a public readiness verdict that hides
 * the private API behind it (D70), and URLs that never leak as a referrer.
 */
test.describe("R5 ops", () => {
  test("D70, D76: /readyz answers only the verdict, uncached", async ({ request }) => {
    const response = await request.get("/readyz");
    expect(response.status()).toBe(200);
    expect(await response.text()).toBe('{"ok":true}');
    const headers = response.headers();
    expect(headers["cache-control"]).toContain("no-store");
    expect(headers["referrer-policy"]).toBe("no-referrer");
    expect(headers["x-internal-key"]).toBeUndefined();
  });

  test("D76: sign-in, invite and registry URLs send no referrer", async ({ request }) => {
    for (const path of [
      "/editor/session?token=sample",
      "/editor/enter/continue?token=sample",
      "/editor/invite?token=sample",
      MAIN,
    ]) {
      const response = await request.get(path, { maxRedirects: 0 });
      expect(response.status()).toBeLessThan(400);
      expect(response.headers()["referrer-policy"]).toBe("no-referrer");
    }
  });

  // The failure path runs the route in-process so the shared API never has to stop.
  test("D70, D76: a failing API coalesces into one probe and leaks nothing", async () => {
    const env = {
      NODE_ENV: "production",
      API_INTERNAL_URL: "http://api.invalid",
      INTERNAL_API_KEY: "private-key",
      REGISTRY_OTLP_ENDPOINT: "https://collector.invalid/otlp/",
      REGISTRY_OTLP_AUTHORIZATION: "Basic dGVzdDp0ZXN0",
    };
    const calls = [];
    const logs = [];
    const modules = { "server-only": {} };
    const load = (path) => {
      const source = readFileSync(new URL(`../apps/web/src/${path}.ts`, import.meta.url), "utf8");
      const { outputText } = ts.transpileModule(source, {
        compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
      });
      const exports = {};
      runInNewContext(outputText, {
        exports,
        require: (id) => modules[id],
        process: { env },
        console: { log: (line) => logs.push(JSON.parse(line)) },
        fetch: async (url, init) => {
          calls.push({ url: String(url), ...init });
          return Response.json({ status: "unavailable", detail: "private-detail" }, { status: 503 });
        },
        URL,
        Headers,
        Response,
        AbortSignal,
      });
      return exports;
    };
    modules["@/lib/upstream"] = load("lib/upstream");
    modules["@/lib/ops"] = load("lib/ops");
    const { GET } = load("app/readyz/route");

    for (const response of await Promise.all([GET(), GET()])) {
      expect(response.status).toBe(503);
      expect(await response.text()).toBe('{"ok":false}');
      expect(response.headers.get("cache-control")).toBe("no-store");
    }

    const [probe, delivery, ...rest] = calls;
    expect(rest).toEqual([]);
    expect(probe.url).toBe("http://api.invalid/health/ready");
    expect(probe.headers.get("x-internal-key")).toBe(env.INTERNAL_API_KEY);
    expect(logs).toEqual([{ level: "error", code: "readiness_failed" }]);

    expect(delivery.url).toBe("https://collector.invalid/otlp/v1/logs");
    expect(delivery.headers.authorization).toBe(env.REGISTRY_OTLP_AUTHORIZATION);
    expect(delivery.redirect).toBe("error");
    expect(delivery.body).not.toMatch(/private-|dGVzdDp0ZXN0|api\.invalid/);
    const [{ resource, scopeLogs }] = JSON.parse(delivery.body).resourceLogs;
    expect(resource.attributes).toContainEqual({
      key: "service.name",
      value: { stringValue: "registry-web" },
    });
    expect(scopeLogs[0].logRecords[0].body).toEqual({ stringValue: "readiness_failed" });
  });
});
