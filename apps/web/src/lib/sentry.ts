import * as Sentry from "@sentry/node";
import type { ErrorEvent, Exception, NodeOptions } from "@sentry/node";
import type { Instrumentation } from "next";

const methods = new Set(["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]);
const mechanismKeys = [
  "type",
  "handled",
  "synthetic",
  "source",
  "exception_id",
  "parent_id",
  "is_exception_group",
] as const;
const frameKeys = [
  "filename",
  "module",
  "function",
  "lineno",
  "colno",
  "in_app",
  "pre_context",
  "context_line",
  "post_context",
] as const;

// Server-only: imported from instrumentation.ts in the nodejs runtime, and only when SENTRY_DSN is set.
export function sentryOptions(dsn: string): NodeOptions {
  return {
    dsn,
    environment: process.env.RAILWAY_ENVIRONMENT_NAME ?? process.env.NODE_ENV,
    release: process.env.RAILWAY_GIT_COMMIT_SHA,
    // No http, console or request-data integrations: they collect URLs and breadcrumbs.
    defaultIntegrations: [
      Sentry.linkedErrorsIntegration(),
      Sentry.dedupeIntegration(),
      Sentry.onUncaughtExceptionIntegration(),
      Sentry.onUnhandledRejectionIntegration(),
    ],
    maxBreadcrumbs: 0,
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      graphQL: { document: false, variables: false },
      genAI: { inputs: false, outputs: false },
      mcp: { inputs: false, outputs: false },
      databaseQueryData: false,
      queues: false,
      stackFrameVariables: false,
    },
    beforeSend: scrubEvent,
    // Transactions are named after URLs and routes.
    beforeSendTransaction: () => null,
  };
}

export function initSentry(dsn: string): void {
  if (dsn.trim()) Sentry.init(sentryOptions(dsn.trim()));
}

export function captureRequestError(
  ...[error, request]: Parameters<Instrumentation.onRequestError>
): void {
  Sentry.withScope((scope) => {
    scope.addEventProcessor((event) => ({
      ...event,
      request: { method: request.method },
    }));
    Sentry.captureException(error);
  });
}

function pick<T extends object, K extends keyof T>(
  source: T,
  keys: readonly K[],
): Pick<T, K> {
  return Object.fromEntries(
    keys.filter((key) => key in source).map((key) => [key, source[key]]),
  ) as Pick<T, K>;
}

function scrubException({ type, module, mechanism, stacktrace }: Exception): Exception {
  return {
    type,
    module,
    mechanism: mechanism && pick(mechanism, mechanismKeys),
    stacktrace: stacktrace?.frames && {
      frames: stacktrace.frames.map((frame) => pick(frame, frameKeys)),
    },
  };
}

/** Rebuilds the event from an allowlist: no URL, query, user, extra, tags or breadcrumbs. */
export function scrubEvent(event: ErrorEvent): ErrorEvent {
  const { event_id, timestamp, platform, level, logger, environment, release, sdk } =
    event;
  const safe: ErrorEvent = {
    type: undefined,
    event_id,
    timestamp,
    platform,
    level,
    logger,
    environment,
    release,
    sdk,
  };
  const method = event.request?.method;
  if (method && methods.has(method)) safe.request = { method };
  const status = event.contexts?.response?.status_code;
  if (Number.isInteger(status)) safe.contexts = { response: { status_code: status } };
  const values = event.exception?.values;
  if (values?.length) safe.exception = { values: values.map(scrubException) };
  else safe.message = "[redacted]";
  return safe;
}
