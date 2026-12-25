"use client";

import { useRouter, useSearchParams } from "next/navigation";
import {
  useEffect,
  useId,
  useRef,
  useState,
  useTransition,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  addCatalogItem,
  addLinkItem,
  addManualItem,
  resolveCatalogLink,
  searchCatalog,
} from "@/app/editor/actions";
import { CatalogFilterBar, needChips } from "@/components/editor/CatalogFilterBar";
import { NeedsHome } from "@/components/editor/NeedsHome";
import { C3PasteBrowser } from "@/components/illustrations/C3PasteBrowser";
import { ItemCardFace } from "@/components/primitives/ItemCardFace";
import { ItemImage } from "@/components/primitives/ItemImage";
import { Sheet } from "@/components/sheets/SheetShell";
import { Price } from "@/components/primitives/Price";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { SavedStatus } from "@/components/ui/SavedStatus";
import { Icon, type IconName } from "@/components/ui/Sprite";
import { TextField } from "@/components/ui/TextField";
import {
  CATALOG_FIRST_SCREEN,
  activeFilterCount,
  filterKey,
  type CatalogFilters,
} from "@/lib/catalog-query";
import { CATEGORY_LABELS, NEED_DEPARTMENTS, NEEDS, copy, needLabel } from "@/lib/copy";
import { suggestNeeds, type NeedSuggestion } from "@/lib/need-suggest";
import { isOnList } from "@/lib/on-list";
import type {
  CatalogFamilyMember,
  CatalogPage,
  CatalogResolveVariant,
  CatalogResolvedNeedsVariant,
  CatalogResolvedProduct,
  CatalogResult,
  Category,
  NeedsPage,
} from "@/lib/types";

/** Shop link is first. An unknown shop stays here; other misses open the manual form (D59–D61). */

const CATEGORIES = Object.keys(CATEGORY_LABELS) as Category[];

type ManualOffer = {
  link: string;
  message: string;
  detail: string | null;
  retryUrl: string | null;
};

type PastePhase =
  | { kind: "idle" }
  | { kind: "notUrl" }
  | { kind: "pending" }
  | { kind: "unsupported" }
  | { kind: "error"; message: string }
  | { kind: "added" }
  | { kind: "product"; url: string; product: CatalogResolvedProduct }
  | { kind: "needsVariant"; url: string; product: CatalogResolvedNeedsVariant };

const SUPPORTED_PASTE_HOSTS = [
  "shilav.co.il",
  "www.shilav.co.il",
  "motsesim.co.il",
  "www.motsesim.co.il",
  "agalease-baby.co.il",
  "www.agalease-baby.co.il",
  "baby-star.co.il",
  "www.baby-star.co.il",
  "shilav-prod.myshopify.com",
  "motsesim.myshopify.com",
  "agalease-baby.myshopify.com",
  "babystarisrael.myshopify.com",
];

const STORE_HOST = `(?:${SUPPORTED_PASTE_HOSTS.map((host) => host.replace(/\./g, "\\.")).join("|")})(?![a-z0-9-]|\\.[a-z0-9])`;

// Inside a share link the host may follow an encoded character, as in %2F%2Fwww.
const MENTIONS_STORE = new RegExp(
  `(?:^|[^a-z0-9._-]|%(?:25)*[0-9a-f]{2})${STORE_HOST}`,
  "i",
);

const BARE_STORE_LINK = new RegExp(
  `(?:^|[^a-z0-9._@-])(${STORE_HOST}(?::\\d+)?(?:[/?#][^\\s<>"']*)?)`,
  "i",
);

function extractUrl(raw: string): string | null {
  const text = raw.replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "");
  const links: string[] = text.match(/https?:\/\/[^\s<>"']+/gi) ?? [];
  const bare = text.match(BARE_STORE_LINK)?.[1];
  const found =
    links.find((one) => MENTIONS_STORE.test(one)) ??
    (bare ? `https://${bare}` : undefined) ??
    links.find((one) => one.toLowerCase().startsWith("https://")) ??
    links[0];
  return found ? found.replace(/[)\].,;:!?]+$/g, "") : null;
}

function offerFor(reason: string, link: string): ManualOffer {
  if (reason === "not_product") {
    return {
      link,
      message: copy.editor.add.pasteNotProduct,
      detail: null,
      retryUrl: null,
    };
  }
  if (reason === "not_https") {
    return {
      link,
      message: copy.editor.add.pasteUnknownHost,
      detail: null,
      retryUrl: null,
    };
  }
  if (reason === "fetch_failed") {
    return {
      link,
      message: copy.editor.add.pasteFetchFailed,
      detail: copy.editor.add.pasteFetchFailedDetail,
      retryUrl: link,
    };
  }
  return {
    link,
    message: copy.editor.add.pasteBadDocument,
    detail: null,
    retryUrl: null,
  };
}

