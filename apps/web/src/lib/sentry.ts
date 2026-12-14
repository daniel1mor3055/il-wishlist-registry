import * as Sentry from "@sentry/node";
import type { Breadcrumb, ErrorEvent } from "@sentry/node";
import type { Instrumentation } from "next";

// Server-only: imported from instrumentation.ts in the nodejs runtime, and only when SENTRY_DSN is set.
export function initSentry(dsn: string): void {
  Sentry.init({
    dsn,
    environment: process.env.RAILWAY_ENVIRONMENT_NAME ?? process.env.NODE_ENV,
    release: process.env.RAILWAY_GIT_COMMIT_SHA,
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
    beforeBreadcrumb: scrubBreadcrumb,
  });
}

export function captureRequestError(
  ...[error, request, context]: Parameters<Instrumentation.onRequestError>
): void {
  Sentry.withScope((scope) => {
    scope.setTags({ routeType: context.routeType, routePath: context.routePath });
    scope.addEventProcessor((event) => ({
      ...event,
      request: { method: request.method, url: withoutToken(request.path) },
    }));
    Sentry.captureException(error);
  });
}

export function scrubEvent(event: ErrorEvent): ErrorEvent {
  delete event.user;
  if (event.request) {
    const { method, url } = event.request;
    event.request = { method, url: url === undefined ? undefined : withoutToken(url) };
  }
  if (event.contexts?.response) {
    event.contexts.response = { status_code: event.contexts.response.status_code };
  }
  for (const section of [event.exception, event.threads]) {
    for (const value of section?.values ?? []) {
      for (const frame of value.stacktrace?.frames ?? []) delete frame.vars;
    }
  }
  event.breadcrumbs = event.breadcrumbs?.flatMap((crumb) => scrubBreadcrumb(crumb) ?? []);
  return event;
}

export function scrubBreadcrumb(crumb: Breadcrumb): Breadcrumb | null {
  if (crumb.category === "console") return null;
  if ((crumb.type === "http" || crumb.category === "fetch") && crumb.data) {
    const data = { ...crumb.data };
    for (const key of ["http.query", "http.fragment", "url.query", "url.fragment"])
      delete data[key];
    for (const key of ["url", "url.full", "http.url"]) {
      if (typeof data[key] === "string") data[key] = data[key].split(/[?#]/, 1)[0];
    }
    return { ...crumb, data };
  }
  return crumb;
}

function withoutToken(url: string): string {
  const [hashless] = url.split("#", 1);
  const start = hashless.indexOf("?");
  if (start === -1) return hashless;
  const params = new URLSearchParams(hashless.slice(start + 1));
  for (const key of [...params.keys()]) {
    if (key.toLowerCase().includes("token")) params.delete(key);
  }
  const query = params.toString();
  return hashless.slice(0, start) + (query ? `?${query}` : "");
}
