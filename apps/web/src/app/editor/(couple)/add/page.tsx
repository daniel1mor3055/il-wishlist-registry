import { redirect } from "next/navigation";
import { AddItem } from "@/components/editor/AddItem";
import { EditorFrame } from "@/components/editor/EditorFrame";
import { CATALOG_PAGE_SIZE, catalogApiQuery, parseCatalogFilters } from "@/lib/catalog-query";
import { copy } from "@/lib/copy";
import { getOwnerRegistry, ownerFetch } from "@/lib/owner";
import type { CatalogFacets, CatalogPage } from "@/lib/types";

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
  const tabValue = Array.isArray(raw.tab) ? raw.tab[0] : raw.tab;
  const tab = tabValue === "manual" ? "manual" : "search";

  // Server HTML so a reload keeps the search. The manual tab does not need it.
  const result =
    tab === "manual"
      ? { ok: true as const, data: EMPTY }
      : await ownerFetch<CatalogPage>(
          `/catalog/search?${catalogApiQuery(filters, { limit: CATALOG_PAGE_SIZE, offset: 0 })}`,
        );

  return (
    <EditorFrame
      title={copy.editor.add.title}
      lead={state.registry.coupleNames}
      back="/editor"
      wide
    >
      <AddItem page={result.ok ? result.data : EMPTY} filters={filters} tab={tab} />
    </EditorFrame>
  );
}