export function AddItem({
  page,
  filters,
  shown,
  tab,
  needs,
  home,
  onList,
}: {
  page: CatalogPage;
  filters: CatalogFilters;
  shown: number;
  tab: "search" | "manual";
  needs: NeedsPage | null;
  home: boolean;
  onList: string[];
}) {
  const router = useRouter();
  const params = useSearchParams();
  const urlDraft = useRef<URLSearchParams | null>(null);
  const generation = useRef(0);
  const pendingUrl = useRef<string | null>(null);
  const hintId = useId();
  const [text, setText] = useState("");
  const [phase, setPhase] = useState<PastePhase>({ kind: "idle" });
  const [selectedVariantId, setSelectedVariantId] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [offer, setOffer] = useState<ManualOffer | null>(null);
  const [resolving, startResolve] = useTransition();
  const [saving, startSave] = useTransition();

  const showManual = offer !== null || tab === "manual";

  const paramsKey = params.toString();
  useEffect(() => {
    urlDraft.current = null;
  }, [paramsKey]);

  function go(next: Record<string, string | string[] | null>) {
    // Last URL we wrote, so a chip click and a trailing debounce compose.
    const merged = new URLSearchParams((urlDraft.current ?? params).toString());
    for (const [key, value] of Object.entries(next)) {
      merged.delete(key);
      if (value === null) continue;
      const list = Array.isArray(value) ? value : [value];
      for (const one of list) {
        if (one !== "") merged.append(key, one);
      }
    }
    merged.delete("page");
    merged.delete("offset");
    merged.delete("n");
    urlDraft.current = merged;
    const qs = merged.toString();
    router.replace(qs ? `/editor/add?${qs}` : "/editor/add");
  }

  function listed(key: string): string[] {
    return (urlDraft.current ?? params).getAll(key);
  }

  function toggleChain(slug: string) {
    const current = listed("chain");
    const next = current.includes(slug)
      ? current.filter((one) => one !== slug)
      : [...current, slug];
    go({ chain: next.length ? next : null });
  }

  function toggleNeed(key: string) {
    const current = (urlDraft.current ?? params).get("subcategory");
    go({ subcategory: current === key ? null : key, facet: null, category: null });
  }

  function clearFilters() {
    const searched = Boolean((urlDraft.current ?? params).get("q"));
    go({
      ...(searched ? { subcategory: null, facet: null } : {}),
      category: null,
      chain: null,
      vendor: null,
      min: null,
      max: null,
      band: null,
      sale: null,
      sort: null,
    });
  }

  const resetBrowse = {
    q: null,
    subcategory: null,
    facet: null,
    category: null,
    vendor: null,
    min: null,
    max: null,
    band: null,
    sale: null,
    sort: null,
  };

  function openNeed(key: string) {
    go({ ...resetBrowse, subcategory: key });
    window.scrollTo({ top: 0 });
  }

  function searchFor(query: string) {
    go({ ...resetBrowse, q: query });
  }

  function applyFilters(next: CatalogFilters) {
    go({
      category: next.category,
      chain: next.chains.length ? next.chains : null,
      vendor: next.vendors.length ? next.vendors : null,
      min: next.minShekels === null ? null : String(next.minShekels),
      max: next.maxShekels === null ? null : String(next.maxShekels),
      band: next.band,
      sale: next.sale ? "1" : null,
      sort: next.sort === "relevance" ? null : next.sort,
    });
  }

  function submit(raw: string) {
    const id = ++generation.current;
    setSaveError(null);
    setSelectedVariantId(null);

    const url = extractUrl(raw);
    if (!url) {
      pendingUrl.current = null;
      setText(raw.trim());
      setOffer(null);
      setPhase({ kind: "notUrl" });
      return;
    }

    pendingUrl.current = url;
    if (offer?.link !== url) setOffer(null);
    setText(url);
    setPhase({ kind: "pending" });
    startResolve(async () => {
      const result = await resolveCatalogLink(url);
      if (generation.current !== id) return;
      pendingUrl.current = null;
      if (!result.ok) {
        setOffer(null);
        setPhase({ kind: "error", message: result.error });
        return;
      }
      const data = result.data;
      if (data.outcome === "unresolved") {
        const echoed = typeof data.url === "string" ? data.url.trim() : "";
        const link = echoed || url;
        setText(link);
        if (data.reason === "unknown_host") {
          setOffer(null);
          setPhase({ kind: "unsupported" });
          return;
        }
        setOffer(offerFor(data.reason, link));
        setPhase({ kind: "idle" });
        return;
      }
      setOffer(null);
      if (data.outcome === "needsVariant") {
        setPhase({ kind: "needsVariant", url, product: data });
        return;
      }
      if (data.outcome === "product") {
        setPhase({ kind: "product", url, product: data });
        return;
      }
      setPhase({ kind: "error", message: copy.shell.genericError });
    });
  }

  function save() {
    if (phase.kind !== "product" && phase.kind !== "needsVariant") return;
    const variantId =
      phase.kind === "product" ? phase.product.variantId : selectedVariantId;
    if (phase.kind === "needsVariant" && !variantId) return;
    const id = generation.current;
    const url = phase.url;
    setSaveError(null);
    startSave(async () => {
      const result = await addLinkItem({ url, variantId });
      if (generation.current !== id) return;
      if (!result.ok) {
        setSaveError(result.error);
        return;
      }
      setText("");
      setSelectedVariantId(null);
      setOffer(null);
      setPhase({ kind: "added" });
    });
  }

  const variantList = phase.kind === "needsVariant" ? (phase.product.variants ?? []) : [];
  const selectedVariant = variantList.find((one) => one.id === selectedVariantId) ?? null;
  const draftOpen = phase.kind === "product" || phase.kind === "needsVariant";
  const draftProduct =
    phase.kind === "product" || phase.kind === "needsVariant" ? phase.product : null;
  const draftImage = draftProduct
    ? phase.kind === "needsVariant" && selectedVariant
      ? (selectedVariant.imageUrl ?? draftProduct.imageUrl)
      : draftProduct.imageUrl
    : null;
  const looksLikeUrl = /https?:\/\/\S/i.test(text) || BARE_STORE_LINK.test(text);
  const showHint = phase.kind === "idle" && !offer;

  return (
    <>
      <section
        className="overflow-hidden rounded-sheet bg-paper shadow-lift-md lg:max-w-[560px] lg:grid lg:grid-cols-[280px_minmax(0,1fr)]"
        aria-busy={phase.kind === "pending" || resolving || undefined}
      >
        <PasteArt
          imageUrl={draftImage}
          title={draftProduct?.title ?? ""}
          category={draftProduct?.category ?? null}
        />

        <div className="flex min-w-0 flex-col">
          <div className="px-5 pb-5 pt-5 lg:px-8 lg:pt-7">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                submit(text);
              }}
            >
              <label className="block text-start">
                <span className="block text-fine font-medium text-slate">
                  {copy.editor.add.pasteLabel}
                </span>
                <span className="relative mt-1.5 block">
                  <Icon
                    name="ic-link"
                    className="pointer-events-none absolute start-4 top-1/2 size-5 -translate-y-1/2 text-brand-deep"
                  />
                  <input
                    value={text}
                    onChange={(event) => {
                      const next = event.target.value;
                      setText(next);
                      const leftResolved =
                        (phase.kind === "product" || phase.kind === "needsVariant") &&
                        next.trim() !== phase.url;
                      const leftPending =
                        phase.kind === "pending" && next.trim() !== pendingUrl.current;
                      if (leftResolved || leftPending) {
                        generation.current += 1;
                        pendingUrl.current = null;
                        setSaveError(null);
                        setSelectedVariantId(null);
                        setPhase({ kind: "idle" });
                        return;
                      }
                      if (
                        phase.kind === "added" ||
                        phase.kind === "notUrl" ||
                        phase.kind === "error" ||
                        phase.kind === "unsupported"
                      ) {
                        setPhase({ kind: "idle" });
                      }
                    }}
                    onPaste={(event) => {
                      const pasted = event.clipboardData.getData("text");
                      if (!pasted) return;
                      event.preventDefault();
                      submit(pasted);
                    }}
                    placeholder={copy.editor.add.pastePlaceholder}
                    dir={looksLikeUrl ? "ltr" : "rtl"}
                    inputMode="url"
                    enterKeyHint="go"
                    autoComplete="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    aria-invalid={phase.kind === "notUrl" ? true : undefined}
                    aria-describedby={showHint ? hintId : undefined}
                    className={pasteInputClass(phase.kind === "notUrl", looksLikeUrl)}
                  />
                </span>
              </label>
            </form>

            {showHint ? (
              <p id={hintId} className="mt-2 text-fine text-slate">
                {copy.editor.add.pasteHint}
              </p>
            ) : null}

            {phase.kind === "unsupported" ? (
              <div className="mt-3">
                <Alert tone="info">
                  <span className="block font-medium">
                    {copy.editor.add.pasteSupportedStores}
                  </span>
                  <span className="mt-1 block text-fine font-normal text-slate">
                    {copy.editor.add.pasteSupportedManual(copy.editor.add.manualTab)}
                  </span>
                </Alert>
              </div>
            ) : null}

            {phase.kind === "pending" ? (
              <p
                role="status"
                className="mt-3 flex items-center gap-2 text-copy text-charcoal"
              >
                <Spinner />
                {copy.editor.add.pastePending}
              </p>
            ) : null}
            {phase.kind === "notUrl" ? (
              <InlineAlert>
                <p className="font-medium">{copy.editor.add.pasteNotUrl}</p>
              </InlineAlert>
            ) : null}
            {phase.kind === "error" ? (
              <InlineAlert>
                <p className="font-medium">{phase.message}</p>
              </InlineAlert>
            ) : null}
            {phase.kind === "added" ? (
              <div className="mt-3">
                <SavedStatus>{copy.editor.add.added}</SavedStatus>
              </div>
            ) : null}
            {offer ? (
              <InlineAlert>
                <p className="font-medium">{offer.message}</p>
                {offer.detail ? <p className="mt-1">{offer.detail}</p> : null}
              </InlineAlert>
            ) : null}
            {offer?.retryUrl ? (
              <button
                type="button"
                disabled={resolving || phase.kind === "pending"}
                onClick={() => {
                  if (offer.retryUrl) submit(offer.retryUrl);
                }}
                className="press focus-ring mt-3 flex h-12 items-center rounded-pill bg-cloud px-6 text-copy font-medium text-charcoal hover:bg-hairline motion-safe:transition-colors disabled:opacity-50"
              >
                {copy.editor.add.pasteRetry}
              </button>
            ) : null}

            {draftProduct ? (
              <ResolvedBody
                product={draftProduct}
                priceAgorot={
                  phase.kind === "product"
                    ? phase.product.priceAgorot
                    : (selectedVariant?.priceAgorot ?? null)
                }
                variants={phase.kind === "needsVariant" ? variantList : null}
                selectedVariantId={selectedVariantId}
                onSelect={setSelectedVariantId}
              />
            ) : null}
          </div>

          {draftProduct ? (
            <div className="mt-auto border-t border-hairline px-5 pb-5 pt-4 lg:px-8 lg:pb-6">
              {saveError ? (
                <InlineAlert className="mb-3">
                  <p className="font-medium">{saveError}</p>
                </InlineAlert>
              ) : null}
              <Button
                type="button"
                disabled={
                  saving || !(phase.kind === "product" || Boolean(selectedVariantId))
                }
                pending={saving}
                fit
                onClick={save}
              >
                {copy.editor.add.manualSubmit}
              </Button>
            </div>
          ) : null}
        </div>
      </section>

      {!draftOpen ? (
        <>
          <div className="mt-5 flex h-14 rounded-pill bg-paper p-1.5 shadow-lift-xs lg:mt-6 lg:max-w-[420px]">
            <Tab
              active={!showManual}
              icon="ic-store"
              onClick={() => {
                setOffer(null);
                if (tab !== "search") go({ tab: null });
              }}
            >
              {copy.editor.add.searchTab}
            </Tab>
            <Tab
              active={showManual}
              icon="ic-plus"
              onClick={() => {
                if (tab !== "manual") go({ tab: "manual" });
              }}
            >
              {copy.editor.add.manualTab}
            </Tab>
          </div>

          {showManual ? (
            <ManualTab key={offer?.link ?? "manual"} />
          ) : (
            <SearchTab
              page={page}
              filters={filters}
              shown={shown}
              needs={needs}
              home={home}
              onList={onList}
              onReplace={go}
              onOpenNeed={openNeed}
              onBackToNeeds={() => go(resetBrowse)}
              onSearchFor={searchFor}
              onToggleChain={toggleChain}
              onToggleNeed={toggleNeed}
              onClearFilters={clearFilters}
              onApplyFilters={applyFilters}
            />
          )}
        </>
      ) : null}
    </>
  );
}

