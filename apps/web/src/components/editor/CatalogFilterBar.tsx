"use client";

import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { searchCatalog } from "@/app/editor/actions";
import { Sheet } from "@/components/sheets/SheetShell";
import { Button } from "@/components/ui/Button";
import { Switch } from "@/components/ui/Switch";
import {
  activeFilterCount,
  filterKey,
  type CatalogBand,
  type CatalogFilters,
  type CatalogSort,
} from "@/lib/catalog-query";
import { PRICE_BANDS as RELATIVE_BANDS, copy, needLabel } from "@/lib/copy";
import type {
  CatalogChainFacet,
  CatalogFacets,
  CatalogPriceBand,
  CatalogValueFacet,
} from "@/lib/types";

const CHAIN_ORDER = ["shilav", "motsetsim", "agalis", "baby-star"];
const MAX_CHAINS = 10;
const MAX_VENDORS = 20;

const PRICE_BANDS = [
  { id: "to-100", min: null, max: 100 },
  { id: "100-300", min: 100, max: 300 },
  { id: "300-1000", min: 300, max: 1000 },
  { id: "over-1000", min: 1000, max: null },
] as const;

const SORTS: { id: CatalogSort; label: string }[] = [
  { id: "relevance", label: copy.editor.add.sortRelevance },
  { id: "price_asc", label: copy.editor.add.sortPriceAsc },
  { id: "price_desc", label: copy.editor.add.sortPriceDesc },
];

const chipClass =
  "press focus-ring flex h-11 shrink-0 items-center rounded-pill border border-hairline-strong bg-paper px-4 text-fine font-medium text-charcoal hover:bg-snow aria-pressed:border-transparent aria-pressed:bg-charcoal aria-pressed:text-paper motion-safe:transition-colors";

export function orderedChains(chains: CatalogChainFacet[]): CatalogChainFacet[] {
  const rank = (slug: string) => {
    const index = CHAIN_ORDER.indexOf(slug);
    return index === -1 ? CHAIN_ORDER.length : index;
  };
  return [...chains].sort(
    (a, b) => rank(a.slug) - rank(b.slug) || a.slug.localeCompare(b.slug),
  );
}

const MAX_NEED_CHIPS = 5;

/** Needs worth a chip for these results: a real share of them, never the long tail. */
export function needChips(
  facets: CatalogValueFacet[],
  total: number,
  selected: string | null,
): CatalogValueFacet[] {
  const real = facets.filter((one) => one.value !== "other");
  const picked = real
    .filter((one) => one.count >= 3 && one.count >= total * 0.08)
    .sort((a, b) => b.count - a.count)
    .slice(0, MAX_NEED_CHIPS);
  if (selected) {
    const current = real.find((one) => one.value === selected) ?? {
      value: selected,
      count: 0,
    };
    return [current, ...picked.filter((one) => one.value !== selected)];
  }
  if (total < 8 || picked.length < 2 || picked[0].count >= total * 0.9) return [];
  return picked;
}

function activeBand(min: number | null, max: number | null): string | null {
  return PRICE_BANDS.find((band) => band.min === min && band.max === max)?.id ?? null;
}

function vendorSelected(vendors: string[], value: string): boolean {
  const key = value.trim().toLowerCase();
  return vendors.some((one) => one.trim().toLowerCase() === key);
}

