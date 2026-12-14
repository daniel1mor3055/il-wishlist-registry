"use client";

import {
  startTransition,
  useEffect,
  useMemo,
  useOptimistic,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { ProductCard } from "./ProductCard";
import { MoneyCard } from "./MoneyCard";
import { Toast } from "@/components/feedback/Toast";
import { itemCardGridClass } from "@/components/primitives/ItemCardFace";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Sprite";
import {
  BlessingSheet,
  CashSheet,
  ConfirmedSheet,
  ContactRevealSheet,
  GroupGiftSheet,
  HandoffSheet,
  ItemDetailSheet,
  ReportModal,
  TakenSheet,
} from "@/components/sheets/GuestSheets";
import { copy, errorCopy, FILTERS, type FilterId } from "@/lib/copy";
import {
  contribute,
  fetchMyHolds,
  fetchPaymentHandle,
  releaseReservation,
  reportPurchase,
  reserveItem,
  sendBlessing,
} from "@/lib/guest-actions";
import { isFundComplete, isFundedGroup } from "@/lib/money";
import type { PaymentHandle, PublicItem, PublicRegistry } from "@/lib/types";

/**
 * The single client boundary for the guest page.
 *
 * Everything above this component is server-rendered, including the hero and
 * the Open Graph metadata. Everything interactive lives here: the filter chips,
 * the sheet state machine ported from the reference's `SheetState` union, the
 * three guest writes, and the toast.
 *
 * This component stays a coordinator - state and handlers only. Markup belongs
 * in the section and sheet components.
 *
 * Two things about the writes are worth knowing before changing anything here.
 *
 * **The hold is optimistic and reversible.** Tapping "אני קונה את זה" patches
 * the item locally and opens the handoff sheet immediately, before the API has
 * answered. If the API says another guest got there first, the patch is thrown
 * away and the guest lands on the taken sheet instead. The way out to the shop
 * stays disabled until the hold is confirmed, so nobody is ever sent off to buy
 * something we failed to secure.
 *
 * **Server data always wins.** Every write is followed by `router.refresh()`,
 * and any local patch is dropped the moment fresh server data arrives.
 */

/** The gift a blessing belongs to: a hold, a contribution, or neither. */
type Gift = { reservationId?: string | null; contributionId?: string | null };

type SheetState =
  | { type: "detail"; itemId: string }
  /** `reservationIds: null` means the hold is still in flight. */
  | { type: "handoff"; itemId: string; reservationIds: string[] | null; quantity: number }
  | { type: "report"; itemId: string; reservationIds: string[] }
  | { type: "group"; itemId: string }
  | { type: "cash"; itemId: string }
  /** The amount the guest is about to send, carried to the write behind "שלחתי". */
  | { type: "contact"; itemId: string; amountAgorot: number }
  /** Carries the gift, so the name typed here can be attached to it. */
  | ({ type: "blessing" } & Gift)
  | { type: "confirmed"; purchased: boolean }
  /** `raceLost` separates "taken while you decided" from "taken before you arrived". */
  | { type: "taken"; itemId: string; raceLost: boolean; remaining: number | null }
  | null;

function matchesFilter(item: PublicItem, filter: FilterId, heldByYou: boolean): boolean {
  const price = item.priceAgorot;
  switch (filter) {
    case "all":
      return true;
    case "missing":
      // A hold this guest still has is missing for them: they have not
      // reported a purchase, and they need to find the card to reopen G5.
      if (heldByYou) return true;
      if (isFundedGroup(item)) return false;
      if (item.kind === "product") {
        return (
          item.claimState === "available" && item.quantityClaimed < item.quantityWanted
        );
      }
      return !isFundComplete(item.contributedAgorot, item.targetAgorot);
    case "under100":
      return price !== null && price < 10_000;
    case "100to300":
      return price !== null && price >= 10_000 && price < 30_000;
    case "over300":
      return price !== null && price >= 30_000;
    case "group":
      return item.groupGiftEnabled;
    case "cash":
      return item.kind === "fund";
    default:
      return true;
  }
}

/**
 * The optimistic hold, mirroring the rule the API applies: the units are taken,
 * and the item only closes once the last one is gone.
 */
function claimedLocally(item: PublicItem, quantity: number): PublicItem {
  const quantityClaimed = Math.min(item.quantityClaimed + quantity, item.quantityWanted);
  return {
    ...item,
    quantityClaimed,
    claimState: quantityClaimed >= item.quantityWanted ? "reserved" : item.claimState,
  };
}

function releasedLocally(item: PublicItem, quantity: number): PublicItem {
  const quantityClaimed = Math.max(0, item.quantityClaimed - quantity);
  return {
    ...item,
    quantityClaimed,
    claimState: quantityClaimed >= item.quantityWanted ? item.claimState : "available",
  };
}

function sameIds(left: string[] | undefined, right: string[]): boolean {
  return (
    left !== undefined &&
    left.length === right.length &&
    left.every((id, index) => id === right[index])
  );
}

function batchIds(view: { reservationId: string; reservationIds?: string[] }): string[] {
  return view.reservationIds?.length ? view.reservationIds : [view.reservationId];
}

type Patches = Record<string, PublicItem>;

/** Stable identity, so an unpatched render does not invalidate the memos. */
const NO_PATCHES: Patches = {};

function withoutItem(patches: Patches, itemId: string): Patches {
  return Object.fromEntries(Object.entries(patches).filter(([id]) => id !== itemId));
}

/** itemId → the reservation ids this guest still holds. */
type Holds = Record<string, string[]>;

function idsFromCache(value: unknown): string[] | null {
  if (typeof value === "string" && value) return [value];
  if (
    Array.isArray(value) &&
    value.length > 0 &&
    value.every((id) => typeof id === "string")
  ) {
    return value;
  }
  return null;
}

function holdsCacheKey(slug: string) {
  return `ilwr.holds.${slug}`;
}

function readCachedHolds(slug: string): Holds {
  try {
    const raw = sessionStorage.getItem(holdsCacheKey(slug));
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
    const next: Holds = {};
    for (const [itemId, value] of Object.entries(parsed as Record<string, unknown>)) {
      const ids = idsFromCache(value);
      if (ids) next[itemId] = ids;
    }
    return next;
  } catch {
    return {};
  }
}

function writeCachedHolds(slug: string, holds: Holds) {
  try {
    sessionStorage.setItem(holdsCacheKey(slug), JSON.stringify(holds));
  } catch {
    // Private mode or quota. The cookie-backed GET is the real source.
  }
}

function shekelRuns(label: string) {
  return label.split(/(₪[\d,]+(?:[\u2013-]₪[\d,]+)?)/).map((part, index) =>
    part.startsWith("₪") ? (
      <span key={index} className="ltr-token">
        {part}
      </span>
    ) : (
      part
    ),
  );
}

function FilterChip({
  label,
  pressed,
  onClick,
}: {
  label: string;
  pressed: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={pressed}
      className="press group flex h-11 shrink-0 items-center rounded-tile outline-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-paper"
    >
      <span
        className={`flex h-9 items-center gap-1 rounded-tile border px-3.5 text-fine font-medium motion-safe:transition-colors ${
          pressed
            ? "border-paper bg-paper text-brand-deep"
            : "border-paper/45 bg-paper/10 text-paper group-hover:border-paper"
        }`}
      >
        {shekelRuns(label)}
      </span>
    </button>
  );
}

function tileSpan(item: PublicItem) {
  if (item.kind === "fund") return "col-span-2 lg:col-span-5";
  if (item.groupGiftEnabled && item.targetAgorot !== null)
    return "col-span-2 lg:col-span-1";
  return "";
}

function FullyClaimedBanner() {
  return (
    <div className="mx-auto max-w-[1392px] px-4 pt-5 lg:px-12 lg:pt-8">
      <div className="flex items-center gap-4 rounded-sheet bg-brand-soft px-5 py-5">
        <span
          aria-hidden="true"
          className="pastel-field grid size-12 shrink-0 place-items-center rounded-full"
        >
          <Icon name="ic-heart" className="size-6 fill-current text-brand-deep" />
        </span>
        <p className="text-title font-medium text-graphite">{copy.grid.fullyClaimed}</p>
      </div>
    </div>
  );
}

export function RegistryClient({
  registry,
  preview = false,
}: {
  registry: PublicRegistry;
  preview?: boolean;
}) {
  const router = useRouter();
  const [filter, setFilter] = useState<FilterId>("all");
  const [sheet, setSheet] = useState<SheetState>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [reporting, setReporting] = useState(false);
  const [sending, setSending] = useState(false);
  const [giverName, setGiverName] = useState("");
  const [blessingError, setBlessingError] = useState<string | null>(null);
  const [blessingPending, setBlessingPending] = useState(false);
  const [offline, setOffline] = useState(false);
  // Fetched when the contact sheet opens and never held longer than the page
  // (D13). Null while in flight, which the sheet renders as a placeholder.
  const [handle, setHandle] = useState<PaymentHandle | null>(null);
  // Units this guest still holds. Starts empty to match the server render, then
  // the cache and the cookie-backed GET fill it so a dismissed report does not
  // look like someone else took the item.
  const [holds, setHolds] = useState<Holds>({});
  const [holdsCacheReady, setHoldsCacheReady] = useState(false);
  /* Item ids whose in-flight reserve should be thrown away. Only for closing
     G4 before the hold id exists. A finished release must not leave a flag
     here, or the next tap "succeeds" and then immediately hands the unit back. */
  const pendingRelease = useRef(new Set<string>());
  const blessingAttempt = useRef(0);
  const seq = useRef(0);
  const rememberedSeq = useRef(new Map<string, number>());
  // When a forgotten hold's release or report settled; Infinity while in flight.
  // A holds GET sent before that still lists the hold, so local state wins.
  const settledSeq = useRef(new Map<string, number>());

  const rememberHold = (itemId: string, reservationIds: string[]) => {
    pendingRelease.current.delete(itemId);
    rememberedSeq.current.set(itemId, ++seq.current);
    setHolds((current) => {
      if (sameIds(current[itemId], reservationIds)) return current;
      const next = { ...current, [itemId]: reservationIds };
      writeCachedHolds(registry.slug, next);
      return next;
    });
  };
  const forgetHold = (itemId: string) => {
    rememberedSeq.current.delete(itemId);
    settledSeq.current.set(itemId, Infinity);
    setHolds((current) => {
      if (!(itemId in current)) return current;
      const next = { ...current };
      delete next[itemId];
      writeCachedHolds(registry.slug, next);
      return next;
    });
  };
  const settleHold = (itemId: string) => settledSeq.current.set(itemId, ++seq.current);

  // Patches are tagged with the server payload they were made against, so fresh
  // server data supersedes them by simply not matching. A patch stands in for
  // the server's answer; it stops mattering the moment the real one arrives.
  const [optimistic, setOptimistic] = useState({
    source: registry,
    patches: NO_PATCHES,
  });
  const patches = optimistic.source === registry ? optimistic.patches : NO_PATCHES;

  const patchItem = (item: PublicItem) =>
    setOptimistic({ source: registry, patches: { ...patches, [item.id]: item } });
  const dropPatch = (itemId: string) =>
    setOptimistic({ source: registry, patches: withoutItem(patches, itemId) });

  // A refresh sent before a release lands still counts the units. This outlasts
  // it, until the refresh sent after the release commits.
  const [releasing, showReleased] = useOptimistic(
    NO_PATCHES,
    (current: Patches, item: PublicItem) => ({ ...current, [item.id]: item }),
  );

  const items = useMemo(
    () => registry.items.map((item) => releasing[item.id] ?? patches[item.id] ?? item),
    [registry.items, releasing, patches],
  );

  /**
   * The cross-window half of D8. Another guest taking an item is invisible to
   * an already-open page, and the guest who just came back from the chain is
   * looking at a page rendered before they left. Refetching when the tab
   * regains attention covers both without a socket or a polling loop.
   */
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState !== "visible") return;
      if (!navigator.onLine) {
        setOffline(true);
        return;
      }
      router.refresh();
    };
    const markOffline = () => setOffline(true);
    const markOnline = () => {
      setOffline(false);
      router.refresh();
    };
    /* eslint-disable react-hooks/set-state-in-effect -- navigator.onLine is read after hydration so the server and first client render match */
    setOffline(!navigator.onLine);
    /* eslint-enable react-hooks/set-state-in-effect */
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("offline", markOffline);
    window.addEventListener("online", markOnline);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("offline", markOffline);
      window.removeEventListener("online", markOnline);
    };
  }, [router]);

  useEffect(() => {
    if (preview) return;
    /* eslint-disable react-hooks/set-state-in-effect -- sessionStorage is read after hydration so the server and first client render match */
    setHolds(readCachedHolds(registry.slug));
    setHoldsCacheReady(true);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [registry.slug, preview]);

  useEffect(() => {
    if (preview || !holdsCacheReady) return;
    writeCachedHolds(registry.slug, holds);
  }, [registry.slug, holds, holdsCacheReady, preview]);

  /**
   * The cookie is HttpOnly, so a returning guest cannot know their holds from
   * the public payload. This GET is the same pattern as the Bit reveal: a
   * second request that identifies this guest only.
   */
  useEffect(() => {
    if (preview) return;
    let cancelled = false;
    const sentSeq = seq.current;
    const stale = (itemId: string) => (settledSeq.current.get(itemId) ?? 0) > sentSeq;
    void fetchMyHolds(registry.slug).then((result) => {
      if (cancelled || !result.ok) return;
      setHolds((current) => {
        const next: Holds = {};
        for (const hold of result.data.holds) {
          if (pendingRelease.current.has(hold.itemId) || stale(hold.itemId)) continue;
          next[hold.itemId] = [...(next[hold.itemId] ?? []), hold.reservationId];
        }
        // Keep a local hold the response omits only if it was remembered after this GET left.
        for (const [itemId, reservationIds] of Object.entries(current)) {
          if (pendingRelease.current.has(itemId) || itemId in next) continue;
          if ((rememberedSeq.current.get(itemId) ?? 0) > sentSeq || stale(itemId))
            next[itemId] = reservationIds;
        }
        return next;
      });
    });
    return () => {
      cancelled = true;
    };
  }, [registry.slug, registry, preview]);

  const shown = useMemo(
    () =>
      items.filter((item) =>
        matchesFilter(item, filter, Boolean(holds[item.id]?.length)),
      ),
    [items, filter, holds],
  );

  const byId = (id: string) => items.find((item) => item.id === id);
  const firstFund = items.find((item) => item.kind === "fund");

  const products = items.filter((item) => item.kind === "product");
  const allProductsClaimed =
    products.length > 0 &&
    products.every(
      (item) =>
        !holds[item.id]?.length &&
        (item.claimState !== "available" || isFundedGroup(item)),
    );

  const showToast = (message: string) => {
    setToast(message);
    window.setTimeout(() => setToast(null), 2400);
  };

  const openItem = (item: PublicItem) => {
    if (preview) return;
    const mine = holds[item.id] ?? [];
    if (mine.length > 0 && item.claimState !== "purchased") {
      // Dismissing G5 kept the hold. Tapping the card asks the question again.
      setSheet({ type: "report", itemId: item.id, reservationIds: mine });
      return;
    }
    if (item.kind === "fund") {
      setSheet({ type: "cash", itemId: item.id });
    } else if (item.claimState !== "available") {
      setSheet({ type: "taken", itemId: item.id, raceLost: false, remaining: null });
    } else if (item.groupGiftEnabled) {
      setSheet({ type: "group", itemId: item.id });
    } else {
      setSheet({ type: "detail", itemId: item.id });
    }
  };

  const closeSheet = () => setSheet(null);

  /* ---------- the guest writes ---------- */

  const reserve = async (item: PublicItem, quantity: number) => {
    patchItem(claimedLocally(item, quantity));
    setSheet({ type: "handoff", itemId: item.id, reservationIds: null, quantity });

    const result = await reserveItem(registry.slug, item.id, quantity);
    const abandoned = pendingRelease.current.has(item.id);

    if (!result.ok) {
      pendingRelease.current.delete(item.id);
      dropPatch(item.id);
      if (!abandoned) {
        if (result.code === "item_already_reserved") {
          setSheet({
            type: "taken",
            itemId: item.id,
            raceLost: true,
            remaining: result.remaining ?? null,
          });
        } else {
          setSheet(null);
          showToast(errorCopy(result.code));
        }
      }
      router.refresh();
      return;
    }

    const reservationIds = batchIds(result.data);
    if (abandoned) {
      dropPatch(item.id);
      const released = await Promise.all(
        reservationIds.map((id) => releaseReservation(registry.slug, id)),
      );
      if (released.some((one) => !one.ok)) dropPatch(item.id);
      pendingRelease.current.delete(item.id);
      router.refresh();
      return;
    }

    rememberHold(item.id, reservationIds);
    patchItem(result.data.item);
    setSheet((current) =>
      current?.type === "handoff" && current.itemId === item.id
        ? { type: "handoff", itemId: item.id, reservationIds, quantity }
        : current,
    );
    router.refresh();
  };

  const continueToChain = (itemId: string, reservationIds: string[] | null) => {
    const item = byId(itemId);
    if (item?.canonicalUrl) {
      window.open(item.canonicalUrl, "_blank", "noopener,noreferrer");
    }
    if (reservationIds?.length) rememberHold(itemId, reservationIds);
    // The report modal waits here for their return, which is the whole of D12.
    setSheet({ type: "report", itemId, reservationIds: reservationIds ?? [] });
  };

  /**
   * Leaving the handoff sheet without going to the shop hands the units back.
   * The hold is already placed by the time this sheet is open, so keeping it
   * would freeze the item for everyone else over a change of mind.
   */
  const abandonHold = (itemId: string, reservationIds: string[] | null) => {
    setSheet(null);
    if (!reservationIds) {
      // The POST is still in flight. Tell reserve() to throw the units back
      // when it lands, instead of keeping a hold nobody asked to keep.
      dropPatch(itemId);
      pendingRelease.current.add(itemId);
      return;
    }

    const item = byId(itemId);
    forgetHold(itemId);
    if (item) patchItem(releasedLocally(item, reservationIds.length));
    startTransition(async () => {
      if (item) showReleased(releasedLocally(item, reservationIds.length));
      const released = await Promise.all(
        reservationIds.map((id) => releaseReservation(registry.slug, id)),
      );
      settleHold(itemId);
      if (released.some((one) => !one.ok)) dropPatch(itemId);
      router.refresh();
    });
  };

  /**
   * D12, both answers, for every unit this guest still holds of the item.
   * "כן, רכשתי" records the purchase and goes on to the blessing; "לא רכשתי"
   * hands the units straight back (D35). Dismissing the question instead is
   * what keeps a hold alive, and that is `closeSheet`.
   */
  const report = (itemId: string, reservationIds: string[], purchased: boolean) => {
    forgetHold(itemId);
    if (reservationIds.length === 0) {
      settleHold(itemId);
      setSheet(purchased ? { type: "blessing", reservationId: null } : null);
      return;
    }

    setReporting(true);
    const item = purchased ? undefined : byId(itemId);
    if (item) patchItem(releasedLocally(item, reservationIds.length));
    startTransition(async () => {
      if (item) showReleased(releasedLocally(item, reservationIds.length));
      // The name is asked for later, on the blessing sheet, so it is not part
      // of these calls. One blessing attaches to the first unit.
      const results = await Promise.all(
        reservationIds.map((id) => reportPurchase(registry.slug, id, purchased, "")),
      );
      settleHold(itemId);
      setReporting(false);

      const failure = results.find((result) => !result.ok);
      if (failure && !failure.ok) {
        dropPatch(itemId);
        showToast(errorCopy(failure.code));
        router.refresh();
        setSheet(null);
        return;
      }

      if (purchased) {
        const settled = results.flatMap((result) =>
          result.ok ? [result.data.item] : [],
        );
        const next =
          settled.find((one) => one.claimState === "purchased") ?? settled.at(-1);
        if (next) patchItem(next);
      }
      router.refresh();
      setSheet(purchased ? { type: "blessing", reservationId: reservationIds[0] } : null);
    });
  };

  /* ---------- the money writes ---------- */

  /**
   * Open the D13 reveal, and only then ask the API for the handle.
   *
   * The couple's payment numbers are not in the page payload, so seeing them
   * takes this deliberate second request. If the couple never set one there
   * is nothing to show and nowhere to send money, so the sheet closes rather
   * than sitting there empty.
   */
  const revealHandle = async (item: PublicItem, amountAgorot: number) => {
    setHandle(null);
    setSheet({ type: "contact", itemId: item.id, amountAgorot });

    const result = await fetchPaymentHandle(registry.slug);
    if (result.ok) {
      setHandle(result.data);
    } else {
      setSheet(null);
      showToast(errorCopy(result.code));
    }
  };

  /**
   * "שלחתי" - the money already left the guest's phone, so this write is the
   * only record it ever happened (D11, D12).
   *
   * A failure therefore cannot be swallowed: the sheet stays open with the
   * error so the guest can tap again, because the alternative is a gift the
   * couple never sees.
   */
  const recordContribution = async (itemId: string, amountAgorot: number) => {
    setSending(true);
    const result = await contribute(registry.slug, itemId, amountAgorot);
    setSending(false);

    if (!result.ok) {
      showToast(errorCopy(result.code));
      return;
    }

    patchItem(result.data.item);
    router.refresh();
    setSheet({ type: "blessing", contributionId: result.data.contributionId });
  };

  /**
   * The blessing, and with it the name (D36). Both are optional, so an empty
   * form skips the write entirely rather than storing a blank row.
   *
   * Skip closes even if the name write fails. A submit that fails stays here.
   */
  const finishGift = async (gift: Gift, message: string, skipped = false) => {
    const attempt = ++blessingAttempt.current;
    const purchased = Boolean(gift.reservationId);
    const name = giverName.trim();
    const text = skipped ? "" : message.trim();

    if (skipped || (!name && !text)) {
      setBlessingError(null);
      setBlessingPending(false);
      setSheet({ type: "confirmed", purchased });
      if (name) {
        const result = await sendBlessing(registry.slug, gift, giverName, "");
        if (attempt === blessingAttempt.current && result.ok) router.refresh();
      }
      return;
    }

    setBlessingPending(true);
    setBlessingError(null);
    const result = await sendBlessing(registry.slug, gift, giverName, text);
    if (attempt !== blessingAttempt.current) {
      if (result.ok) router.refresh();
      return;
    }

    setBlessingPending(false);
    if (!result.ok) {
      setBlessingError(
        result.code === "rate_limited"
          ? errorCopy(result.code)
          : copy.blessing.sendFailed,
      );
      return;
    }

    setBlessingError(null);
    setSheet({ type: "confirmed", purchased });
    router.refresh();
  };

  /* ---------- empty and single-item grids ---------- */

  if (items.length === 0) {
    return (
      <section id="list" className="mx-auto max-w-[720px] px-4 pb-6 pt-8 lg:pt-10">
        <div className="rounded-sheet bg-brand-soft p-5">
          <p className="text-lead text-charcoal">
            {copy.grid.empty(registry.coupleNames)}
          </p>
        </div>
      </section>
    );
  }

  const singleItem = items.length === 1 ? items[0] : null;

  let detailSheet: ReactNode = null;
  if (sheet?.type === "detail") {
    const item = byId(sheet.itemId);
    if (item) {
      detailSheet = (
        <ItemDetailSheet
          item={item}
          onClose={closeSheet}
          onReserve={(quantity) => void reserve(item, quantity)}
        />
      );
    }
  }

  let handoffSheet: ReactNode = null;
  if (sheet?.type === "handoff") {
    const item = byId(sheet.itemId);
    if (item) {
      const { itemId, reservationIds, quantity } = sheet;
      handoffSheet = (
        <HandoffSheet
          item={item}
          coupleNames={registry.coupleNames}
          slug={registry.slug}
          hasShippingAddress={registry.hasShippingAddress}
          pending={reservationIds === null}
          units={reservationIds?.length ?? quantity}
          onClose={() => abandonHold(itemId, reservationIds)}
          onContinue={() => continueToChain(itemId, reservationIds)}
        />
      );
    }
  }

  let reportSheet: ReactNode = null;
  if (sheet?.type === "report") {
    const { itemId, reservationIds } = sheet;
    reportSheet = (
      <ReportModal
        pending={reporting}
        // Dismissing the question is not an answer, and it keeps the hold.
        onClose={closeSheet}
        onPurchased={() => report(itemId, reservationIds, true)}
        onNotPurchased={() => report(itemId, reservationIds, false)}
      />
    );
  }

  let groupSheet: ReactNode = null;
  if (sheet?.type === "group") {
    const item = byId(sheet.itemId);
    if (item) {
      groupSheet = (
        <GroupGiftSheet
          item={item}
          onClose={closeSheet}
          onContribute={(agorot) => void revealHandle(item, agorot)}
        />
      );
    }
  }

  let cashSheet: ReactNode = null;
  if (sheet?.type === "cash") {
    const item = byId(sheet.itemId);
    if (item) {
      cashSheet = (
        <CashSheet
          item={item}
          hasBit={registry.hasBit}
          hasPaybox={registry.hasPaybox}
          onClose={closeSheet}
          onSend={(agorot) => {
            void revealHandle(item, agorot);
          }}
        />
      );
    }
  }

  let contactSheet: ReactNode = null;
  if (sheet?.type === "contact") {
    const { itemId, amountAgorot } = sheet;
    contactSheet = (
      <ContactRevealSheet
        coupleNames={registry.coupleNames}
        handle={handle}
        amountAgorot={amountAgorot}
        pending={sending}
        onClose={closeSheet}
        onSent={() => void recordContribution(itemId, amountAgorot)}
        onCopy={(digits) => {
          void navigator.clipboard?.writeText(digits);
          showToast(copy.contact.copied);
        }}
      />
    );
  }

  let blessingSheet: ReactNode = null;
  if (sheet?.type === "blessing") {
    const { reservationId, contributionId } = sheet;
    blessingSheet = (
      <BlessingSheet
        coupleNames={registry.coupleNames}
        giverName={giverName}
        onGiverNameChange={setGiverName}
        error={blessingError}
        pending={blessingPending}
        onClose={() => {
          blessingAttempt.current += 1;
          setBlessingError(null);
          setBlessingPending(false);
          closeSheet();
        }}
        onSubmit={(message, skipped) =>
          void finishGift({ reservationId, contributionId }, message, skipped)
        }
      />
    );
  }

  return (
    <>
      <section
        id="list"
        className={`pb-6 ${preview ? "scroll-mt-14 lg:scroll-mt-16" : ""}`}
      >
        <div
          className={`sticky z-30 bg-brand-deep text-paper ${
            preview ? "top-14 lg:top-16" : "top-0"
          }`}
        >
          <div className="mx-auto flex max-w-[1392px] items-center gap-3 px-4 py-2.5 lg:px-12 lg:py-3">
            <span
              dir="auto"
              className="min-w-0 max-w-[45%] truncate text-fine font-semibold lg:text-copy"
            >
              {registry.coupleNames}
            </span>
            <span aria-hidden="true" className="h-6 w-px shrink-0 bg-paper/35" />
            <div className="no-scrollbar -me-4 flex min-w-0 flex-1 gap-2 overflow-x-auto overscroll-x-contain pe-4 lg:me-0 lg:pe-0">
              {FILTERS.map((option) => (
                <FilterChip
                  key={option.id}
                  label={option.label}
                  pressed={filter === option.id}
                  onClick={() => setFilter(option.id)}
                />
              ))}
            </div>
          </div>
        </div>

        {offline && !preview ? (
          <div className="mx-auto max-w-[1392px] px-4 pt-4 lg:px-12">
            <div
              role="status"
              data-testid="grid-offline"
              className="flex items-center justify-between gap-3 rounded-tile bg-brand-softer px-4 py-3 text-fine text-charcoal"
            >
              <p className="min-w-0">{copy.grid.offline}</p>
              <Button
                type="button"
                variant="quiet"
                onClick={() => {
                  router.refresh();
                  setOffline(!navigator.onLine);
                }}
              >
                {copy.grid.retry}
              </Button>
            </div>
          </div>
        ) : null}

        {allProductsClaimed ? <FullyClaimedBanner /> : null}

        {singleItem ? (
          <div
            className={`mx-auto max-w-[880px] px-4 lg:px-12 ${
              allProductsClaimed ? "pt-4 lg:pt-6" : "pt-5 lg:pt-8"
            }`}
          >
            <p className="rounded-sheet bg-brand-soft px-5 py-4 text-lead text-charcoal">
              {copy.grid.singleItem}
            </p>
            <ul role="list" className="mt-4">
              <li>
                {singleItem.kind === "product" ? (
                  <ProductCard
                    item={singleItem}
                    heldByYou={Boolean(holds[singleItem.id]?.length)}
                    holdCount={holds[singleItem.id]?.length ?? 0}
                    onClick={() => openItem(singleItem)}
                    featured
                  />
                ) : (
                  <MoneyCard
                    item={singleItem}
                    hasBit={registry.hasBit}
                    hasPaybox={registry.hasPaybox}
                    onClick={() => openItem(singleItem)}
                  />
                )}
              </li>
            </ul>
          </div>
        ) : shown.length === 0 ? (
          <div className="mx-auto max-w-[720px] px-4 py-10 text-center">
            <p className="text-lead text-charcoal">{copy.grid.noneInFilter}</p>
          </div>
        ) : (
          <ul
            role="list"
            className={`mx-auto grid max-w-[1392px] ${itemCardGridClass} ${
              allProductsClaimed
                ? "px-4 pt-4 lg:px-12 lg:pt-6"
                : "px-4 pt-5 lg:px-12 lg:pt-8"
            }`}
          >
            {shown.map((item) => (
              <li key={item.id} className={tileSpan(item)}>
                {item.kind === "product" ? (
                  <ProductCard
                    item={item}
                    heldByYou={Boolean(holds[item.id]?.length)}
                    holdCount={holds[item.id]?.length ?? 0}
                    onClick={() => openItem(item)}
                  />
                ) : (
                  <MoneyCard
                    item={item}
                    hasBit={registry.hasBit}
                    hasPaybox={registry.hasPaybox}
                    onClick={() => openItem(item)}
                    prominent={allProductsClaimed}
                  />
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {toast && <Toast message={toast} onDismiss={() => setToast(null)} />}

      {/* ---------- sheets ---------- */}

      {detailSheet}
      {handoffSheet}
      {reportSheet}
      {groupSheet}
      {cashSheet}
      {contactSheet}
      {blessingSheet}

      {sheet?.type === "confirmed" && (
        <ConfirmedSheet
          coupleNames={registry.coupleNames}
          purchased={sheet.purchased}
          onClose={closeSheet}
        />
      )}

      {sheet?.type === "taken" && (
        <TakenSheet
          coupleNames={registry.coupleNames}
          hasFund={Boolean(firstFund)}
          raceLost={sheet.raceLost}
          remaining={sheet.remaining}
          onClose={closeSheet}
          onFundInstead={() =>
            firstFund ? setSheet({ type: "cash", itemId: firstFund.id }) : closeSheet()
          }
        />
      )}
    </>
  );
}