function pasteInputClass(invalid: boolean, url: boolean): string {
  if (invalid) {
    return "focus-ring h-14 w-full rounded-tile border-2 border-alert bg-alert-wash ps-12 pe-4 text-copy text-graphite outline-none focus:bg-paper";
  }
  if (url) {
    return "ltr-token focus-ring h-14 w-full truncate rounded-tile bg-cloud pe-12 ps-4 text-fine text-graphite outline-none focus:bg-paper";
  }
  return "focus-ring h-14 w-full rounded-tile bg-cloud ps-12 pe-4 text-copy text-graphite outline-none placeholder:text-placeholder focus:bg-paper";
}

function PasteArt({
  imageUrl,
  title,
  category,
}: {
  imageUrl: string | null;
  title: string;
  category: Category | null;
}) {
  return (
    <div
      aria-hidden="true"
      className="pastel-field relative grid place-items-center overflow-hidden px-6 py-5 lg:py-8"
    >
      {imageUrl ? (
        <span className="relative block">
          <span className="relative block size-36 overflow-hidden rounded-thumb bg-paper p-2 shadow-lift-md lg:size-52">
            <span className="relative block size-full">
              <ItemImage
                src={imageUrl}
                alt=""
                category={category}
                title={title}
                sizes="208px"
              />
            </span>
          </span>
          <Icon
            name="sh-burst"
            className="absolute -top-4 -end-4 size-12 rotate-12 fill-sticker drop-shadow-[0_6px_10px_color-mix(in_srgb,var(--color-charcoal)_18%,transparent)] lg:size-14"
          />
        </span>
      ) : (
        <C3PasteBrowser />
      )}
    </div>
  );
}

