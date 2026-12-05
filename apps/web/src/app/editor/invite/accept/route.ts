import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/bff";
import { setSessionToken } from "@/lib/owner";

/** Accepting an invite sets the session cookie, the same way a magic link does. */
export async function POST(request: Request): Promise<NextResponse> {
  const form = await request.formData();
  const token = form.get("token");
  const keep = form.get("keep");
  const failed = NextResponse.redirect(new URL("/editor/invite?expired=1", request.url), {
    status: 303,
  });
  if (typeof token !== "string" || (keep !== "theirs" && keep !== "mine")) return failed;

  const response = await apiFetch(
    `/api/v1/auth/invites/${encodeURIComponent(token)}/accept`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ keep }),
    },
  );
  if (!response.ok) return failed;

  const body = await response.json();
  await setSessionToken(body.sessionToken);
  const dest = body.hasRegistry ? "/editor" : "/editor/new";
  return NextResponse.redirect(new URL(dest, request.url), { status: 303 });
}
