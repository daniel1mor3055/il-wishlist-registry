import "server-only";

type Code = "web_request_error" | "guest_upstream_unavailable" | "readiness_failed";

const DEDUPE_MS = 10_000;
const quietUntil = new Map<Code, number>();

function otlpLogsUrl(): string | undefined {
  const endpoint = process.env.REGISTRY_OTLP_ENDPOINT?.trim().replace(/\/+$/, "");
  if (!endpoint) return undefined;
  const url = new URL(endpoint);
  const loopback =
    process.env.NODE_ENV !== "production" &&
    url.protocol === "http:" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (url.protocol !== "https:" && !loopback) return undefined;
  if (url.username || url.password || url.search || url.hash) return undefined;
  return `${endpoint}/v1/logs`;
}

async function exportLog(code: Code, now: number): Promise<void> {
  const authorization = process.env.REGISTRY_OTLP_AUTHORIZATION?.trim();
  const url = authorization ? otlpLogsUrl() : undefined;
  if (!url || !authorization) return;
  const resource = {
    attributes: [
      { key: "service.name", value: { stringValue: "registry-web" } },
      {
        key: "deployment.environment.name",
        value: {
          stringValue:
            process.env.RAILWAY_ENVIRONMENT_NAME ?? process.env.NODE_ENV ?? "unknown",
        },
      },
    ],
  };
  const record = {
    timeUnixNano: `${now}000000`,
    severityNumber: 17,
    severityText: "ERROR",
    body: { stringValue: code },
  };
  const response = await fetch(url, {
    method: "POST",
    headers: { authorization, "content-type": "application/json" },
    body: JSON.stringify({
      resourceLogs: [{ resource, scopeLogs: [{ logRecords: [record] }] }],
    }),
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(2_000),
  });
  await response.body?.cancel();
}

// Carries only the code: nothing from the request or the error may reach stdout or the collector.
export function logOpsError(code: Code): void {
  const now = Date.now();
  if (now < (quietUntil.get(code) ?? 0)) return;
  quietUntil.set(code, now + DEDUPE_MS);
  console.log(JSON.stringify({ level: "error", code }));
  exportLog(code, now).catch(() => {});
}
