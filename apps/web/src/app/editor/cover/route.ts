import { revalidatePath } from "next/cache";
import { NextResponse } from "next/server";
import { apiFetch, proxyImage } from "@/lib/bff";
import { readSessionToken } from "@/lib/owner";
import type { OwnerRegistry } from "@/lib/types";

/** The API caps the file at 10MB; the rest is multipart overhead. */
const MAX_UPLOAD_BYTES = 12 * 1024 * 1024;

function refusal(code: string, status: number): NextResponse {
  return NextResponse.json({ detail: { code } }, { status });
}

// Absent Origin stays allowed: older same-origin form posts omit it; the session cookie is SameSite=Lax.
function crossOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  if (!origin) return false;
  let originHost: string;
  try {
    originHost = new URL(origin).host;
  } catch {
    return true;
  }
  const raw =
    request.headers.get("x-forwarded-host") ?? request.headers.get("host") ?? "";
  const host = raw.split(",")[0]?.trim() ?? "";
  return originHost.toLowerCase() !== host.toLowerCase();
}

/** Owner preview, including an unpublished list (D30). */
export async function GET(request: Request) {
  const token = await readSessionToken();
  if (!token) return refusal("not_signed_in", 401);
  const version = new URL(request.url).searchParams.get("v");
  const query = version ? `?v=${encodeURIComponent(version)}` : "";
  const upstream = await apiFetch(`/api/v1/me/registry/cover${query}`, {
    method: "GET",
    headers: { "X-Session-Token": token },
  });
  return proxyImage(upstream);
}

/**
 * The couple's photo upload. A route handler rather than a server action so
 * the server action body limit can stay at its 1MB default.
 */
export async function POST(request: Request) {
  if (crossOrigin(request)) return refusal("cross_origin", 403);
  const token = await readSessionToken();
  if (!token) return refusal("not_signed_in", 401);

  const length = request.headers.get("content-length");
  if (length === null || Number(length) > MAX_UPLOAD_BYTES) {
    return refusal("cover_too_large", 413);
  }

  const form = await request.formData().catch(() => null);
  const file = form?.get("file");
  if (!(file instanceof Blob) || file.size === 0) return refusal("cover_bad_type", 415);

  const body = new FormData();
  const name = file instanceof File && file.name ? file.name : "cover.jpg";
  body.set("file", file, name);
  const upstream = await apiFetch("/api/v1/me/registry/cover", {
    method: "PUT",
    headers: { "X-Session-Token": token },
    body,
  });
  if (upstream.status === 401) return refusal("not_signed_in", 401);

  const payload = (await upstream.json().catch(() => null)) as
    (OwnerRegistry & { detail?: { code?: string } }) | null;
  if (!upstream.ok || !payload?.cover) {
    return refusal(
      payload?.detail?.code ?? "server_error",
      upstream.ok ? 502 : upstream.status,
    );
  }
  revalidatePath("/editor/story");
  revalidatePath("/editor/preview");
  revalidatePath("/editor/share");
  revalidatePath(`/r/${payload.slug}`);
  return NextResponse.json({ cover: payload.cover });
}
