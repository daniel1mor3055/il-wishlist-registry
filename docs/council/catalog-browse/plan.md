# Catalog browse and find — plan

Status: slices 1–5 shipped 2026-12-05 (D66, D61 amended); slice 6 waits for evidence. Produced by a three-round propose/critique loop (planner + adversarial critic, both checked against the live database); the critic's final verdict was approve-with-fixes, and those fixes are applied. Store collection crawling and SKU matching were proposed and rejected on evidence; see "Rejected" at the end.

## Problem, measured on the live catalog (16,856 products, 4 chains)

| # | Problem | Evidence |
|---|---|---|
| 1 | No-query order is cheapest first | `service._order` falls back to `price_asc` when there is no term |
| 2 | Seven categories of ~2,400 each, no second level | stores navigate ~10 departments × 5–15 needs |
| 3 | Substring classifier mislabels | מוצץ/נשכן → feeding, שידת החתלה → bath, סדין לעגלה → mobility, מוניטור → linens; 1,330 in `other` |
| 4 | Brand facet per raw vendor string | 465 strings; `מיננה - minene`, `מיננה \| minene`, `minene` are three brands |
| 5 | Colourways are separate cards | 1,110 families hide 2,333 cards under a conservative rule (~14%) |
| 6 | Search is one `ILIKE '%phrase%'` | `עגלה לתינוק` misses `עגלת תינוק`; `q=סלקל` ranks "סלקל לבובה" and "מתאם סלקל" near the top |
| 7 | No list awareness | "added" is local state; catalog add accepts the same product twice |
| 8 | Fixed price bands | ₪100/300/1,000 are meaningless within strollers or within pacifiers |
| 9 | Subcategories alone do not end paging | blankets ~700, bodysuits ~670, pacifiers ~500, bottles ~450 |

## Principles

1. **Start from needs, not inventory.** A couple who does not know what they need sees the need, why it matters, and good picks on one surface.
2. **Every scrolled list is short and ranked.** No surface shows more than 12 products before an explicit "לכל N".
3. **Only signals we have.** Stored fields only. No fake popularity, no stock (D26), no boost that favours one chain's data habits.
4. **Classification is a pure function of stored fields**, so the 180-item seed in tests and the 17k sync in production classify the same way.

## The experience

### Add screen, no query: "מה צריך"

