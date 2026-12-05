import { NextResponse } from "next/server";
import { API_ORIGIN, apiHeaders } from "@/lib/upstream";

/**
 * The browser's only door to the API: status and body pass straight through,
 * so there is one contract rather than two.
 */
export async function apiFetch(path: string, init: RequestInit): Promise<Response> {
  return fetch(`${API_ORIGIN}${path}`, {
    ...init,
    headers: apiHeaders(init.headers),
    cache: "no-store",
  });
}

/** Mirrors an upstream response, JSON body and status included. */
export async function passThrough(upstream: Response): Promise<NextResponse> {
  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204 });
  }
  const body = await upstream.text();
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