export function CatalogFilterBar({
  filters,
  facets,
  total,
  onToggleChain,
  onToggleNeed,
  onClear,
  onApply,
}: {
  filters: CatalogFilters;
  facets: CatalogFacets;
  total: number;
  onToggleChain: (slug: string) => void;
  onToggleNeed: (key: string) => void;
  onClear: () => void;
  onApply: (next: CatalogFilters) => void;
}) {
  const titleId = useId();
  const storesId = useId();
  const brandId = useId();
  const brandSearchId = useId();
  const priceId = useId();
  const sortName = useId();
  const filterButtonRef = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(filters);
  const draftRef = useRef(draft);
  const [brandQuery, setBrandQuery] = useState("");
  const [previewTotal, setPreviewTotal] = useState(total);
  const [previewFacets, setPreviewFacets] = useState(facets);
  const browsing = Boolean(filters.subcategory) && !filters.q;
  const narrowed = Boolean(filters.subcategory) && !browsing;
  const count = activeFilterCount(filters);
  const needs = browsing
    ? []
    : needChips(facets.subcategories ?? [], total, narrowed ? filters.subcategory : null);
  const draftKey = filterKey(draft);
  const appliedKey = filterKey(filters);

  useLayoutEffect(() => {
    draftRef.current = draft;
  }, [draft]);

  useEffect(() => {
    if (!open || draftKey === appliedKey) return;
    let cancel = false;
    const timer = window.setTimeout(() => {
      void (async () => {
        const result = await searchCatalog(draft, 0);
        if (cancel || !result.ok) return;
        setPreviewTotal(result.data.total);
        setPreviewFacets(result.data.facets);
      })();
    }, 200);
    return () => {
      cancel = true;
      window.clearTimeout(timer);
    };
  }, [open, draft, draftKey, appliedKey]);

  const previewFromPage = draftKey === appliedKey;
  if (open && previewFromPage && (previewTotal !== total || previewFacets !== facets)) {
    setPreviewTotal(total);
    setPreviewFacets(facets);
  }
  const shownTotal = previewFromPage ? total : previewTotal;
  const shownFacets = previewFromPage ? facets : previewFacets;
  const chains = orderedChains(shownFacets.chains);
  const chipChains = orderedChains(facets.chains);
  const needle = brandQuery.trim().toLowerCase();
  const visibleVendors = shownFacets.vendors.filter((vendor) =>
    `${vendor.label ?? ""} ${vendor.value}`.toLowerCase().includes(needle),
  );
  const band = activeBand(draft.minShekels, draft.maxShekels);
  const relativeBands = shownFacets.priceBands ?? [];

  function openSheet() {
    setDraft(filters);
    setPreviewTotal(total);
    setPreviewFacets(facets);
    setBrandQuery("");
    setOpen(true);
  }

  function closeSheet() {
    setOpen(false);
    filterButtonRef.current?.focus();
  }

  function toggleDraftChain(slug: string) {
    setDraft((current) => {
      if (current.chains.includes(slug)) {
        return { ...current, chains: current.chains.filter((one) => one !== slug) };
      }
      if (current.chains.length >= MAX_CHAINS) return current;
      return { ...current, chains: [...current.chains, slug] };
    });
  }

  function toggleDraftVendor(value: string) {
    setDraft((current) => {
      const key = value.trim().toLowerCase();
      if (current.vendors.some((one) => one.trim().toLowerCase() === key)) {
        return {
          ...current,
          vendors: current.vendors.filter((one) => one.trim().toLowerCase() !== key),
        };
      }
      if (current.vendors.length >= MAX_VENDORS) return current;
      return { ...current, vendors: [...current.vendors, value] };
    });
  }

  function pickBand(id: (typeof PRICE_BANDS)[number]["id"]) {
    const next = PRICE_BANDS.find((one) => one.id === id);
    if (!next) return;
    setDraft((current) => {
      if (activeBand(current.minShekels, current.maxShekels) === id) {
        return { ...current, minShekels: null, maxShekels: null };
      }
      return { ...current, minShekels: next.min, maxShekels: next.max, band: null };
    });
  }

  function pickRelativeBand(value: CatalogBand) {
    setDraft((current) => ({
      ...current,
      band: current.band === value ? null : value,
      minShekels: null,
      maxShekels: null,
    }));
  }

  function clearDraft() {
    setDraft((current) => ({
      ...current,
      category: null,
      chains: [],
      vendors: [],
      minShekels: null,
      maxShekels: null,
      band: null,
      sale: false,
      sort: "relevance",
    }));
  }

  return (
    <>
      <div className="mt-4 flex items-center gap-2">
        <button
          ref={filterButtonRef}
          type="button"
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={openSheet}
          className="press focus-ring flex h-11 shrink-0 items-center gap-1.5 rounded-pill border border-hairline-strong bg-paper px-4 text-fine font-medium text-charcoal hover:bg-snow motion-safe:transition-colors"
        >
          {copy.editor.add.filters}
          {count > 0 ? (
            <span className="ltr-token inline-flex h-5 min-w-5 items-center justify-center rounded-pill bg-charcoal px-1 text-badge text-paper">
              {count.toLocaleString("en-US")}
            </span>
          ) : null}
        </button>
        <div className="no-scrollbar -me-4 flex min-w-0 flex-1 gap-2 overflow-x-auto pe-4 lg:me-0 lg:flex-wrap lg:overflow-visible lg:pe-0">
          <button
            type="button"
            aria-pressed={count === 0 && !narrowed}
            onClick={() => {
              if (count > 0 || narrowed) onClear();
            }}
            className={chipClass}
          >
            {copy.editor.add.all}
          </button>
          {needs.map((one) => {
            const on = filters.subcategory === one.value;
            return (
              <button
                key={one.value}
                type="button"
                data-testid="catalog-need-chip"
                data-need={one.value}
                aria-pressed={on}
                onClick={() => onToggleNeed(one.value)}
                className={`group gap-2 ${chipClass}`}
              >
                <span className="max-w-[9rem] truncate">{needLabel(one.value)}</span>
                <span className="ltr-token font-normal tabular-nums text-slate group-aria-pressed:text-paper/70">
                  {one.count.toLocaleString("en-US")}
                </span>
              </button>
            );
          })}
          {chipChains.map((chain) => {
            const on = filters.chains.includes(chain.slug);
            return (
              <button
                key={chain.slug}
                type="button"
                aria-pressed={on}
                onClick={() => onToggleChain(chain.slug)}
                className={`group gap-2 ${chipClass}`}
              >
                <span>{chain.nameHe}</span>
                <span className="ltr-token font-normal tabular-nums text-slate group-aria-pressed:text-paper/70">
                  {chain.count.toLocaleString("en-US")}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {open ? (
        <Sheet
          onClose={closeSheet}
          labelledBy={titleId}
          trapFocus
          cta={
            <div className="flex items-center gap-3 border-t border-hairline px-5 py-4">
              <button
                type="button"
                onClick={clearDraft}
                className="press focus-ring flex h-12 shrink-0 items-center rounded-pill px-3 text-copy font-medium text-brand-link"
              >
                {copy.editor.add.clearAll}
              </button>
              <div className="min-w-0 flex-1">
                <Button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    filterButtonRef.current?.focus();
                    onApply(draftRef.current);
                  }}
                >
                  {copy.editor.add.showResultsLead}{" "}
                  <span className="ltr-token">{shownTotal.toLocaleString("en-US")}</span>{" "}
                  {copy.editor.add.results}
                </Button>
              </div>
            </div>
          }
        >
          <div className="px-5 pb-6 pt-5">
            <span
              aria-hidden="true"
              className="mx-auto mb-4 block h-1.5 w-10 rounded-full bg-hairline-strong lg:hidden"
            />
            <h2 id={titleId} className="pe-12 text-title font-medium text-graphite">
              {copy.editor.add.filters}
            </h2>

            <section role="region" aria-labelledby={storesId} className="mt-6">
              <h3 id={storesId} className="text-fine font-medium text-slate">
                {copy.editor.add.stores}
              </h3>
              <div className="mt-2">
                {chains.map((chain) => (
                  <FacetCheck
                    key={chain.slug}
                    label={chain.nameHe}
                    count={chain.count}
                    checked={draft.chains.includes(chain.slug)}
                    disabled={
                      !draft.chains.includes(chain.slug) &&
                      draft.chains.length >= MAX_CHAINS
                    }
                    onChange={() => toggleDraftChain(chain.slug)}
                  />
                ))}
              </div>
            </section>

            <section role="region" aria-labelledby={brandId} className="mt-6">
              <h3 id={brandId} className="text-fine font-medium text-slate">
                {copy.editor.add.brand}
              </h3>
              <label htmlFor={brandSearchId} className="sr-only">
                {copy.editor.add.brandSearch}
              </label>
              <input
                id={brandSearchId}
                value={brandQuery}
                onChange={(event) => setBrandQuery(event.target.value)}
                placeholder={copy.editor.add.brandSearch}
                className="focus-ring mt-2 h-12 w-full rounded-tile bg-cloud px-4 text-copy text-graphite outline-none placeholder:text-placeholder focus:bg-paper"
              />
              <div className="mt-2">
                {visibleVendors.length === 0 ? (
                  <p className="py-2 text-fine text-slate">
                    {copy.editor.add.brandEmpty}
                  </p>
                ) : (
                  visibleVendors.map((vendor) => {
                    const checked = vendorSelected(draft.vendors, vendor.value);
                    return (
                      <FacetCheck
                        key={vendor.value}
                        label={vendor.label ?? vendor.value}
                        count={vendor.count}
                        checked={checked}
                        disabled={!checked && draft.vendors.length >= MAX_VENDORS}
                        onChange={() => toggleDraftVendor(vendor.value)}
                      />
                    );
                  })
                )}
              </div>
            </section>

            <section aria-labelledby={priceId} className="mt-6">
              <h3 id={priceId} className="text-fine font-medium text-slate">
                {copy.editor.add.price}
              </h3>
              <div
                role="group"
                aria-labelledby={priceId}
                className="mt-2 flex flex-wrap gap-2"
              >
                {relativeBands.length > 0
                  ? relativeBands.map((one) => (
                      <button
                        key={one.value}
                        type="button"
                        aria-pressed={draft.band === one.value}
                        onClick={() => pickRelativeBand(one.value)}
                        className={`group gap-2 ${chipClass}`}
                      >
                        <RelativeBandLabel band={one} />
                      </button>
                    ))
                  : PRICE_BANDS.map((one) => (
                      <button
                        key={one.id}
                        type="button"
                        aria-pressed={band === one.id}
                        onClick={() => pickBand(one.id)}
                        className={chipClass}
                      >
                        <PriceBandLabel id={one.id} />
                      </button>
                    ))}
              </div>
            </section>

            <div className="mt-6">
              <Switch
                label={copy.editor.add.saleOnly}
                checked={draft.sale}
                onChange={(sale) => setDraft((current) => ({ ...current, sale }))}
              />
            </div>

            <fieldset className="mt-6">
              <legend className="text-fine font-medium text-slate">
                {copy.editor.add.sort}
              </legend>
              <div className="mt-2 grid gap-1">
                {SORTS.map((option) => (
                  <label
                    key={option.id}
                    className="flex min-h-11 cursor-pointer items-center gap-3"
                  >
                    <input
                      type="radio"
                      name={sortName}
                      className="size-5 accent-brand-deep"
                      checked={draft.sort === option.id}
                      onChange={() =>
                        setDraft((current) => ({ ...current, sort: option.id }))
                      }
                    />
                    <span className="text-copy text-graphite">{option.label}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
        </Sheet>
      ) : null}
    </>
  );
}

function PriceBandLabel({ id }: { id: (typeof PRICE_BANDS)[number]["id"] }) {
  if (id === "to-100") {
    return (
      <>
        {copy.editor.add.priceUpTo} <span className="ltr-token">₪100</span>
      </>
    );
  }
  if (id === "over-1000") {
    return (
      <>
        {copy.editor.add.priceOver} <span className="ltr-token">₪1,000</span>
      </>
    );
  }
  if (id === "100-300") return <span className="ltr-token">₪100–300</span>;
  return <span className="ltr-token">₪300–1,000</span>;
}

function shekels(agorot: number): string {
  return `₪${Math.round(agorot / 100).toLocaleString("en-US")}`;
}

function RelativeBandLabel({ band }: { band: CatalogPriceBand }) {
  const range =
    band.minAgorot === null && band.maxAgorot !== null
      ? `${copy.editor.add.priceUpTo} `
      : band.maxAgorot === null && band.minAgorot !== null
        ? `${copy.editor.add.priceOver} `
        : "";
  const numbers =
    band.minAgorot !== null && band.maxAgorot !== null
      ? `${shekels(band.minAgorot)}–${shekels(band.maxAgorot).slice(1)}`
      : shekels((band.maxAgorot ?? band.minAgorot) as number);
  return (
    <>
      <span>{RELATIVE_BANDS[band.value]}</span>
      <span className="font-normal text-slate group-aria-pressed:text-paper/70">
        {range}
        <span className="ltr-token">{numbers}</span>
      </span>
    </>
  );
}

function FacetCheck({
  label,
  count,
  checked,
  disabled = false,
  onChange,
}: {
  label: string;
  count: number;
  checked: boolean;
  disabled?: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label
      className={`flex min-h-11 items-center gap-3 py-1 ${
        disabled ? "cursor-not-allowed opacity-40" : "cursor-pointer"
      }`}
    >
      <input
        type="checkbox"
        className="peer sr-only"
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span
        aria-hidden="true"
        className="grid size-6 shrink-0 place-items-center rounded-[6px] border-2 border-hairline-strong bg-paper text-transparent peer-checked:border-brand-deep peer-checked:bg-brand-deep peer-checked:text-paper peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-brand-deep"
      >
        <svg
          className="size-3.5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M5 12.5l4.2 4.2L19 7" />
        </svg>
      </span>
      <span dir="auto" className="min-w-0 flex-1 truncate text-copy text-graphite">
        {label}
      </span>
      <span className="ltr-token text-fine text-slate">
        {count.toLocaleString("en-US")}
      </span>
    </label>
  );
}