- Header: due-date line when `registries.due_date` is set, and essentials progress ("8 מתוך 24 בסיסיים").
- **Sections are departments**; a "when needed" grouping would put most essentials in one section. Each need row is collapsed: label, one-line why, a small "when" badge (מהיום הראשון / בחודשים הראשונים / בהמשך) that also orders needs inside the section, ✓ when the list already holds an active item of that subcategory, and 3 thumbnails of its top picks.
- Tapping a row opens the subcategory view. The first section is server-rendered; the rest lazy-load on scroll with lazy images.
- Below the essentials: **"עוד דברים שאפשר לבקש"**, the non-essential subcategories as a compact list per department. Subcategories flagged `older` (bikes, scooters, kids' beds, 2Y+ clothing, costumes; ~5%) are not on this page and stay reachable by search.

### Subcategory view

- Optional third-level chips where natural, declared in the taxonomy as title facets: strollers (משולבת / טיולון / תאומים), car seats (סלקל / מסתובב / בוסטר), blankets (קיץ / חורף).
- Filters scoped to the subcategory: stores, canonical brands (searchable, uncapped), price as three relative bands (חסכוני / בינוני / פרימיום from that subcategory's tertiles), sale only. Sort: מומלץ (default), price up, price down.
- Ranked top 12, then "לכל 156" with auto-load and a sticky "מוצגים 48 מתוך 156". Subcategory, filters and scroll anchor live in the URL so coming back from a store tab restores the place.

### Search

- Token-AND over display title, source title, brand label, and subcategory label.
- Per-token Hebrew normalization: strip one leading ו/ה/ב/ל/מ/ש/כ when ≥3 letters remain; construct ־ת → ־ה; light plural ות/ים.
- Transliteration table for ~25 gear brands (cybex↔סייבקס, bugaboo↔בוגבו, doona↔דונה, …).
- When the query names a subcategory, a "לעגלות תינוק (156)" chip sits above the results.
- Order: head-noun match first, accessories last, then the ranking below.

### Cards

- A family card shows "5 צבעים" and forces the colour pick before add (D60 spirit; the representative row is never used silently).
- "כבר ברשימה" on any product whose (`chain_slug`, `external_id`) matches an **active** registry item. Catalog add rejects a duplicate with `already_on_list`, like paste, and ignores deactivated items (D45).

## Taxonomy (`services/api/app/catalog/taxonomy.py`, code-owned)

Each subcategory: `key`, `department`, `essential`, `when` (`day_one | early | later`), `older`, legacy `category` (one of the existing 7, so the CHECK constraint, `EditorHome` chips, image fallback and demo data stay valid), optional title facets. Hebrew labels and the one-line "why" live in `copy.ts`.

Draft tree (★ = essential), to be finalised in slice 2:

| Department | Subcategories |
|---|---|
| בדרכים | ★עגלות תינוק · ★טיולונים · עגלות תאומים · ★סלקלים · ★כיסאות בטיחות · בוסטרים לרכב · ★מנשאים · ★תיקי החתלה · אביזרים לעגלה · אביזרים לרכב |
| שינה וחדר התינוק | ★עריסות ולולים · ★מיטות תינוק · ★מזרנים · ★שידות החתלה · ארונות · כורסאות הנקה · ★מוניטורים · מנורות לילה · מובייל · חבילות לידה · מיטות מעבר (older) |
| מצעים וטקסטיל | ★סדינים · סטים למיטה ולעריסה · ★שמיכות · ★עטיפה ושקי שינה · ★חיתולי טטרה ובד · מגני ראש ונחשושים · כריות · בייבי נסט |
| האכלה והנקה | ★בקבוקים ופטמות · ★סטריליזטורים ומחממים · כיסאות אוכל ומושבי הגבהה · כלי אוכל · סינרים · כוסות אימון · הכנת מזון · תרמוסים ואחסון · ★משאבות הנקה · ★כריות הנקה · חזיות ורפידות · טיפוח לאמא |
| מוצצים ונשכנים | ★מוצצים · מחזיקים וקופסאות מוצץ · נשכנים |
| רחצה, החתלה וטיפוח | ★אמבטיות ומעמדים · מושבי אמבטיה · ★מגבות · ★משטחי החתלה · תמרוקים · ★מדחום ובריאות · ציפורניים ושיער · פחי טיטולים · גמילה |
| משחק והתפתחות | ★משטחי פעילות · נדנדות וטרמפולינות · רעשנים · צעצועי התפתחות · צעצועי עץ · ספרים · צעצועי אמבטיה · צעצועים לעגלה ולרכב · הליכונים · בובות · רכיבה (older) · משחקי דמיון ושולחן (older) |
| ביגוד | ★בגדי גוף · מארזי לידה · אוברולים ורגליות · פיג'מות · כובעים, גרביים וכפפות · נעליים · ביגוד 2+ (older) |
| בטיחות בבית | שערים · אביזרי בטיחות |

## Classification (pure function of stored fields)

1. `(chain, product_type)` → subcategory where the type is specific. 483 keys outside Shilav; 169 cover 80% of those products.
2. Title head noun: first title word after count words (זוג, מארז, סט, שלישיית, ערכת), constrained to the department its `product_type` implies. Shilav has 678 head words; 154 cover 80%.
3. Word-boundary title rules.
4. `other` (D62).

New `catalog_items` columns: `subcategory`, `brand_key`, `family_key`, `model_key`, `rank_score`. `category` is derived from subcategory. `npm run catalog:reclassify` re-derives all of them from stored fields with no network; the sync upsert calls the same function and recomputes ranks each run (ranking is relative to a subcategory's prices, which move weekly under D62).

## Ranking ("מומלץ")

Inside a subcategory, highest first:

1. **Accessory demotion**: price under 0.25 × subcategory median, or an accessory marker in the title (`ל<head noun>` as in "כיסוי לעגלה"; מתאם, בסיס, כיסוי, קשת, תיק, ידית, גלגל, כילה, לבובה).
2. **Model line carried by 2+ chains** (`model_key` from Latin model tokens, e.g. `mios 4` at 3 chains, `fox` at 2). A real stocking-breadth signal.
3. **Middle-out price**: closest to the subcategory median first.

Every row of picks (3 thumbnails, top 12) applies **diversity caps**: at most 2 per brand, 1 per model line, 3 per chain. Price sorts stay explicit options.

Excluded on evidence: `source_updated_at` (sitemap timestamp, 4–7 distinct values per chain), compare-at sale boost (Shilav has 0% compare-at prices), stock-like tags such as `low-stock-flagged` (D26), family breadth (rewarded decorated thermoses over feeding bottles).

## Families

Same chain + same `brand_key` + same price + titles that differ only after a colour-slot word (שלדה, שלד, ידית, צבע, בצבע, גוון, בגוון) or only in trailing words from a Hebrew/English colour lexicon (incl. כרום, רוז גולד). Measured: 1,110 families hiding 2,333 cards. Dropping the last word is rejected (merges Boss/Pro models).

## Brands

Deterministic pass first: split on ` - ` / ` | `, Latin half lowercased is the key, Hebrew half is the label. Leftovers go to the delegated model. Real ambiguities (`laura` vs `laura swisra`, `שילב` vs `שילב דיסני`) stay separate until a human decides.

## Module boundaries and decisions

- **Import contract "Catalog imports nothing internal" stays.** Catalog search remains registry-agnostic. The needs home, ✓, and "כבר ברשימה" are served by a registry owner route (`GET /me/registry/needs`), since registry may import catalog; search results get "כבר ברשימה" from the web page merging `/me/registry` by `chain_slug` + `external_id`.
- **D61 amendment**: a resolved paste takes category and subcategory from the catalog row matched by (`chain_slug`, `external_id`); the keyword classifier only when no row exists. Test names D61.
- **New decision D66, catalog taxonomy and ranking**: two-level code-owned taxonomy; classification is a pure function of stored fields; ranking uses no stock tags, no compare-at boost, no sync timestamps; diversity caps on every row; stock phrases ("זמין במלאי מ…", 24 titles) stripped by the title shortener (D26).
- `docs/testing.md`: reword "no Hebrew in API tests" to "no Hebrew copy assertions; Hebrew catalog titles as inputs are fine", matching `test_catalog_search.py` and `test_paste_link.py`.
- Unchanged: D26, D45, D57 seed ledger, D62 `other`, the 7-value `category`.

## Delivery slices

Each slice ships with its tests and is approved before the next (checkpoint rule).

1. **Stop the bleeding (current columns only)** — shipped 2026-12-05. Also fixed: catalog adds now copy `chain_slug` (it was `None`, so D62 price-following never reached them); a migration backfills existing items.
   - No-query, no-filter: ~13 need chips (copy-owned queries: עגלה, סלקל, מיטת תינוק, עריסה, שידת החתלה, אמבטיה, מוניטור, מנשא, משאבת הנקה, בקבוק, מוצץ, שמיכה, כיסא אוכל) instead of a cheapest-first grid. Chips with 0 results are hidden (13 cheap counts), because the 180-item seed covers only some of them.
   - Search order: head-noun match, accessories last, chain round-robin, middle-out price.
   - Deterministic brand normalization for the facet.
   - "כבר ברשימה" and the duplicate guard on catalog add.
   - Stock phrases stripped from titles, plus a one-off backfill re-deriving `title` from `coalesce(source_title, title)` (the sync only refetches products whose sitemap date moved).
   - `e2e/r3-catalog-filters.spec.mjs` expects a no-query grid; it moves to tapping a chip the seed covers (מיטת תינוק, כיסא אוכל).
2. **Taxonomy and classification** — shipped 2026-12-05: taxonomy module, mapping CSVs (delegated, gated below), migration, reclassify command, D61 amendment, D66, coverage gates, known-trap test.
3. **Ranking and families** — shipped 2026-12-05: `rank_score`, `model_key`, `family_key`, diversity caps, forced colour pick on family cards.
4. **Needs home and subcategory view** — shipped 2026-12-05: `GET /me/registry/needs`, subcategory endpoint params, web screens, URL state, e2e spec. Most needs are empty on the 180-item seed, so an empty need row has a defined state (label and why, no thumbnails, still opens search for its label) and the spec asserts only needs the seed covers.
5. **Search upgrade** — shipped 2026-12-05: token normalization, transliteration, jump-to-subcategory chip.
6. **Later, only with evidence**: collection crawl in its own slow job, typeahead, comparison view.

## Delegation

The planner (Opus 5.5) owns the taxonomy, essentials, ranking, API and UX design, reviews, and all code that encodes judgement. Per-item work goes to a cheaper model with a fixed prompt, a closed key list, and an output schema:

| Task | Rows | Model |
|---|---|---|
| `(chain, product_type)` → subcategory or `ambiguous` | 483 + Shilav's 14 | Grok 4.7 xhigh (Hebrew judgement per row) |
| `(department or Shilav product_type, head word)` → subcategory or `ambiguous` | ~680 for Shilav, more if other chains' non-specific types use it | Grok 4.7 xhigh |
| Brand leftovers after the deterministic pass | <150 | Composer 2.5 |
| Colour lexicon expansion from title tails | ~200 words | Composer 2.5 |
| Brand transliteration pairs | ~25 | Composer 2.5 |

Each delegated row carries product count and 3 sample titles so the review is fast. Head words are keyed with their department because the same word means different things (בוסטר: car or feeding; כרית: pillow, nursing, or pregnancy; גרב למוניטור is not clothing). `ambiguous` is a valid answer, and the right one for non-specific types such as Shilav's `הנקה והאכלה` or Agalis' `אביזרים לאם`; those rows fall through to title rules instead of a forced guess. The known traps are in the prompt.

**Gates, so delegated work is never redone:**
1. Validator: every input key mapped, every output in the taxonomy or `ambiguous`.
2. Planner reviews the keys covering 80% of products (~325 lines: key, count, 3 titles, proposed subcategory).
3. Disagreement report for the tail (product_type map vs head-noun map vs old category); only conflicts are reviewed.
4. Known-trap test (expected values are subcategory keys).
5. Random 100-product audit: pass at ≤5 errors. An error in a reviewed key goes back to the model with the correction.
6. Coverage: `other` < 6%; no subcategory under 5 or over 800 products without a stated reason.

## Rejected, with evidence

- **Collection crawl for membership and order**: all four stores returned 429 (`retry-after: 60`) on collection endpoints and Shilav escalated to a 403 challenge; the existing sync already sees 129/301 requests 429. The paste resolver (D59) shares that egress. Collection `sort_order` is not exposed, so position is not a known popularity signal.
- **Cross-store SKU merge**: all 106 SKUs shared across chains are collisions between store-internal codes (`115501` is a towel at one chain and a toaster set at another); real EAN overlap is 0.
- **"Older" department and stage UI**: only ~5% of rows; a subcategory flag suffices.
- **Checklist sections by "when needed"**: puts most essentials in one section. Big gear stays a core gift (D14 ships it after the birth).
- **8-card shelves per need**: ~192 images, ~70% never seen on a 375px screen.
- **"Popular in registries"**: no real usage data (D57 demo lists only).
