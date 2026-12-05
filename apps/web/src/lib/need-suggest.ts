import { needLabel } from "@/lib/copy";
import type { Need, NeedsPage } from "@/lib/types";

export type NeedSuggestion = { need: Need; department: string };

const MIN_LETTERS = 2;
const MAX_SUGGESTIONS = 4;
const FINALS: Record<string, string> = { ך: "כ", ם: "מ", ן: "נ", ף: "פ", ץ: "צ" };
const PREFIXES = "הלבוש";

function fold(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .replace(/[״׳"'`]/g, "")
    .replace(/[ךםןףץ]/g, (letter) => FINALS[letter]);
}

function words(text: string): string[] {
  return fold(text)
    .split(/[\s,־-]+/)
    .filter(Boolean);
}

/** 0 for an exact word, 1 for a label word prefix, 2 for a search-term prefix. */
function score(need: Need, query: string): number | null {
  const name = fold(needLabel(need.key));
  const phrases = need.terms.map(fold);
  const label = [name, ...words(name)];
  const terms = [...phrases, ...phrases.flatMap(words)];
  if ([...label, ...terms].includes(query)) return 0;
  if (label.some((word) => word.startsWith(query))) return 1;
  if (terms.some((word) => word.startsWith(query))) return 2;
  return null;
}

function ranked(needs: NeedSuggestion[], query: string): NeedSuggestion[] {
  return needs
    .map((one) => ({ one, rank: score(one.need, query) }))
    .filter((hit): hit is { one: NeedSuggestion; rank: number } => hit.rank !== null)
    .sort((a, b) => a.rank - b.rank || b.one.need.total - a.one.need.total)
    .map((hit) => hit.one);
}

/** Needs whose name or search terms start like the query, for the search box (D66). */
export function suggestNeeds(page: NeedsPage | null, raw: string): NeedSuggestion[] {
  const query = fold(raw).replace(/\s+/g, " ");
  if (!page || query.length < MIN_LETTERS) return [];
  const all = page.departments.flatMap((dept) =>
    dept.needs
      .filter((need) => need.total > 0)
      .map((need) => ({ need, department: dept.key })),
  );
  let hits = ranked(all, query);
  if (hits.length === 0 && query.length > MIN_LETTERS && PREFIXES.includes(query[0])) {
    hits = ranked(all, query.slice(1));
  }
  return hits.slice(0, MAX_SUGGESTIONS);
}
