import { headers } from "next/headers";
import { NextResponse } from "next/server";
import { logOpsError } from "@/lib/ops";
import { apiHeaders, apiOrigin } from "@/lib/upstream";

const GUEST_UPSTREAM_TIMEOUT_MS = 8_000;

/**
 * The browser's only door to the API: status and body pass straight through,
 * so there is one contract rather than two.
 */
export async function apiFetch(path: string, init: RequestInit): Promise<Response> {
  return fetch(`${apiOrigin()}${path}`, {
    ...init,
    headers: apiHeaders(init.headers),
    cache: "no-store",
  });
}

function guestUnavailable(): NextResponse {
  logOpsError("guest_upstream_unavailable");
  return NextResponse.json({ detail: { code: "upstream_unavailable" } }, { status: 503 });
}

/**
 * `apiFetch` for the guest `/bff` routes: relays the visitor IP for the API's
 * hourly caps, and turns a slow or unreachable API into a coded 503.
 */
export async function guestFetch(path: string, init: RequestInit): Promise<Response> {
  const forwarded = new Headers(init.headers);
  // Railway's edge overwrites X-Real-IP; X-Forwarded-For is also filled in by `next dev`.
  const ip = (await headers()).get("x-real-ip");
  if (ip) forwarded.set("X-Client-IP", ip);
  try {
    return await apiFetch(path, {
      ...init,
      headers: forwarded,
      signal: AbortSignal.timeout(GUEST_UPSTREAM_TIMEOUT_MS),
    });
  } catch {
    return guestUnavailable();
  }
}

/** Mirrors an upstream response, JSON body and status included. */
export async function passThrough(upstream: Response): Promise<NextResponse> {
  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204 });
  }
  let body: string;
  try {
    body = await upstream.text();
  } catch {
    return guestUnavailable();
  }
  return new NextResponse(body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
    },
  });
}

/** Image bytes, including the cache header the API set. */
export async function proxyImage(upstream: Response): Promise<NextResponse> {
  const headers = new Headers();
  const type = upstream.headers.get("content-type");
  if (type) headers.set("content-type", type);
  const cache = upstream.headers.get("cache-control");
  if (cache) headers.set("cache-control", cache);
  const body = upstream.status === 204 ? null : await upstream.arrayBuffer();
  return new NextResponse(body, { status: upstream.status, headers });
}

/** The one error the BFF raises on its own: no cookie means no hold to act on. */
export function noGuestCookie(): NextResponse {
  return NextResponse.json(
    { detail: { code: "reservation_not_found" } },
    { status: 404 },
  );
}
