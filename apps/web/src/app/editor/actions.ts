"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { apiFetch } from "@/lib/bff";
import {
  CATALOG_PAGE_SIZE,
  catalogApiQuery,
  type CatalogFilters,
} from "@/lib/catalog-query";
import { errorCopy } from "@/lib/copy";
import { clearSessionToken, ownerFetch, readSessionToken } from "@/lib/owner";
import type {
  CatalogPage,
  CatalogResolve,
  Cover,
  OwnerItem,
  OwnerRegistry,
} from "@/lib/types";

/**
 * Every write the editor makes.
 *
 * Server actions rather than `/bff` route handlers, which is the one place this
 * app uses two patterns for the same job. The reason: the guest surface writes
 * from inside a client component that holds optimistic state, so it needs a URL
 * to fetch; the editor is forms and navigation, where an action is the whole
 * mechanism and there is no client state to keep in step.
 *
 * Failures come back as `{ error }` for the form to render, never as a thrown
 * exception - a couple mistyping a price should not see an error page. The
 * exception is genuinely-not-signed-in, which redirects, because there is no
 * form left to show the message on.
 */

export type ActionResult<T = void> = { ok: true; data: T } | { ok: false; error: string };

function failed(code: string): { ok: false; error: string } {
  return { ok: false, error: errorCopy(code) };
}

/* ---------- getting in ---------- */

export async function requestMagicLink(email: string): Promise<ActionResult> {
  const trimmed = email.trim();
  if (!/^[^@\s]+@[^@\s.]+\.[^@\s]+$/.test(trimmed)) {
    return failed("invalid_email");
  }

  const response = await apiFetch("/api/v1/auth/magic-link", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ email: trimmed }),
  });

  // 202 whether or not the address is known, and whether or not the mail server
  // is up. Anything else is our bug, not theirs.
  return response.ok ? { ok: true, data: undefined } : failed("server_error");
}

/* Spending the token is not here: it happens in `editor/session/route.ts`,
   because following a mailed link has to set a cookie and a server action can
   only run from a page that is already loaded. */

export async function signOut(): Promise<void> {
  await ownerFetch("/auth/session", { method: "DELETE" });
  await clearSessionToken();
  redirect("/editor/enter");
}

/* ---------- the list ---------- */

export type CreateInput = {
  coupleNames: string;
  dueDate: string | null;
  city: string | null;
  shippingStreet: string | null;
  shippingEntrance: string | null;
  shippingFloor: string | null;
  shippingApartment: string | null;
  shippingNotes: string | null;
  shippingPostalCode: string | null;
  includeEnvelope: boolean;
  babyGender: "boy" | "girl" | null;
};

export async function createRegistry(input: CreateInput): Promise<ActionResult> {
  const result = await ownerFetch<OwnerRegistry>("/me/registry", {
    method: "POST",
    body: JSON.stringify(input),
  });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  revalidatePath("/editor");
  return { ok: true, data: undefined };
}

export type RegistryPatchInput = {
  city?: string | null;
  shippingStreet?: string | null;
  shippingEntrance?: string | null;
  shippingFloor?: string | null;
  shippingApartment?: string | null;
  shippingNotes?: string | null;
  shippingPostalCode?: string | null;
  story?: string | null;
  coverImageUrl?: string | null;
  coverPreset?: string | null;
  coverFocusX?: number | null;
  coverFocusY?: number | null;
  coverZoom?: number | null;
  bitHandle?: string | null;
  payboxHandle?: string | null;
  paymentDisplayName?: string | null;
  babyGender?: "boy" | "girl" | null;
  dueDate?: string | null;
};

