import { NextResponse } from "next/server";
import { apiFetch, proxyImage } from "@/lib/bff";
import { readSessionToken } from "@/lib/owner";

/** Owner preview, including an unpublished list (D30). */
export async function GET(request: Request) {
  const token = await readSessionToken();
  if (!token) {
    return NextResponse.json({ detail: { code: "not_signed_in" } }, { status: 401 });
  }
  const version = new URL(request.url).searchParams.get("v");
  const query = version ? `?v=${encodeURIComponent(version)}` : "";
  const upstream = await apiFetch(`/api/v1/me/registry/cover${query}`, {
    method: "GET",
    headers: { "X-Session-Token": token },
  });
  return proxyImage(upstream);
}
