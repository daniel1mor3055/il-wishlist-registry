export type CatalogSort = "relevance" | "price_asc" | "price_desc";

/** Filters the add-item URL is the source of truth for. Prices are whole shekels. */
export type CatalogFilters = {
  q: string;
  category: string | null;
  chains: string[];
  vendors: string[];
  minShekels: number | null;
  maxShekels: number | null;
  sale: boolean;
  sort: CatalogSort;
};

export const CATALOG_PAGE_SIZE = 24;

const SORTS = new Set<CatalogSort>(["relevance", "price_asc", "price_desc"]);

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

export function parseCatalogFilters(source: URLSearchParams | RawParams): CatalogFilters {
  const category = (first(source, "category") ?? "").trim();
  return {
    q: (first(source, "q") ?? "").trim(),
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
  if (filters.category) search.set("category", filters.category);
  for (const chain of filters.chains) search.append("chain", chain);
  for (const vendor of filters.vendors) search.append("vendor", vendor);
  if (filters.minShekels !== null) search.set("price_min", String(filters.minShekels * 100));
  if (filters.maxShekels !== null) search.set("price_max", String(filters.maxShekels * 100));
  if (filters.sale) search.set("on_sale", "true");
  if (filters.sort !== "relevance") search.set("sort", filters.sort);
  return search.toString();
}

export function filterKey(filters: CatalogFilters): string {
  return JSON.stringify({
    q: filters.q,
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
    (filters.minShekels !== null || filters.maxShekels !== null ? 1 : 0) +
    (filters.sale ? 1 : 0) +
    (filters.sort !== "relevance" ? 1 : 0)
  );
}