export async function patchRegistry(
  patch: RegistryPatchInput,
): Promise<ActionResult<OwnerRegistry>> {
  const result = await ownerFetch<OwnerRegistry>("/me/registry", {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  revalidatePath("/editor");
  revalidatePath("/editor/address");
  revalidatePath("/editor/payment");
  revalidatePath("/editor/story");
  revalidatePath("/editor/gender");
  revalidatePath("/editor/due-date");
  revalidatePath("/editor/settings");
  revalidatePath("/editor/preview");
  revalidatePath("/editor/share");
  revalidatePath(`/r/${result.data.slug}`);
  return { ok: true, data: result.data };
}

export async function uploadCover(formData: FormData): Promise<ActionResult<Cover>> {
  const token = await readSessionToken();
  if (!token) redirect("/editor/enter");

  const file = formData.get("file");
  if (!(file instanceof Blob) || file.size === 0) return failed("cover_bad_type");

  const body = new FormData();
  const name = file instanceof File && file.name ? file.name : "cover.jpg";
  body.set("file", file, name);
  const response = await apiFetch("/api/v1/me/registry/cover", {
    method: "PUT",
    headers: { "X-Session-Token": token },
    body,
  });
  if (response.status === 401) redirect("/editor/enter");

  const payload = (await response.json().catch(() => null)) as
    (OwnerRegistry & { detail?: { code?: string } }) | null;
  if (!response.ok || !payload?.cover) {
    return failed(payload?.detail?.code ?? "server_error");
  }
  revalidatePath("/editor/story");
  revalidatePath("/editor/preview");
  revalidatePath("/editor/share");
  revalidatePath(`/r/${payload.slug}`);
  return { ok: true, data: payload.cover };
}

export async function clearCover(): Promise<ActionResult<Cover>> {
  const deleted = await ownerFetch<undefined>("/me/registry/cover", { method: "DELETE" });
  if (!deleted.ok && deleted.code !== "cover_not_found") {
    if (deleted.status === 401) redirect("/editor/enter");
    return failed(deleted.code);
  }
  const result = await patchRegistry({
    coverPreset: null,
    coverImageUrl: null,
    coverFocusX: 0.5,
    coverFocusY: 0.5,
    coverZoom: 1,
  });
  if (!result.ok) return result;
  return { ok: true, data: result.data.cover };
}

export async function publishRegistry(): Promise<ActionResult> {
  const result = await ownerFetch<OwnerRegistry>("/me/registry/publish", {
    method: "POST",
  });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  return { ok: true, data: undefined };
}

function revalidateOwnerSurfaces() {
  revalidatePath("/editor");
  revalidatePath("/editor/settings");
  revalidatePath("/editor/tracker");
  revalidatePath("/editor/preview");
}

export async function closeRegistry(): Promise<ActionResult> {
  const result = await ownerFetch<OwnerRegistry>("/me/registry/close", {
    method: "POST",
  });
  if (!result.ok) return failed(result.code);
  revalidateOwnerSurfaces();
  return { ok: true, data: undefined };
}

export async function reopenRegistry(): Promise<ActionResult> {
  const result = await ownerFetch<OwnerRegistry>("/me/registry/reopen", {
    method: "POST",
  });
  if (!result.ok) return failed(result.code);
  revalidateOwnerSurfaces();
  return { ok: true, data: undefined };
}

export async function addEnvelope(): Promise<ActionResult> {
  const result = await ownerFetch<OwnerItem>("/me/registry/envelope", { method: "POST" });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  revalidatePath("/editor/payment");
  return { ok: true, data: undefined };
}

/** Same search as the add-item page. The browser never sees the API origin. */
export async function searchCatalog(
  filters: CatalogFilters,
  offset: number,
): Promise<ActionResult<CatalogPage>> {
  const token = await readSessionToken();
  if (!token) redirect("/editor/enter");
  const result = await ownerFetch<CatalogPage>(
    `/catalog/search?${catalogApiQuery(filters, { limit: CATALOG_PAGE_SIZE, offset })}`,
  );
  if (!result.ok) return failed(result.code);
  return { ok: true, data: result.data };
}

/* ---------- items ---------- */

export async function addCatalogItem(catalogItemId: string): Promise<ActionResult> {
  const result = await ownerFetch<OwnerItem>("/me/registry/items/catalog", {
    method: "POST",
    body: JSON.stringify({ catalogItemId }),
  });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  return { ok: true, data: undefined };
}

export type ManualItemInput = {
  title: string;
  priceAgorot: number | null;
  category: string | null;
};

export async function addManualItem(input: ManualItemInput): Promise<ActionResult> {
  const result = await ownerFetch<OwnerItem>("/me/registry/items/manual", {
    method: "POST",
    body: JSON.stringify(input),
  });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  return { ok: true, data: undefined };
}

export async function resolveCatalogLink(
  url: string,
): Promise<ActionResult<CatalogResolve>> {
  const result = await ownerFetch<CatalogResolve>("/catalog/resolve", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
  if (!result.ok) return failed(result.code);
  return { ok: true, data: result.data };
}

// Omit variantId when the product has one shared price (D60). Server re-reads title, price, and image.
export async function addLinkItem(input: {
  url: string;
  variantId: string | null;
}): Promise<ActionResult> {
  const body =
    input.variantId === null
      ? { url: input.url }
      : { url: input.url, variantId: input.variantId };
  const result = await ownerFetch<OwnerItem>("/me/registry/items/link", {
    method: "POST",
    body: JSON.stringify(body),
  });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  return { ok: true, data: undefined };
}

export type ItemPatchInput = {
  title?: string;
  note?: string | null;
  quantityWanted?: number;
  priceAgorot?: number | null;
  groupGiftEnabled?: boolean;
};

export async function patchItem(
  itemId: string,
  patch: ItemPatchInput,
): Promise<ActionResult> {
  const result = await ownerFetch<OwnerItem>(`/me/registry/items/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  revalidatePath(`/editor/items/${itemId}`);
  return { ok: true, data: undefined };
}

export async function removeItem(itemId: string): Promise<ActionResult> {
  const result = await ownerFetch<void>(`/me/registry/items/${itemId}`, {
    method: "DELETE",
  });
  if (!result.ok) return failed(result.code);
  revalidatePath("/editor");
  revalidatePath("/editor/payment");
  return { ok: true, data: undefined };
}

/* ---------- gifts ---------- */

async function postReservation(
  reservationId: string,
  action: "release" | "purchased",
): Promise<ActionResult> {
  const result = await ownerFetch<void>(
    `/me/registry/gifts/reservations/${encodeURIComponent(reservationId)}/${action}`,
    { method: "POST" },
  );
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    if (result.code === "gift_state_changed" || result.code === "gift_not_found") {
      revalidatePath("/editor/tracker");
      revalidatePath("/editor");
    }
    return failed(result.code);
  }
  revalidatePath("/editor/tracker");
  revalidatePath("/editor");
  return { ok: true, data: undefined };
}

export async function releaseGift(reservationId: string): Promise<ActionResult> {
  return postReservation(reservationId, "release");
}

export async function markGiftPurchased(reservationId: string): Promise<ActionResult> {
  return postReservation(reservationId, "purchased");
}

/* ---------- a second parent (D65) ---------- */

function revalidatePartners() {
  revalidatePath("/editor/partners");
}

export async function invitePartner(email: string): Promise<ActionResult> {
  const trimmed = email.trim();
  if (!/^[^@\s]+@[^@\s.]+\.[^@\s]+$/.test(trimmed)) return failed("invalid_email");

  const result = await ownerFetch("/me/partners/invite", {
    method: "POST",
    body: JSON.stringify({ email: trimmed }),
  });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  revalidatePartners();
  return { ok: true, data: undefined };
}

export async function resendPartnerInvite(): Promise<ActionResult> {
  const result = await ownerFetch("/me/partners/invite/resend", { method: "POST" });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  revalidatePartners();
  return { ok: true, data: undefined };
}

export async function cancelPartnerInvite(): Promise<ActionResult> {
  const result = await ownerFetch("/me/partners/invite", { method: "DELETE" });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  revalidatePartners();
  return { ok: true, data: undefined };
}

export async function removePartner(memberId: string): Promise<ActionResult> {
  const result = await ownerFetch(`/me/partners/${encodeURIComponent(memberId)}`, {
    method: "DELETE",
  });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  revalidatePartners();
  return { ok: true, data: undefined };
}

export async function leavePartners(): Promise<ActionResult> {
  const result = await ownerFetch<void>("/me/partners/leave", { method: "POST" });
  if (!result.ok) {
    if (result.status === 401) redirect("/editor/enter");
    return failed(result.code);
  }
  await clearSessionToken();
  redirect("/editor/enter");
}
