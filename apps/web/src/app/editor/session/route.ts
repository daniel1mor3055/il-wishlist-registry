import type { NextResponse } from "next/server";
import { apiFetch } from "@/lib/bff";
import { setSessionToken } from "@/lib/owner";
import { redirectTo } from "@/lib/redirect";

/**
 * GET never spends the token: mail scanners prefetch links.
 * POST from the continue page spends it and sets the session cookie.
 */
export async function GET(request: Request): Promise<NextResponse> {
  const token = new URL(request.url).searchParams.get("token");
  if (!token) return redirectTo("/editor/enter?dead=1", 307);
  return redirectTo(`/editor/enter/continue?token=${encodeURIComponent(token)}`, 307);
}

export async function POST(request: Request): Promise<NextResponse> {
  const token = (await request.formData()).get("token");
  const dead = redirectTo("/editor/enter?dead=1", 303);
  if (typeof token !== "string" || !token) return dead;

  const response = await apiFetch("/api/v1/auth/session", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!response.ok) return dead;

  const body = await response.json();
  await setSessionToken(body.sessionToken);
  // No list yet: the wizard is the first screen.
  return redirectTo(body.hasRegistry ? "/editor" : "/editor/new", 303);
}
