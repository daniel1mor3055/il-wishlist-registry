export const API_ORIGIN = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

// Never import from a "use client" module: the key must stay out of the browser bundle.
export function apiHeaders(init?: HeadersInit): Headers {
  const headers = new Headers(init);
  const key = process.env.INTERNAL_API_KEY;
  if (key) headers.set("X-Internal-Key", key);
  return headers;
}
