export type CatalogSort = "relevance" | "price_asc" | "price_desc";
export type CatalogBand = "low" | "mid" | "high";

/** Filters the add-item URL is the source of truth for. Prices are whole shekels. */
export type CatalogFilters = {
  q: string;
  /** A need (D66); its price thirds replace the fixed price bands. */
  subcategory: string | null;
  facet: string | null;
  band: CatalogBand | null;
  category: string | null;
  chains: string[];
  vendors: string[];
  minShekels: number | null;
  maxShekels: number | null;
  sale: boolean;
  sort: CatalogSort;
};

export const CATALOG_PAGE_SIZE = 24;
/** Cards before an explicit "לכל N" (plan principle 2). */
export const CATALOG_FIRST_SCREEN = 12;
const MAX_SHOWN = 48;

const SORTS = new Set<CatalogSort>(["relevance", "price_asc", "price_desc"]);
const BANDS = new Set<CatalogBand>(["low", "mid", "high"]);

type RawParams = {
  [key: string]: string | string[] | undefined;
};

function isSearchParams(source: URLSearchParams | RawParams): source is URLSearchParams {
  return typeof (source as URLSearchParams).getAll === "function";
}

function many(source: URLSearchParams | RawParams, key: string): string[] {
  if (isSearchParams(source)) return source.getAll(key);
  const value = source[key];
  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

function first(source: URLSearchParams | RawParams, key: string): string | undefined {
  if (isSearchParams(source)) return source.get(key) ?? undefined;
  const value = source[key];
  if (Array.isArray(value)) return value[0];
  return value;
}

function unique(values: string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const value of values) {
    const text = value.trim();
    if (!text || seen.has(text)) continue;
    seen.add(text);
    out.push(text);
  }
  return out;
}

function uniqueVendors(values: string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const value of values) {
    const text = value.trim();
    const key = text.toLowerCase();
    if (!text || seen.has(key)) continue;
    seen.add(key);
    out.push(text);
  }
  return out;
}

function wholeShekels(raw: string | undefined): number | null {
  if (!raw || !/^\d{1,7}$/.test(raw)) return null;
  const value = Number(raw);
  return Number.isSafeInteger(value) ? value : null;
}

function parseSort(raw: string | undefined): CatalogSort {
  if (raw && SORTS.has(raw as CatalogSort)) return raw as CatalogSort;
  return "relevance";
}

function shortText(raw: string | undefined, max: number): string | null {
  const text = (raw ?? "").trim();
  return text.length > 0 && text.length <= max ? text : null;
}

export function parseCatalogFilters(source: URLSearchParams | RawParams): CatalogFilters {
  const category = (first(source, "category") ?? "").trim();
  const subcategory = shortText(first(source, "subcategory"), 40);
  const band = first(source, "band");
  return {
    q: (first(source, "q") ?? "").trim(),
    subcategory,
    facet: subcategory ? shortText(first(source, "facet"), 40) : null,
    band:
      subcategory && band && BANDS.has(band as CatalogBand)
        ? (band as CatalogBand)
        : null,
    category: category.length > 0 && category.length <= 20 ? category : null,
    chains: unique(many(source, "chain")).slice(0, 10),
    vendors: uniqueVendors(many(source, "vendor")).slice(0, 20),
    minShekels: wholeShekels(first(source, "min")),
    maxShekels: wholeShekels(first(source, "max")),
    sale: first(source, "sale") === "1",
    sort: parseSort(first(source, "sort")),
  };
}

/** Shekels in the URL become agorot on the wire. */
export function catalogApiQuery(
  filters: CatalogFilters,
  page: { limit: number; offset: number },
): string {
  const search = new URLSearchParams();
  search.set("limit", String(page.limit));
  if (page.offset > 0) search.set("offset", String(page.offset));
  if (filters.q) search.set("q", filters.q);
  if (filters.subcategory) search.set("subcategory", filters.subcategory);
  if (filters.facet) search.set("facet", filters.facet);
  if (filters.band) search.set("band", filters.band);
  if (filters.category) search.set("category", filters.category);
  for (const chain of filters.chains) search.append("chain", chain);
  for (const vendor of filters.vendors) search.append("vendor", vendor);
  if (filters.minShekels !== null)
    search.set("price_min", String(filters.minShekels * 100));
  if (filters.maxShekels !== null)
    search.set("price_max", String(filters.maxShekels * 100));
  if (filters.sale) search.set("on_sale", "true");
  if (filters.sort !== "relevance") search.set("sort", filters.sort);
  return search.toString();
}

export function filterKey(filters: CatalogFilters): string {
  return JSON.stringify({
    q: filters.q,
    subcategory: filters.subcategory,
    facet: filters.facet,
    band: filters.band,
    category: filters.category,
    chains: [...filters.chains].sort(),
    vendors: filters.vendors.map((vendor) => vendor.toLowerCase()).sort(),
    minShekels: filters.minShekels,
    maxShekels: filters.maxShekels,
    sale: filters.sale,
    sort: filters.sort,
  });
}

export function activeFilterCount(filters: CatalogFilters): number {
  return (
    filters.chains.length +
    filters.vendors.length +
    (filters.category ? 1 : 0) +
    (filters.minShekels !== null || filters.maxShekels !== null || filters.band ? 1 : 0) +
    (filters.sale ? 1 : 0) +
    (filters.sort !== "relevance" ? 1 : 0)
  );
}

/** Cards the URL says were showing, so coming back from a store tab restores the place. */
export function parseShown(source: URLSearchParams | RawParams): number {
  const raw = first(source, "n");
  const value = raw && /^\d{1,3}$/.test(raw) ? Number(raw) : 0;
  return Math.min(Math.max(value, CATALOG_FIRST_SCREEN), MAX_SHOWN);
}
