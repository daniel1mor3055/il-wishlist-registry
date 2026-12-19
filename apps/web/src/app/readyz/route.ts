import { logOpsError } from "@/lib/ops";
import { apiHeaders, apiOrigin } from "@/lib/upstream";

export const dynamic = "force-dynamic";

const TIMEOUT_MS = 2_500;
// Longer than the timeout, so concurrent probes always share the one in flight.
const REUSE_MS = 5_000;

let probe: Promise<boolean> | undefined;
let reuseUntil = 0;

async function apiReady(): Promise<boolean> {
  try {
    const response = await fetch(`${apiOrigin()}/health/ready`, {
      headers: apiHeaders(),
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return response.ok && (await response.json())?.status === "ok";
  } catch {
    return false;
  }
}

async function check(): Promise<boolean> {
  const ok = await apiReady();
  if (!ok) logOpsError("readiness_failed");
  return ok;
}

export async function GET() {
  const now = Date.now();
  if (!probe || now >= reuseUntil) {
    reuseUntil = now + REUSE_MS;
    probe = check();
  }
  const ok = await probe;
  return Response.json(
    { ok },
    { status: ok ? 200 : 503, headers: { "Cache-Control": "no-store" } },
  );
}
