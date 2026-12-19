import assert from "node:assert/strict";
import test from "node:test";
import * as Sentry from "@sentry/node";
import { captureRequestError, initSentry, scrubEvent, sentryOptions } from "../src/lib/sentry.ts";

const ip = "203.0.113.9";
const email = "noa.sentinel@example.com";
const guestName = "Avigail Sentinelson";
const slug = "sentinel-slug-4471";
const token = "sentinel-token-9f2c";
const query = "sentinel-query";
const url = `https://web.example.invalid/r/${slug}?token=${token}&q=${query}`;

function assertNoSentinels(data) {
  const text = JSON.stringify(data);
  for (const sentinel of [ip, email, guestName, slug, token, query]) {
    assert.ok(!text.includes(sentinel), `${sentinel} leaked`);
  }
}

const frame = {
  filename: "/app/apps/web/.next/server/chunks/route.js",
  module: "route",
  function: "reserve",
  lineno: 12,
  colno: 4,
  in_app: true,
  abs_path: url,
  vars: { email, guestName },
};

test("D75, D76: a blank DSN leaves Sentry inert", () => {
  initSentry("  ");
  assert.equal(Sentry.isInitialized(), false);
});

test("D75, D76: only method, status, exception type and frame locations survive", () => {
  const event = scrubEvent({
    message: `${guestName} <${email}>`,
    logentry: { message: url, params: [token] },
    request: {
      method: "POST",
      url,
      query_string: query,
      headers: { cookie: token },
      data: guestName,
    },
    contexts: {
      response: { status_code: 503, headers: { "set-cookie": token } },
      trace: { data: { "http.url": url } },
    },
    exception: {
      values: [
        {
          type: "TypeError",
          value: `${email} ${url}`,
          mechanism: { type: "generic", handled: false, data: { url } },
          stacktrace: { frames: [frame] },
        },
      ],
    },
    threads: { values: [{ name: slug }] },
    breadcrumbs: [{ category: "fetch", data: { url } }],
    transaction: `/r/${slug}`,
    tags: { routePath: url },
    extra: { token },
    user: { ip_address: ip, email },
    fingerprint: [slug],
    sdkProcessingMetadata: { dynamicSamplingContext: { transaction: url } },
  });

  assertNoSentinels(event);
  assert.deepEqual(event.request, { method: "POST" });
  assert.deepEqual(event.contexts, { response: { status_code: 503 } });
  assert.deepEqual(JSON.parse(JSON.stringify(event.exception.values)), [
    {
      type: "TypeError",
      mechanism: { type: "generic", handled: false },
      stacktrace: {
        frames: [
          {
            filename: frame.filename,
            module: "route",
            function: "reserve",
            lineno: 12,
            colno: 4,
            in_app: true,
          },
        ],
      },
    },
  ]);
});

test("D75, D76: an unknown method or non-numeric status is dropped, a bare message redacted", () => {
  const event = scrubEvent({
    request: { method: email, url },
    contexts: { response: { status_code: slug } },
    message: url,
  });

  assertNoSentinels(event);
  assert.equal(event.request, undefined);
  assert.equal(event.contexts, undefined);
  assert.equal(event.message, "[redacted]");
});

test("D75, D76: the request error envelope carries no request data", async () => {
  const envelopes = [];
  Sentry.init({
    ...sentryOptions("https://public@sentry.example.invalid/1"),
    defaultIntegrations: false,
    sendClientReports: false,
    transport: () => ({
      send: async (envelope) => {
        envelopes.push(envelope);
        return { statusCode: 200 };
      },
      flush: async () => true,
    }),
  });
  try {
    Sentry.withScope((scope) => {
      scope.setUser({ email, ip_address: ip });
      scope.setTag("slug", slug);
      scope.setExtra("query", query);
      scope.addBreadcrumb({ category: "fetch", data: { url } });
      captureRequestError(
        new TypeError(`${guestName} ${url}`),
        { method: "GET", path: `/r/${slug}?token=${token}`, headers: { "x-forwarded-for": ip } },
        { routerKind: "App Router", routePath: "/r/[slug]", routeType: "render" },
      );
    });
    await Sentry.flush(1000);
  } finally {
    await Sentry.close(1000);
  }

  assertNoSentinels(envelopes);
  assert.equal(envelopes.length, 1);
  const [, items] = envelopes[0];
  assert.equal(items.length, 1);
  const [, event] = items[0];
  assert.deepEqual(event.request, { method: "GET" });
  assert.equal(event.exception.values[0].type, "TypeError");
  assert.ok(event.exception.values[0].stacktrace.frames.some((f) => f.function && f.lineno));
});
