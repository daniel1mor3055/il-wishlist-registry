import type { NextResponse } from "next/server";
import { apiFetch } from "@/lib/bff";
import { setSessionToken } from "@/lib/owner";
import { redirectTo } from "@/lib/redirect";

/** Accepting an invite sets the session cookie, the same way a magic link does. */
export async function POST(request: Request): Promise<NextResponse> {
  const form = await request.formData();
  const token = form.get("token");
  const keep = form.get("keep");
  const failed = redirectTo("/editor/invite?expired=1", 303);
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
  return redirectTo(dest, 303);
}
