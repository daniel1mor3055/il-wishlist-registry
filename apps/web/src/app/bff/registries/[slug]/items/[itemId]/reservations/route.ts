import type { NextRequest } from "next/server";
import { guestFetch, passThrough } from "@/lib/bff";
import { ensureGuestId } from "@/lib/guest";

/**
 * Hold units of an item. The first write a guest makes, so it mints the cookie.
 *
 * Forwards `quantity`. The client idempotency key makes a retry replay the batch.
 */
export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ slug: string; itemId: string }> },
) {
  const { slug, itemId } = await params;
  const guestId = await ensureGuestId(slug);
  const payload = await request.text();
  const headers: Record<string, string> = {
    "X-Guest-Id": guestId,
    "Idempotency-Key": request.headers.get("Idempotency-Key") ?? crypto.randomUUID(),
  };
  if (payload) {
    headers["content-type"] = request.headers.get("content-type") ?? "application/json";
  }

  const upstream = await guestFetch(
    `/api/v1/public/registries/${encodeURIComponent(slug)}/items/${encodeURIComponent(itemId)}/reservations`,
    {
      method: "POST",
      headers,
      body: payload || undefined,
    },
  );

  return passThrough(upstream);
}
