import type { Instrumentation } from "next";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs" && process.env.SENTRY_DSN) {
    const { initSentry } = await import("./lib/sentry");
    initSentry(process.env.SENTRY_DSN);
  }
}

export const onRequestError: Instrumentation.onRequestError = async (...args) => {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { logOpsError } = await import("./lib/ops");
  logOpsError("web_request_error");
  if (process.env.SENTRY_DSN) {
    const { captureRequestError } = await import("./lib/sentry");
    captureRequestError(...args);
  }
};