function ResolvedBody({
  product,
  priceAgorot,
  variants,
  selectedVariantId,
  onSelect,
}: {
  product: CatalogResolvedProduct | CatalogResolvedNeedsVariant;
  priceAgorot: number | null;
  variants: CatalogResolveVariant[] | null;
  selectedVariantId: string | null;
  onSelect: (id: string) => void;
}) {
  const headingId = useId();
  const title = product.title ?? "";
  const chain = product.chainNameHe?.trim() ? product.chainNameHe : null;

  return (
    <div className="mt-5">
      <h2 dir="auto" className="text-title font-medium text-graphite">
        {title}
      </h2>
      {chain || product.canonicalUrl ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {chain ? <ShopPill name={chain} /> : null}
          {product.canonicalUrl ? (
            <SiteLink href={product.canonicalUrl} chain={chain} />
          ) : null}
        </div>
      ) : null}
      {priceAgorot !== null ? (
        <div className="mt-3 rounded-tile bg-brand-softer px-4 py-3">
          <Price agorot={priceAgorot} size="h2" />
          <span className="mt-1.5 block text-fine text-slate">
            {copy.item.priceMayDiffer}
          </span>
        </div>
      ) : null}

      {variants ? (
        <div role="group" aria-labelledby={headingId} className="mt-5">
          <h3 id={headingId} className="text-fine font-medium text-slate">
            {copy.editor.add.pasteVariantHeading}
          </h3>
          <div className="mt-2 flex flex-wrap gap-2">
            {variants.map((variant) => {
              const on = variant.id === selectedVariantId;
              return (
                <button
                  key={variant.id}
                  type="button"
                  aria-pressed={on}
                  onClick={() => onSelect(variant.id)}
                  className={`press focus-ring flex h-11 items-center gap-1.5 rounded-pill px-4 text-fine font-medium motion-safe:transition-colors ${
                    on
                      ? "bg-charcoal text-paper"
                      : "border border-hairline-strong bg-paper text-charcoal hover:bg-snow"
                  }`}
                >
                  {on ? <Icon name="ic-check" className="size-4" /> : null}
                  <span dir="auto">{variant.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function Tab({
  active,
  icon,
  onClick,
  children,
}: {
  active: boolean;
  icon: IconName;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className="press focus-ring flex flex-1 items-center justify-center gap-2 rounded-pill text-copy font-medium text-slate aria-pressed:bg-charcoal aria-pressed:text-paper aria-pressed:shadow-lift-xs motion-safe:transition-colors"
    >
      <Icon name={icon} className="size-5" />
      {children}
    </button>
  );
}

const SEARCH_DEBOUNCE_MS = 300;

function SearchTab({
  page,
  filters,
  shown,
  needs,
  home,
  onList,
  onReplace,
  onOpenNeed,
  onBackToNeeds,
  onSearchFor,
  onToggleChain,
  onToggleNeed,
  onClearFilters,
  onApplyFilters,
}: {
  page: CatalogPage;
  filters: CatalogFilters;
  shown: number;
  needs: NeedsPage | null;
  home: boolean;
  onList: string[];
  onReplace: (next: Record<string, string | string[] | null>) => void;
  onOpenNeed: (key: string) => void;
  onBackToNeeds: () => void;
  onSearchFor: (query: string) => void;
  onToggleChain: (slug: string) => void;
  onToggleNeed: (key: string) => void;
  onClearFilters: () => void;
  onApplyFilters: (next: CatalogFilters) => void;
}) {
  const searchId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const timer = useRef<number | null>(null);
  const pushed = useRef(filters.q);
  const onReplaceRef = useRef(onReplace);
  const [text, setText] = useState(filters.q);
  const [searching, startTransition] = useTransition();
  const listboxId = useId();
  const [focused, setFocused] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [active, setActive] = useState(-1);
  const suggestions = focused && !dismissed ? suggestNeeds(needs, text) : [];
  const suggesting = suggestions.length > 0;

  useEffect(() => {
    onReplaceRef.current = onReplace;
  }, [onReplace]);

  useEffect(() => {
    if (filters.q === pushed.current) return;
    pushed.current = filters.q;
    if (timer.current !== null) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
    setText(filters.q);
  }, [filters.q]);

  useEffect(() => {
    return () => {
      if (timer.current !== null) window.clearTimeout(timer.current);
    };
  }, []);

  function commit(raw: string) {
    const next = raw.trim();
    if (timer.current !== null) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
    if (next === pushed.current) return;
    pushed.current = next;
    startTransition(() =>
      onReplaceRef.current({
        q: next || null,
        subcategory: null,
        facet: null,
        band: null,
      }),
    );
  }

  function onInput(value: string) {
    setText(value);
    setDismissed(false);
    setActive(-1);
    if (timer.current !== null) window.clearTimeout(timer.current);
    if (value.trim() === "") {
      timer.current = null;
      commit("");
      return;
    }
    timer.current = window.setTimeout(() => commit(value), SEARCH_DEBOUNCE_MS);
  }

  function pickNeed(key: string) {
    if (timer.current !== null) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
    setText("");
    setDismissed(true);
    pushed.current = "";
    onOpenNeed(key);
    inputRef.current?.blur();
  }

  function onSuggestKey(event: KeyboardEvent<HTMLInputElement>) {
    if (!suggesting) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((index) => {
        const next = index + step;
        if (next < -1) return suggestions.length - 1;
        return next >= suggestions.length ? -1 : next;
      });
    } else if (event.key === "Enter" && active >= 0 && active < suggestions.length) {
      event.preventDefault();
      pickNeed(suggestions[active].need.key);
    } else if (event.key === "Escape") {
      setDismissed(true);
    }
  }

  function clearQuery() {
    setText("");
    commit("");
    inputRef.current?.focus();
  }

  return (
    <section aria-busy={searching} className="mt-4 rounded-sheet bg-paper shadow-lift-sm">
      <div className="px-4 pb-4 pt-5 lg:px-7 lg:pt-6">
        <form
          role="search"
          aria-label={copy.editor.add.search}
          onSubmit={(event) => {
            event.preventDefault();
            setDismissed(true);
            commit(text);
          }}
          className="flex items-center gap-2"
        >
          <div className="relative min-w-0 flex-1">
            <label htmlFor={searchId} className="sr-only">
              {copy.editor.add.search}
            </label>
            <Icon
              name="ic-search"
              className="pointer-events-none absolute start-4 top-1/2 size-5 -translate-y-1/2 text-slate"
            />
            <input
              id={searchId}
              ref={inputRef}
              value={text}
              role="combobox"
              autoComplete="off"
              aria-autocomplete="list"
              aria-expanded={suggesting}
              aria-controls={listboxId}
              aria-activedescendant={
                suggesting && active >= 0 && active < suggestions.length
                  ? `${listboxId}-${active}`
                  : undefined
              }
              onFocus={() => setFocused(true)}
              onBlur={() => {
                setFocused(false);
                setActive(-1);
              }}
              onKeyDown={onSuggestKey}
              onChange={(event) => onInput(event.target.value)}
              placeholder={copy.editor.add.searchPlaceholder}
              className={`focus-ring h-14 w-full rounded-pill bg-cloud ps-12 text-copy text-graphite outline-none placeholder:text-placeholder focus:bg-paper ${
                text ? "pe-12" : "pe-4"
              }`}
            />
            {text ? (
              <button
                type="button"
                aria-label={copy.editor.add.clear}
                onClick={clearQuery}
                className="press focus-ring absolute end-2 top-1/2 grid size-10 -translate-y-1/2 place-items-center rounded-full text-slate hover:bg-snow hover:text-charcoal"
              >
                <Icon name="ic-close" className="size-5" />
              </button>
            ) : null}
            <NeedSuggestions
              id={listboxId}
              suggestions={suggestions}
              active={active}
              onPick={pickNeed}
            />
            <span className="sr-only" aria-live="polite">
              {suggesting ? copy.editor.add.suggestions(suggestions.length) : ""}
            </span>
          </div>
          <button
            type="submit"
            className="press focus-ring flex h-14 shrink-0 items-center rounded-pill bg-brand-deep px-5 text-copy font-medium text-paper shadow-lift-sm hover:bg-brand-hover active:bg-brand-press motion-safe:transition-colors lg:px-8"
          >
            {copy.editor.add.search}
          </button>
        </form>
        {filters.subcategory && !filters.q ? (
          <SubcategoryHeader
            subcategory={filters.subcategory}
            facet={filters.facet}
            facets={page.facets.titleFacets ?? []}
            onBack={onBackToNeeds}
            onFacet={(facet) => onReplace({ facet })}
          />
        ) : null}
        {home && needs ? null : (
          <CatalogFilterBar
            filters={filters}
            facets={page.facets}
            total={page.total}
            onToggleChain={onToggleChain}
            onToggleNeed={onToggleNeed}
            onClear={onClearFilters}
            onApply={onApplyFilters}
          />
        )}
      </div>

      {home && needs ? (
        <NeedsHome
          needs={needs}
          onOpen={onOpenNeed}
          onToggleChain={onToggleChain}
          onClearChains={onClearFilters}
          onSearch={(query) => {
            setText(query);
            pushed.current = query;
            onSearchFor(query);
          }}
        />
      ) : (
        <>
          {page.subcategoryHint &&
          !filters.subcategory &&
          !needChips(page.facets.subcategories ?? [], page.total, null).some(
            (chip) => chip.value === page.subcategoryHint?.value,
          ) ? (
            <div className="border-t border-hairline px-4 pt-4 lg:px-7">
              <button
                type="button"
                data-testid="catalog-jump"
                onClick={() => onOpenNeed(page.subcategoryHint!.value)}
                className="press focus-ring -ms-1 flex min-h-11 items-center gap-1 rounded-pill px-1 text-copy font-medium text-brand-link hover:underline"
              >
                {copy.editor.add.jumpTo(
                  needLabel(page.subcategoryHint.value),
                  page.subcategoryHint.count,
                )}
                <Icon name="ic-chev-end" className="size-4" />
              </button>
            </div>
          ) : null}
          <CatalogResultList
            key={filterKey(filters)}
            page={page}
            filters={filters}
            shown={shown}
            onList={onList}
            onClear={onClearFilters}
          />
        </>
      )}
    </section>
  );
}

function NeedSuggestions({
  id,
  suggestions,
  active,
  onPick,
}: {
  id: string;
  suggestions: NeedSuggestion[];
  active: number;
  onPick: (key: string) => void;
}) {
  return (
    <ul
      id={id}
      role="listbox"
      aria-label={copy.editor.add.search}
      data-testid="need-suggestions"
      hidden={suggestions.length === 0}
      className="absolute inset-x-0 top-full z-30 mt-2 overflow-hidden rounded-tile border border-hairline bg-paper py-1 shadow-lift-md"
    >
      {suggestions.map(({ need, department }, index) => {
        const label = needLabel(need.key);
        return (
          <li
            key={need.key}
            id={`${id}-${index}`}
            role="option"
            aria-selected={index === active}
            data-need={need.key}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => onPick(need.key)}
            className="flex min-h-14 cursor-pointer items-center gap-3 px-3 py-2 hover:bg-snow aria-selected:bg-snow"
          >
            <span
              className="relative size-10 shrink-0 overflow-hidden rounded-tile bg-snow"
              aria-hidden="true"
            >
              {need.thumbnails[0] ? (
                <ItemImage
                  src={need.thumbnails[0]}
                  alt=""
                  category={null}
                  title={label}
                  sizes="40px"
                />
              ) : null}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-copy font-medium text-graphite">
                {label}
              </span>
              <span className="block text-fine text-slate">
                {NEED_DEPARTMENTS[department]} ·{" "}
                <span className="ltr-token tabular-nums">
                  {need.total.toLocaleString("en-US")}
                </span>
              </span>
            </span>
            {need.onList ? (
              <Icon name="ic-check" className="size-4 shrink-0 text-brand-deep" />
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

function SubcategoryHeader({
  subcategory,
  facet,
  facets,
  onBack,
  onFacet,
}: {
  subcategory: string;
  facet: string | null;
  facets: { value: string; count: number }[];
  onBack: () => void;
  onFacet: (facet: string | null) => void;
}) {
  const why = NEEDS[subcategory]?.why;
  return (
    <div data-testid="subcategory-header" className="mt-4">
      <button
        type="button"
        onClick={onBack}
        className="press focus-ring -ms-1 flex h-9 items-center gap-1 rounded-pill px-1 text-fine font-medium text-brand-link"
      >
        <Icon name="ic-chev-start" className="size-4" />
        {copy.editor.add.needsBack}
      </button>
      <h2 className="mt-1 text-title font-medium text-graphite">
        {needLabel(subcategory)}
      </h2>
      {why ? <p className="mt-0.5 text-fine text-slate">{why}</p> : null}
      {facets.length > 0 ? (
        <div className="no-scrollbar -me-4 mt-3 flex gap-2 overflow-x-auto pe-4">
          {facets.map((one) => {
            const on = facet === one.value;
            return (
              <button
                key={one.value}
                type="button"
                aria-pressed={on}
                onClick={() => onFacet(on ? null : one.value)}
                className="group press focus-ring flex h-10 shrink-0 items-center gap-1.5 rounded-pill border border-hairline-strong bg-paper px-3.5 text-fine font-medium text-charcoal hover:bg-snow aria-pressed:border-transparent aria-pressed:bg-charcoal aria-pressed:text-paper motion-safe:transition-colors"
              >
                <span>{one.value}</span>
                <span className="ltr-token font-normal tabular-nums text-slate group-aria-pressed:text-paper/70">
                  {one.count.toLocaleString("en-US")}
                </span>
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}

function CatalogResultList({
  page,
  filters,
  shown,
  onList,
  onClear,
}: {
  page: CatalogPage;
  filters: CatalogFilters;
  shown: number;
  onList: string[];
  onClear: () => void;
}) {
  const listed = new Set(onList);
  const sentinel = useRef<HTMLDivElement>(null);
  const [expanded, setExpanded] = useState(shown > CATALOG_FIRST_SCREEN);
  const [extra, setExtra] = useState<CatalogResult[]>([]);
  const [exhausted, setExhausted] = useState(false);
  const [loading, startTransition] = useTransition();
  const loaded = [...page.results];
  const seen = new Set(page.results.map((result) => result.id));
  for (const result of extra) {
    if (seen.has(result.id)) continue;
    seen.add(result.id);
    loaded.push(result);
  }
  const rows = expanded ? loaded : loaded.slice(0, CATALOG_FIRST_SCREEN);
  const filtered = activeFilterCount(filters) > 0;
  const more = loaded.length < page.total && !exhausted;

  function loadMore() {
    if (loading) return;
    const offset = loaded.length;
    startTransition(async () => {
      const result = await searchCatalog(filters, offset);
      if (!result.ok) return;
      const known = new Set(loaded.map((item) => item.id));
      const fresh = result.data.results.filter((item) => !known.has(item.id));
      if (fresh.length === 0) {
        setExhausted(true);
        return;
      }
      setExtra((current) => [...current, ...fresh]);
    });
  }

  useEffect(() => {
    if (!expanded) return;
    const url = new URL(window.location.href);
    const next = String(Math.min(rows.length, 48));
    if (url.searchParams.get("n") === next) return;
    url.searchParams.set("n", next);
    window.history.replaceState(window.history.state, "", url);
  }, [expanded, rows.length]);

  useEffect(() => {
    const node = sentinel.current;
    if (!expanded || !more || !node) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) loadMore();
      },
      { rootMargin: "600px 0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  });

  if (rows.length === 0) {
    if (filtered) {
      return (
        <div className="flex flex-col items-start gap-3 border-t border-hairline px-5 py-6 lg:px-7">
          <p className="text-copy text-charcoal">{copy.editor.add.noFilteredResults}</p>
          <button
            type="button"
            onClick={onClear}
            className="press focus-ring flex h-11 items-center rounded-pill bg-cloud px-5 text-copy font-medium text-charcoal hover:bg-snow motion-safe:transition-colors"
          >
            {copy.editor.add.clearFilters}
          </button>
        </div>
      );
    }
    return <EmptyResults searched={Boolean(filters.q)} />;
  }

  return (
    <div
      aria-busy={loading || undefined}
      className="border-t border-hairline px-4 pb-4 pt-4 lg:px-7"
    >
      <p data-testid="catalog-result-count" className="text-fine font-medium text-slate">
        <span className="ltr-token">{page.total.toLocaleString("en-US")}</span>{" "}
        {copy.editor.add.results}
      </p>
      <ul
        role="list"
        data-testid="catalog-results"
        className="-mx-4 mt-3 grid grid-cols-2 gap-3 md:grid-cols-3 lg:-mx-7 lg:grid-cols-4 lg:gap-5 xl:grid-cols-5"
      >
        {rows.map((result) => (
          <ResultRow key={result.id} result={result} listed={listed} />
        ))}
      </ul>
      {!expanded && page.total > rows.length ? (
        <div className="mt-4 flex justify-center">
          <button
            type="button"
            data-testid="catalog-show-all"
            onClick={() => {
              setExpanded(true);
              if (loaded.length <= CATALOG_FIRST_SCREEN) loadMore();
            }}
            className="press focus-ring flex h-12 items-center rounded-pill bg-cloud px-6 text-copy font-medium text-charcoal hover:bg-snow motion-safe:transition-colors"
          >
            {copy.editor.add.showAll(page.total)}
          </button>
        </div>
      ) : null}
      {expanded && more ? (
        <div ref={sentinel} className="h-px" aria-hidden="true" />
      ) : null}
      {expanded && more ? (
        <div className="mt-4 flex justify-center">
          <button
            type="button"
            onClick={loadMore}
            disabled={loading}
            className="press focus-ring flex h-12 items-center rounded-pill bg-cloud px-6 text-copy font-medium text-charcoal hover:bg-snow disabled:opacity-50 motion-safe:transition-colors"
          >
            {copy.editor.add.showMore}
          </button>
        </div>
      ) : null}
      {expanded ? (
        <p
          data-testid="catalog-shown"
          role="status"
          className="sticky bottom-3 mx-auto mt-4 w-fit rounded-pill bg-charcoal/90 px-4 py-2 text-fine font-medium text-paper shadow-lift-sm"
        >
          {copy.editor.add.shownOf(rows.length, page.total)}
        </p>
      ) : null}
    </div>
  );
}

function EmptyResults({ searched }: { searched: boolean }) {
  return (
    <div className="flex items-center gap-4 border-t border-hairline px-5 py-6 lg:px-7">
      {searched ? (
        <span
          aria-hidden="true"
          className="pastel-field grid size-14 shrink-0 place-items-center rounded-full text-brand-deep"
        >
          <Icon name="ic-search" className="size-7" />
        </span>
      ) : (
        <span
          aria-hidden="true"
          className="grid size-14 shrink-0 place-items-center rounded-full bg-sticker text-graphite"
        >
          <Icon name="ic-gift" className="size-7" />
        </span>
      )}
      <p className="text-copy text-charcoal">
        {searched ? copy.editor.add.noResults : copy.editor.add.browsePrompt}
      </p>
    </div>
  );
}

function ResultRow({ result, listed }: { result: CatalogResult; listed: Set<string> }) {
  const family = result.family ?? [];
  const [justAdded, setAdded] = useState(false);
  const [picking, setPicking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  const onList =
    isOnList(listed, result.chainSlug, result.externalId) ||
    family.some((member) => isOnList(listed, result.chainSlug, member.externalId));
  const added = justAdded || onList;

  function add(id: string) {
    startTransition(async () => {
      setError(null);
      const outcome = await addCatalogItem(id);
      if (outcome.ok) {
        setAdded(true);
        setPicking(false);
      } else setError(outcome.error);
    });
  }

  return (
    <li className="group flex h-full min-w-0 w-full flex-col overflow-hidden rounded-tile border border-hairline bg-paper hover:shadow-lift-sm motion-safe:transition">
      <ItemCardFace
        imageUrl={result.imageUrl}
        alt={result.title}
        category={result.category}
        title={result.title}
        chainNameHe={result.chainNameHe}
        priceAgorot={result.priceAgorot}
        compareAtAgorot={result.compareAtAgorot}
        fill
        footer={
          <span className="mt-2 flex flex-col gap-2">
            {family.length > 1 ? (
              <span
                data-testid="catalog-colours"
                className="text-fine font-medium text-slate"
              >
                {copy.editor.add.colours(family.length)}
              </span>
            ) : null}
            <SiteLink href={result.canonicalUrl} chain={result.chainNameHe} truncate />
            <button
              type="button"
              disabled={pending || added}
              onClick={() => (family.length > 1 ? setPicking(true) : add(result.id))}
              className={
                added
                  ? "flex h-11 w-full items-center justify-center gap-1.5 whitespace-nowrap rounded-pill bg-brand-soft px-4 text-fine font-medium text-brand-deep disabled:opacity-100"
                  : "press focus-ring flex h-11 w-full items-center justify-center whitespace-nowrap rounded-pill bg-brand-deep px-4 text-fine font-medium text-paper disabled:opacity-60"
              }
            >
              {added ? <Icon name="ic-check" className="size-4" /> : null}
              {justAdded
                ? copy.editor.add.added
                : onList
                  ? copy.editor.add.onList
                  : copy.editor.add.addThis}
            </button>
            {error && !picking ? <RowError message={error} /> : null}
          </span>
        }
      />
      {picking ? (
        <ColourPicker
          members={family}
          category={result.category}
          pending={pending}
          error={error}
          onPick={add}
          onClose={() => setPicking(false)}
        />
      ) : null}
    </li>
  );
}

function RowError({ message }: { message: string }) {
  return (
    <span
      role="alert"
      className="flex items-center gap-2 text-fine font-medium text-alert-ink"
    >
      <span
        aria-hidden="true"
        className="grid size-5 shrink-0 place-items-center rounded-full bg-alert text-badge text-paper"
      >
        !
      </span>
      {message}
    </span>
  );
}

/** A family card never adds its representative silently (D60 spirit). */
function ColourPicker({
  members,
  category,
  pending,
  error,
  onPick,
  onClose,
}: {
  members: CatalogFamilyMember[];
  category: Category;
  pending: boolean;
  error: string | null;
  onPick: (id: string) => void;
  onClose: () => void;
}) {
  const titleId = useId();
  const names = colourNames(members.map((member) => member.sourceTitle ?? member.title));
  return (
    <Sheet onClose={onClose} labelledBy={titleId} trapFocus>
      <div className="px-5 pb-6 pt-5">
        <h2 id={titleId} className="pe-12 text-title font-medium text-graphite">
          {copy.editor.add.pickColour}
        </h2>
        {error ? (
          <div className="mt-3">
            <RowError message={error} />
          </div>
        ) : null}
        <ul
          role="list"
          data-testid="colour-options"
          className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3"
        >
          {members.map((member, index) => (
            <li key={member.id}>
              <button
                type="button"
                disabled={pending}
                onClick={() => onPick(member.id)}
                className="press focus-ring flex w-full flex-col overflow-hidden rounded-tile border border-hairline bg-paper text-start hover:shadow-lift-sm disabled:opacity-60 motion-safe:transition"
              >
                <span className="relative aspect-square w-full bg-snow">
                  <ItemImage
                    src={member.imageUrl}
                    alt={member.sourceTitle ?? member.title}
                    category={category}
                    title={member.title}
                    sizes="160px"
                  />
                </span>
                <span
                  dir="auto"
                  className="line-clamp-2 px-2.5 py-2 text-fine text-graphite"
                >
                  {names[index]}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Sheet>
  );
}

/** Each title without the words every colourway shares, so the colour is what shows. */
function colourNames(titles: string[]): string[] {
  const split = titles.map((title) => title.split("|")[0].trim().split(/\s+/));
  let shared = 0;
  while (
    split.every(
      (words) => words.length > shared + 1 && words[shared] === split[0][shared],
    )
  ) {
    shared += 1;
  }
  return split.map((words, index) =>
    shared > 0 ? words.slice(shared).join(" ") : titles[index],
  );
}

function ManualTab() {
  const router = useRouter();
  const categoryLabelId = useId();
  const [title, setTitle] = useState("");
  const [price, setPrice] = useState("");
  const [category, setCategory] = useState<Category | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  const shekels = Number(price);
  const priceAgorot =
    price.trim() === "" || !Number.isFinite(shekels) ? null : Math.round(shekels * 100);

  return (
    <form
      className="mt-4 overflow-hidden rounded-sheet bg-paper shadow-lift-sm lg:max-w-[560px]"
      onSubmit={(event) => {
        event.preventDefault();
        setError(null);
        startTransition(async () => {
          const result = await addManualItem({
            title: title.trim(),
            priceAgorot,
            category,
          });
          if (result.ok) router.push("/editor");
          else setError(result.error);
        });
      }}
    >
      <div className="grid gap-5 px-5 pb-6 pt-6 lg:px-8 lg:pt-7">
        <TextField
          label={copy.editor.add.manualTitleLabel}
          value={title}
          onChange={setTitle}
          placeholder={copy.editor.add.manualTitlePlaceholder}
        />

        <label className="block text-start">
          <span className="block text-fine font-medium text-slate">
            {copy.editor.add.manualPriceLabel}
          </span>
          <input
            type="number"
            inputMode="numeric"
            min={1}
            value={price}
            onChange={(event) => setPrice(event.target.value)}
            placeholder={copy.editor.add.manualPricePlaceholder}
            className="focus-ring mt-1.5 h-14 w-full rounded-tile bg-cloud px-4 text-copy text-graphite outline-none placeholder:text-placeholder focus:bg-paper"
          />
        </label>

        <div>
          <p id={categoryLabelId} className="text-fine font-medium text-slate">
            {copy.editor.add.manualCategoryLabel}
          </p>
          <div
            role="group"
            aria-labelledby={categoryLabelId}
            className="mt-1.5 flex flex-wrap gap-2"
          >
            {CATEGORIES.map((one) => {
              const on = category === one;
              return (
                <ChoiceChip
                  key={one}
                  pressed={on}
                  onClick={() => setCategory(on ? null : one)}
                >
                  {CATEGORY_LABELS[one]}
                </ChoiceChip>
              );
            })}
          </div>
        </div>
      </div>

      <div className="border-t border-hairline px-5 pb-5 pt-4 lg:px-8 lg:pb-6">
        {error ? (
          <InlineAlert className="mb-3">
            <p className="font-medium">{error}</p>
          </InlineAlert>
        ) : null}
        <Button
          type="submit"
          disabled={pending || title.trim().length < 2}
          pending={pending}
          fit
        >
          {copy.editor.add.manualSubmit}
        </Button>
      </div>
    </form>
  );
}

function ChoiceChip({
  pressed,
  onClick,
  children,
}: {
  pressed: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className="press focus-ring flex h-11 shrink-0 items-center rounded-pill border border-hairline-strong bg-paper px-4 text-fine font-medium text-charcoal hover:bg-snow aria-pressed:border-transparent aria-pressed:bg-charcoal aria-pressed:text-paper motion-safe:transition-colors"
    >
      {children}
    </button>
  );
}

function ShopPill({ name }: { name: string }) {
  return (
    <span className="inline-flex h-8 items-center gap-1.5 rounded-pill bg-brand-softer px-3 text-fine font-medium text-charcoal">
      <Icon name="ic-store" className="size-4 text-brand-deep" />
      {name}
    </span>
  );
}

function SiteLink({
  href,
  chain,
  truncate = false,
}: {
  href: string;
  chain: string | null;
  truncate?: boolean;
}) {
  const label = copy.editor.viewOnSite(chain);
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={
        truncate
          ? "focus-ring flex h-11 w-full min-w-0 items-center gap-1 overflow-hidden text-fine font-medium text-brand-link hover:underline"
          : "focus-ring inline-flex h-11 items-center gap-1 text-fine font-medium text-brand-link hover:underline"
      }
    >
      {truncate ? <span className="min-w-0 truncate">{label}</span> : label}
      <Icon name="ic-external" className="size-4 shrink-0" />
    </a>
  );
}

function InlineAlert({
  children,
  className = "mt-3",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={`flex items-start gap-2.5 rounded-tile bg-alert-wash px-4 py-3 text-fine text-alert-ink ${className}`}
    >
      <span
        aria-hidden="true"
        className="grid size-6 shrink-0 place-items-center rounded-full bg-alert font-medium text-paper"
      >
        !
      </span>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

function Spinner() {
  return (
    <svg
      className="spin size-5 text-brand-deep"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle
        cx="12"
        cy="12"
        r="8"
        stroke="currentColor"
        strokeWidth="2.4"
        opacity="0.35"
      />
      <path
        d="M12 4a8 8 0 0 1 8 8"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
