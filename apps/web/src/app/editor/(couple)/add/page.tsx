import { redirect } from "next/navigation";
import { AddItem } from "@/components/editor/AddItem";
import { EditorFrame } from "@/components/editor/EditorFrame";
import {
  activeFilterCount,
  catalogApiQuery,
  parseCatalogFilters,
  parseShown,
} from "@/lib/catalog-query";
import { copy } from "@/lib/copy";
import { onListKeys } from "@/lib/on-list";
import { getOwnerRegistry, ownerFetch } from "@/lib/owner";
import type { CatalogFacets, CatalogPage, NeedsPage } from "@/lib/types";

type Props = {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export const metadata = {
  title: copy.editor.add.title,
  robots: { index: false, follow: false },
};

const EMPTY_FACETS: CatalogFacets = { chains: [], categories: [], vendors: [] };
const EMPTY: CatalogPage = { results: [], total: 0, facets: EMPTY_FACETS };

export default async function AddItemPage({ searchParams }: Props) {
  const state = await getOwnerRegistry();
  if (!state.signedIn) redirect("/editor/enter");
  if (!state.registry) redirect("/editor/new");

  const raw = await searchParams;
  const filters = parseCatalogFilters(raw);
  const shown = parseShown(raw);
  const tabValue = Array.isArray(raw.tab) ? raw.tab[0] : raw.tab;
  const tab = tabValue === "manual" ? "manual" : "search";
  const idle =
    tab === "search" &&
    !filters.q &&
    !filters.subcategory &&
    activeFilterCount(filters) === filters.chains.length;
  const stores = new URLSearchParams(filters.chains.map((slug) => ["chain", slug]));

  // Server HTML so a reload keeps the search, or the needs home when there is none.
  const [result, needs] = await Promise.all([
    tab === "manual" || idle
      ? { ok: true as const, data: EMPTY }
      : ownerFetch<CatalogPage>(
          `/catalog/search?${catalogApiQuery(filters, { limit: shown, offset: 0 })}`,
        ),
    tab === "search" ? ownerFetch<NeedsPage>(`/me/registry/needs?${stores}`) : null,
  ]);

  return (
    <EditorFrame
      title={copy.editor.add.title}
      lead={state.registry.coupleNames}
      back="/editor"
      wide
    >
      <AddItem
        page={result.ok ? result.data : EMPTY}
        filters={filters}
        shown={shown}
        tab={tab}
        needs={needs?.ok ? needs.data : null}
        home={idle}
        onList={onListKeys(state.registry.items)}
      />
    </EditorFrame>
  );
}
