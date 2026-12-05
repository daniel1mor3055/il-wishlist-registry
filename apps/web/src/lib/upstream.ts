// Read lazily: `next build` runs with NODE_ENV=production and no runtime env.
function required(name: "API_INTERNAL_URL" | "INTERNAL_API_KEY"): string | undefined {
  const value = process.env[name];
  if (!value && process.env.NODE_ENV === "production") {
    throw new Error(`${name} is not set; the web app cannot reach the API in production`);
  }
  return value;
}

export function apiOrigin(): string {
  return required("API_INTERNAL_URL") ?? "http://localhost:8000";
}

// Never import from a "use client" module: the key must stay out of the browser bundle.
export function apiHeaders(init?: HeadersInit): Headers {
  const headers = new Headers(init);
  const key = required("INTERNAL_API_KEY");
  if (key) headers.set("X-Internal-Key", key);
  return headers;
}
