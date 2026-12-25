# Decision log

Living record of what is locked, what is parked, and why. Update this file when a decision changes; do not silently contradict it in other docs.

Status values: `LOCKED` (design and POC assume it), `PARKED` (deliberately deferred), `OPEN` (blocks something, needs an answer).

## Locked

| # | Decision | Detail | Status |
|---|---|---|---|
| D1 | Reference product | [Babylist](https://www.babylist.com/) is the UX north star: one public list page, guest buys without an account, gift tracker for the couple, group gifting, cash and gift-card funds, one shareable link. | LOCKED |
| D2 | Wedge | Baby registry ("רשימת לידה") only. Wedding, birthday, and generic wishlists are out of this phase even though the platform should not architecturally forbid them. | LOCKED |
| D3 | Design surfaces | Three surfaces get designed: (1) public guest registry page, (2) couple editor, (3) retailer embed widget. | LOCKED |
| D4 | POC scope | POC implements only surfaces 1 and 2, with mocked shop catalogs. No shop cards, no real retailer APIs, no real payments, no cloud. | LOCKED |
| D5 | Gifting model | Hybrid: product items (outbound) + one Bit/Paybox cash fund (`שי`) + optional group gifting on expensive items. Cash is D13/D50, never a shop card. Superseded gift-card half: see D51. | LOCKED |
| D6 | Language | Hebrew only, RTL. No English UI in this phase. Internal docs stay in English; all user-facing copy is Hebrew. | LOCKED |
| D7 | Guest identity | No guest account. Optional name and blessing. The couple sees who gave what (Babylist Gift Tracker default, not surprise-by-default). | LOCKED |
| D8 | Double-buy prevention | Other guests must see that an item is already taken or partially funded. Reservation state is public, giver identity is not. | LOCKED |
| D9 | Visual tooling | Figma Make prompting only. No Figma plugin, no Figma MCP, no hand-built component library. Deliverable is a paste-ready prompt pack. | LOCKED |
| D10 | Phase output | This phase produces docs only: decision log, PRD-lite and UX spec, council notes, Figma Make prompt pack. No application code. | LOCKED |

## Locked, round two (post-council)

Resolved after the first council. These supersede any council brief that contradicts them.

| # | Decision | Detail | Status |
|---|---|---|---|
| D11 | No money custody, ever | We never hold, route, escrow, or disburse funds, and there is no checkout anywhere in our product. This removes licensing, float, refunds, and partial-fund unwinding as problems. Every gift action is an outbound handoff followed by a return self-report. | LOCKED |
| D12 | Self-reported purchase confirmation | Babylist-style modal on return: "האם רכשת את הפריט?" with yes and no. Yes updates the registry so other guests do not duplicate-buy. The record is self-reported by the guest, never derived from a transaction we processed. | LOCKED |
| D13 | Inline contact reveal | For cash gifts, the guest sees the couple's phone or payment handle inline with a copy button ("צריכים את הפרטים של נועה ואיתי?") and sends money directly via Bit or PayBox. We display, we do not process. | LOCKED |
| D14 | Publish window | The list is built pre-birth and published at the birth announcement. "נשלח אחרי הלידה" is the default item framing. This converts the common reluctance to bring baby equipment home before the birth into a feature rather than a blocker. | LOCKED |
| D15 | Amount visibility | Item prices and group-gift remaining amounts are public. Per-guest contribution amounts are never public; they appear only in the couple's tracker. | LOCKED |
| D16 | Reservation lifecycle | Two-step: reserve, then confirm via D12. No visible countdown to the guest. The couple can release or correct any item in the tracker. | LOCKED |
| D17 | Blessings are private | A blessing is a message to the couple only. No public blessings wall, no public guestbook. | LOCKED |
| D18 | Retailer widget is a prototype only | Designed as UI and UX frames with no partnership assumed. No attribution panel, no retailer co-branding, no revenue-share narrative, no POC path. | LOCKED |

Consequence worth stating plainly: because of D11 and D12, the product is a **coordination layer**, not a commerce layer. Our screens never take a card. Trust design therefore shifts from "this checkout is secure" to "this page is really from Noa and Itai, and we are not asking you for money."

## Locked, round three (implementation)

Resolved with the human before writing code. These are implementation decisions; the product decisions above are unchanged.

| # | Decision | Detail | Status |
|---|---|---|---|
| D19 | The implementation phase is open | Supersedes D10, which read "this phase produces docs only, no application code". Docs remain the source of truth for behaviour; the repo now also contains the POC. | LOCKED |
| D20 | Stack | Monorepo. `apps/web` is Next.js App Router, TypeScript, Tailwind v4. `services/api` is Python, FastAPI, SQLAlchemy, Alembic, internally modularised as `registry`, `catalog`, `gifting`, `identity`. Postgres. | LOCKED |
| D21 | Dev topology | Docker Compose owns `db`, `mailpit` and `api`. The web dev server runs on the host, because containerising a Next dev server on macOS costs every edit cycle through the VM file-watching boundary. A `full` compose profile also runs `web` for the whole-topology check. Docker was a preference, not a requirement. | LOCKED |
| D22 | Catalog is a live-harvested seed | Closes O1. All four chains run Shopify and serve `products.json` with no rate limiting and no auth, verified. We harvest real products once into a versioned snapshot and seed from it, so the data and the schema are real while the runtime has no external dependency. `CatalogPort` keeps two implementations: the harvested seed (default) and live Shopify (proven, used for re-harvesting and for the paste-a-link resolver). | LOCKED |
| D23 | Security is explicitly deferred | The magic link is a stub to make the POC work, not an identity design. No database-level read isolation, no rate limiting, no hardening pass in the POC. We revisit identity and security as its own piece of work with a real identity provider. Nothing in the POC may make that harder, but nothing waits for it either. | LOCKED |
| D24 | The Figma Make render is a north star, not a contract | It is a visualisation of where we are heading. Where implementation reality and the render disagree, implementation reality wins and the deviation gets recorded. The device mockup, the fake iOS status bar and the home indicator are artifacts of how Make previews a design and are not part of the product. | LOCKED |
| D25 | Eight checkpoints, not six | C3 split into the double-buy core and the money surface; the couple editor split into three by capability; hardening last. The reserve path is the product, and it was sized like a form. | LOCKED |

Resolved open questions: **O1** is closed by D22.

## Locked, round four (scope reductions)

Taken with the human after C1, before the C2 schema was written. Every one of these is a removal, and they land now precisely because a field that never becomes a column costs nothing, while a column removed later costs a migration.

| # | Decision | Detail | Status |
|---|---|---|---|
| D26 | No stock state, anywhere | We cannot know a chain's stock without an integration we do not have, and a wrong "אזל מהמלאי" is the same trust event as a wrong price. There is no `in_stock` field on the catalog or the item, and no out-of-stock item state. The price disclaimer `המחיר מתעדכן באתר החנות` carries the whole "reality lives at the chain" message on its own. | LOCKED |
| D27 | No item priority | `חובה` / `רצוי` / `נחמד שיהיה` is removed from the item, the card, the detail sheet, the editor and the sort options. Curation is the couple's act of putting something on the list at all; a three-level ranking asks them for more work whose only guest-visible effect is mild pressure. List order already expresses emphasis. | LOCKED |
| D28 | One cash envelope, never a named fund | A fund named after an item (`קופה לעגלה`) duplicates group gifting, which already collects money toward a specific item, and it implies we are holding that money toward that purchase — which D11 says we never do. A registry has at most one cash gift: a plain envelope, no target, no meter, no item in its name. Group gifting stays on real items, where the target is the item's real price. | LOCKED |
| D29 | No post-birth state | The lifecycle is `published -> closed`. The pre-birth framing `נשלח אחרי הלידה` already carries D14's shipping promise, and per D14 publishing *is* the birth announcement, so a second hero and a re-sorted list were a second design of the same page with no new gifting capability behind it. `born_on` and the announcement hero are gone. | LOCKED |
| D30 | Not-yet-published is not a guest-facing state | An unpublished registry answers exactly like a wrong slug: not found. Publishing survives as the couple's action (D14) and as a nullable `published_at` on the row, but `הרשימה עדיין לא פורסמה` is deleted. A guest only holds the link because the couple sent it, which happens at the announcement; and a leaked pre-birth link that confirms "נועה ואיתי have a registry" leaks more than a 404 does. This also removes the lifecycle enum and its transition validation: two timestamps, `published_at` and `closed_at`, say everything the four-state machine said. | LOCKED |

Consequence for the C2 schema: `registry_items` has no `priority`, no `out_of_stock`; `catalog_items` has no `in_stock`; `registries` has no `lifecycle` enum and no `born_on`.

## Locked, round five (the guest write loop)

Taken while implementing C3. These are implementation decisions, small enough that they were not worth interrupting for, and load-bearing enough that reversing one should be deliberate.

| # | Decision | Detail | Status |
|---|---|---|---|
| D31 | The web mints the guest cookie, the API only reads a header | The council settled that a guest is identified by an `HttpOnly` per-registry cookie; this decides where it lives. The cookie is set by the `/bff` route handlers on the web origin and forwarded to the API as `X-Guest-Id`, because the browser never talks to the API and the API therefore has no origin to set a cookie on. There is no `guests` table: the cookie value *is* the guest, and presenting it is the entire authorisation model for reporting or releasing your own hold. | LOCKED |
| D32 | Idempotency is a unique column, not an idempotency store | `Idempotency-Key` is unique on `reservations`, and a replay returns the reservation the first attempt created. No generic key-to-response table, because only one guest write is not already idempotent: reporting and releasing set a state, so a double tap changes nothing, while creating a hold moves a counter. The same one-line pattern extends to contributions when they land. | LOCKED |
| D33 | The hold is placed before the handoff, so leaving the handoff sheet releases it | Reserving on tap is what makes the item go dark for other guests immediately, which is the whole of D8. The cost is a hold that exists before the guest has done anything, so dismissing the handoff sheet - the X or `ביטול`, either one - hands the unit back. Dismissing the *report* question does not, and that is now the only way to keep a hold without answering (D35). | LOCKED |
| D34 | A closed registry refuses new holds and still accepts reports | A guest holding a unit must always be able to say what happened to it, or a couple who closes their list freezes the ledger mid-truth. Closing stops new holds only. | LOCKED |
| D35 | An explicit "לא רכשתי" releases the hold; dismissing the question keeps it | Taken with the human after using C3. The report modal's second option used to read `עוד לא` and keep the item locked, which is indefensible without a timer: a guest who decided not to buy could strand the best item on the list until the couple noticed. The button now says what it does — `לא רכשתי, לשחרר את הפריט` — and the guest who is genuinely mid-purchase does not answer this question at all, they dismiss it, which is stated on the modal. The holder then sees `שמור לך` and can tap the card to reopen the question; every other guest sees `כבר נתפס`. Supersedes the PRD's original `עוד לא keeps the item reserved`. | LOCKED |
| D36 | "למי להגיד תודה?" is asked once, at the end | It was on the handoff sheet *and* the blessing sheet, so a guest who typed their name on the way out was asked again on the way back. It stays on the blessing sheet only: on the way out the guest is trying to leave for the shop, and on the way back they have a reason to be typing. | LOCKED |
| D37 | The cash gift is titled as a `חיבוק`, never a `מעטפה` | A Hebrew `מעטפה` is the paper wrapper you hand over at a wedding, not the gift. The gift itself is a `שי` — the cash people give at a brit. The tile names whichever apps currently have a number (`חיבוק בביט 💛`, `חיבוק בפייבוקס 💛`, `חיבוק בביט / פייבוקס 💛`, or `חיבוק 💛` when neither) (D50); the subtitle is `כל סכום, ישירות אלינו`. Everywhere else the couple and guest talk about this option, the word is `שי` (`לתת שי`, `להוסיף שי`), never `מעטפה`. | LOCKED |

One thing C3 measured rather than assumed: regressing the reserve path to a read-then-write and re-running the concurrency tests, the two-guest race still passed - the threads did not overlap - while six guests on two units produced five winners. A small race is a timing coincidence; the crowd is the test that detects an oversell. Noted in `tests/test_reserve_race.py` so nobody trims it.

## Locked, round six (the money surface)

Taken while implementing C4. The shape of these is the same as round five: small
enough not to interrupt for, load-bearing enough that reversing one should be
deliberate.

| # | Decision | Detail | Status |
|---|---|---|---|
| D38 | Money is recorded once, at "שלחתי", and never refused | There is no hold on a contribution and no second step. A guest reaches the write only after seeing the couple's Bit handle, so the transfer has already happened on their phone; the row is a record of that (D11, D12). Consequences, both deliberate: money toward an already-complete group gift is still recorded, because refusing it would lose a real gift and overshooting is the couple's happy problem; and a failed write leaves the sheet open with the error rather than advancing, because the alternative is a gift the couple never sees. | LOCKED |
| D39 | Contributions are addressed to an item, not to a "target type" | The council's contract had `POST /contributions {target_type, target_id}`. Since D28 there is only one thing a target can be - a registry item, either the envelope or a product the couple opened for group gifting - so the route is `/items/{item_id}/contributions`, matching the reservation route, and the redundant discriminator is gone. | LOCKED |
| D40 | The blessing write is what carries the guest's name | D36 put "למי להגיד תודה?" at the end of the flow, which means the name arrives after the gift is already recorded. Rather than re-reporting the purchase to attach it, the blessing write takes an optional `reservation_id` or `contribution_id` and stamps the name onto that row. One call, one meaning: this is the screen where a guest says who they are and what they wanted to say. | LOCKED |
| D41 | The couple's payment handle has exactly one route, and it is a `GET` | D13's reveal is a separate request rather than a field on the registry payload, so a page scrape gets the list and not the couple's phone number. `tests/test_health.py` allows precisely one route containing the word "payment" and asserts it exposes no other method, because a `POST` there would be the first step toward custody (D11). | LOCKED |

One thing C4 measured rather than assumed: computing the new total in Python
instead of letting Postgres evaluate `contributed_agorot + :amount` against the
locked row left ₪410 of ₪940 in the couple's tracker, while every sequential
test still passed. Noted in `tests/test_contribute_race.py`.

## Locked, round seven (the couple's editor)

Taken while implementing C5. D23 already said the magic link is a stub; these
decide what the stub is allowed to touch, and what the editor may not undo.

| # | Decision | Detail | Status |
|---|---|---|---|
| D42 | The API owns the session token, the web owns the cookie | Same split as the guest id (D31), for the same reason: the browser never reaches the API, so the API has no origin to set a cookie on. `POST /auth/session` answers with an opaque token in the body, the web app stores it `HttpOnly` on its own origin, and every `/me` route reads it from `X-Session-Token`. The whole of what the rest of the API knows about identity is `load_session(token) -> Couple`, which is the line a real identity provider replaces. | LOCKED |
| D43 | Asking for a magic link creates nothing, and always answers `202` | The token row carries the email; the couple row is created when the link is followed. So mailing a stranger cannot fill the table with half-registered people, and the response cannot be used to ask whether an address has an account - including when the mail server is down, where a `500` would be exactly that oracle. Tokens are stored as sha256 and compared in constant time, because doing otherwise would be a habit rather than a shortcut. | LOCKED |
| D44 | One registry per couple, enforced by a unique index | The editor's routes are `/me/registry` and carry no identifier, which removes every ownership comparison from the code: a wrong id and someone else's id are the same `404` because the query filters on the session. That only holds if a couple has exactly one list, so the constraint lives in the database. The five demo registries were re-pointed onto five couples to match. A second list is a product question - whose link is in the group chat? - with no evidence for it yet. | LOCKED |
| D45 | The couple may not edit away a guest's action | Quantity cannot drop below what is already claimed, group gifting cannot be switched off while contributions are attached, and an item with history is deactivated rather than deleted. Re-adding a deactivated hug turns that same row back on and keeps its contributions. The item settings screen disables those controls with the reason next to them, and the API refuses them anyway. Losing a guest's gift to fix a typo is the one failure this product cannot absorb. | LOCKED |
| D46 | Group gifting has no target field: the target *is* the price | Turning the toggle on copies `price_agorot` into `target_agorot`, and repricing the item moves the target with it. One number, so the meter cannot drift from the thing being bought (D28). It also means group gifting requires a price and a single unit - a crowd cannot fund "three of these". | LOCKED |
| D47 | The editor writes through server actions, not `/bff` route handlers | The one place this codebase uses two patterns for the same job, so the reason is written down: the guest surface writes from inside a client component holding optimistic state, which needs a URL to fetch; the editor is forms and navigation, where an action is the whole mechanism. The magic link is the exception that proves it - following it has to set a cookie, which only a route handler may do, so `/editor/session` is one. Amended (2026-12-14): the cover upload is a second route handler, `POST /editor/cover`, because a photo is a binary body far larger than a server action should accept; with it gone, actions keep Next's default body limit. It checks `Origin` like an action does. The magic link's cookie is now set by `POST /editor/session` from the continue page (D71). | LOCKED |
| D48 | Publish lands in C5, the share screen does not | The plan put publishing with the share surface. But a checkpoint that builds a list and cannot make its link work has no gate a human can check, and publishing is one timestamp and one button. WhatsApp, the QR code and the Open Graph preview stay in the next checkpoint; what ships here is the link and a copy button. | LOCKED |

One thing C5 changed after measuring rather than assuming: the editor home was
handing its client component the whole `OwnerRegistry`, and a client component's
props are serialised into the page - so the couple's Bit number was in the HTML
of a screen that never displays it. The prop is now field by field.

## Locked, round eight (the address at handoff)

The adversary brief cut "address collection" next to thank-you automation and
shipping tracking. That cut still holds for *us* running shipping. What it does
not cover is the other half of the outbound handoff: a guest at שילב who does
not already know where to send the box.

| # | Decision | Detail | Status |
|---|---|---|---|
| D49 | Shipping address is a D13-style reveal, not a shipping product | Guests still buy at the chain. The couple may optionally store a street, entrance, floor, apartment, postal code and a free-text note so a guest on the product handoff can copy them. City stays the public caption it already is (`תל אביב · נשלח אחרי הלידה`). כניסה, קומה and דירה are three fields; `הערות נוספות` is for the building that does not fit those three. The street is absent from the public payload and is fetched only when the guest taps `צריכים את כתובת המשלוח של…`, and the sheet says the address does not transfer into the shop. Presence is a boolean (`hasShippingAddress`) so a list with no street does not offer a dead link. We still never ship, track, or collect a guest address. | LOCKED |

## Locked, round nine (independent money rails)

Taken while the couple was testing C6. Bit and PayBox are two ways of sending
a שי, not a choice of one app.

| # | Decision | Detail | Status |
|---|---|---|---|
| D50 | Bit and PayBox are two rails from one Israeli mobile | Guests may send in Bit, PayBox, or either. The schema keeps `bit_handle` and `paybox_handle` so a reveal can list live rails; the public payload carries only `hasBit` / `hasPaybox`. The D13 reveal is still one GET `/payment-handle` (D41) and answers `{ rails: [{ method, handle, displayName }] }`. The editor does not XOR the apps and does not treat an empty field as an off switch: one phone and a display name, the שי checkbox enables the cash tile, and save writes that number to both columns. Contributions do not record which app was used. | LOCKED |

## Locked, round ten (cash is Bit/Paybox only)

Taken after C6. Shop cards were a leftover of D4/D5's Babylist-shaped hybrid. They are out.

| # | Decision | Detail | Status |
|---|---|---|---|
| D51 | No shop cards | Item kinds are `product` and `fund` only. There is no chain gift-card tile, no guest outbound to a merchant card page, and no couple picker for שילב / מוצצים / עגליס / בייבי סטאר cards. Guests who give money use Bit/Paybox (D13, D50). The guest cash filter is `שי`. Supersedes the gift-card half of D4 and D5. | LOCKED |

## Locked, round eleven (the couple's ledger)

Taken with the human while planning C7: the tracker, D16's corrections, and closing the list.

| # | Decision | Detail | Status |
|---|---|---|---|
| D52 | The tracker is a gifting read | `GET /me/registry/gifts`, owned by the gifting module. One row per held or purchased reservation and one per contribution; released reservations are not listed. The guest cookie id never leaves the API. A blessing attaches to the gift it came with by guest and item; a blessing with a message that matches no listed gift is listed on its own; a name-only blessing is not listed on its own. Gifts on hidden items still appear. `GET /me/registry` keeps hiding giver data. | LOCKED |
| D53 | Couple corrections, and every reservation transition is conditional | Implements D16. The couple may move held to released, held to purchased, and purchased to released. Every reservation state change, guest or couple, is a conditional `UPDATE` on the current state, and the item counter moves only when that `UPDATE` returned a row, so a couple release and a guest release racing on one hold decrement once. `resolved_by` (`guest` or `couple`) records who made the last transition. | LOCKED |
| D54 | Contributions are immutable | The couple sees what guests reported. There is no void, edit or delete. A group gift can show money that never arrived, and that is accepted: correcting it would mean the product arbitrating whether a transfer happened, which D11 says it never sees. Supersedes the council's `voided_at` and corrections-as-rows. | LOCKED |
| D55 | No thank-you feature | The G9 confirmation already thanks the guest, and the couple thanks people themselves. No `thanked_at`, no composer, no `תודה` column and no `ממתין לתודה` filter. Supersedes PRD ed-C9's thank-you column and CTA, the UX brief's C10 composer and the council's `thanked_at`. | LOCKED |
| D56 | Closing is reversible | `POST /me/registry/close` stamps `closed_at` on a published list and keeps the first stamp; `POST /me/registry/reopen` clears it. D34 is unchanged: a closed list refuses new holds and money and still accepts reports, blessings and the couple's corrections. Supersedes the one-way Closed state in PRD section 5. | LOCKED |
| D57 | Demo registries carry a ledger that reconciles | Every claimed unit in the seed has a reservation row and every contributed agora a contribution row. The demo composer derives the counters from the ledger, and a test runs the seed and reconciles them. | LOCKED |

## Locked, round twelve (the front door)

Taken after C8. `/` was a dev index. The human uses the app as a couple and as a guest.

| # | Decision | Detail | Status |
|---|---|---|---|
| D58 | The bare domain is the couple door | `GET /` redirects to `/editor`, which already sends a signed-out visitor to `/editor/enter` and a couple with no list to `/editor/new`. There is no dev index, no state gallery, and no directory of registries. `/dev/states` is removed. `/dev/og` stays a non-production checker and is not linked from a product page. The email screen says, from `copy.ts`, that a list someone received opens only from the WhatsApp link. Demo registries remain seed for tests (D57) and are not an entry point. | LOCKED |

Resolved open questions: **O2** is closed by D55.

## Locked, round thirteen (paste a product link)

Taken with the human after the add-by-link council. Briefs and the consolidation are in `docs/council/add-by-link/`. The couple copies a product URL from a shop and pastes it. Installing an extension is out.

| # | Decision | Detail | Status |
|---|---|---|---|
| D59 | Paste reads one Shopify product on the four chains | A paste field on the add screen, above the existing search and manual tabs. The server accepts a direct `https` product URL on שילב, מוצצים, עגליס, or בייבי סטאר only (`/products/{handle}`, collection prefix allowed), builds `https://{harvest host}/products/{handle}.js` itself, and copies chain, title, image, price in agorot, and the buy URL onto the registry item. No catalog row and no foreign key. Numeric `variant` is kept; tracking parameters are dropped. `.js` prices are already agorot; the harvest's decimal `products.json` converter is not reused. Unknown host, non-product path, timeout, or a non-200 opens the existing manual form with the URL kept and nothing fetched. No extension, bookmarklet, share target, HTML scrape, Open Graph, JSON-LD, or model. Shortened and wrapped links are not followed. In the first public version an unknown shop link shows the supported-stores notice instead of the manual form, and manual items carry no link (2026-10-27). Amended (2026-12-25): any URL that identifies one product on the four stores is read: `http` or no scheme, the stores' `myshopify.com` hosts, extra path segments or tracking, and a store link inside another link's query, which is taken from the text and never fetched. The server still fetches only the `https` URL it builds. Handles with Hebrew or symbols such as `™` are accepted, raw or percent-encoded, and stored percent-encoded, as the catalog sync stores them. Shorteners and redirects are still not followed. | LOCKED |
| D60 | A missing variant is a pick, not a guess | One variant, or a price that does not vary, is taken. Several variants and no `variant` in the URL: the couple picks from that payload before save, and the chosen variant's price and buy link are what the guest gets. The first variant is never used silently. Amended (2026-12-25): a variant chosen in the URL is kept even when all prices match, with its own image and buy link; with none chosen and one price, the item has no variant. A list item with no variant stands for the whole product, so pasting that product again, or one variant of it, is `already_on_list`. Two named variants remain two items. | LOCKED |
| D61 | A resolved card is not a form | The couple does not edit the shop's price, title, or category. Those come from the product read, with the harvest's existing title shortening. The category is the synced catalog row's (`chain_slug` + `external_id`, D66), and the keyword category only when no row matches (amended 2026-12-05). Save stores a second server read, so the browser cannot supply the price. The only actions on a successful read are the variant pick when D60 requires it, then `להוסיף לרשימה`. | LOCKED |

## Locked, round fourteen (full catalog)

| # | Decision | Detail | Status |
|---|---|---|---|
| D62 | The catalog is every published product, refreshed weekly | The four chains are imported whole, not the curated harvest. The committed snapshot stays the seed for tests and demo (D22); the full set comes from sync, not a 17k JSON in git. Search still reads the database. A separate worker refetches from sitemap `lastmod`, then `products.json`, then `/products/{handle}.js` when a handle is missing or the JSON endpoint is rate-limited. A product absent from a successful sitemap gets `removed_at` and drops out of search; registry items are copies and stay. A sitemap error removes nothing. List prices follow the catalog (`chain_slug` + `external_id`) except group gifts, whose price and D46 target stay put. No stock column (D26). Unmapped products are kept as `other` (אחר), not dropped. Amended (2026-12-14): a product with no store photo is kept with a null `image_url` and shows its category glyph; it is never a need thumbnail. Products a chain hides from its sitemap (bundle parts marked `noindex`) are not imported. Search maps common brand misspellings and a brand typed as one word (`babybreeze`, `בריזה`, `בייביברזה`) to the vendor, and `מעקר` to sterilizers. | LOCKED |

## Locked, round fifteen (cover photo)

Taken with the human for the story screen. The pasted cover URL was a stand-in.

| # | Decision | Detail | Status |
|---|---|---|---|
| D64 | Covers are uploaded or a preset, never hot-linked | A cover is bytes in Postgres (`registry_covers`) or a preset id, not a URL the editor pastes. Position is `cover_focus_x`, `cover_focus_y` (0–1) and `cover_zoom` (1–3) inside the guest arch. Storage is revisited at deploy. A legacy `cover_image_url` still renders only when the list has neither an upload nor a preset. Amended (2026-12-14): storage stays in Postgres in production (revisited at deploy, D67). `PATCH /me/registry` accepts `coverImageUrl` only as `null`, to clear a legacy URL; any string is `422`. An upload whose header claims more than 64 megapixels is refused as `cover_bad_type` before decoding. | LOCKED |

## Locked, round sixteen (a second parent)

| # | Decision | Detail | Status |
|---|---|---|---|
| D65 | One partner may edit the same list | A couple has an owner and at most one partner, both rows in `couple_members`. Each signs in with their own magic link (D23); login resolves the address through `couple_members`, and `couples.email` stays the creator's address. Either member may invite by email while there is no partner yet. On accept the partner chooses: join the inviter's list, or stay and decline. Joining deletes their list when it has no guest history, and unpublishes it without deleting it when it has reservations, contributions, or blessings (D45). The owner removes the partner; the partner leaves. Removal and leaving delete that member and their sessions, so the next request is 401. D44 is unchanged: still one registry per couple, and owner routes still filter on the session's couple. | LOCKED |

## Locked, round seventeen (several units at once)

| # | Decision | Detail | Status |
|---|---|---|---|
| D63 | A guest holds several units in one step | One tap holds N units of one product. `quantity_claimed` moves by N in a single conditional `UPDATE` (`quantity_claimed + N <= quantity_wanted`); zero rows returned is a 409 `item_already_reserved` carrying how many units remain, and nothing is written. The ledger stays one reservation per unit (D57): the request inserts N rows, row 0 keeps the Idempotency-Key and row i uses `{key}:{i}`. Replaying that key returns the batch and does not claim again. Report and release stay the per-reservation conditional updates (D53). | LOCKED |

## Locked, round eighteen (browsing the catalog)

Taken with the human after the catalog-browse council. Briefs and the plan are in `docs/council/catalog-browse/`.

| # | Decision | Detail | Status |
|---|---|---|---|
| D66 | The catalog is browsed by need, not paged | The add screen opens on needs: a code-owned taxonomy of 9 departments and 77 subcategories (`app/catalog/taxonomy.py`), 27 of them essential, each with a count, three thumbnails and a tick when the list already has one. Older-child needs are searchable but not on the home. A product's subcategory is a pure function of stored fields: the `(chain, product_type)` mapping, then title head words inside that department, then `other`; the mappings are committed CSVs and `catalog:reclassify` recomputes every row. Colourways of one product (same store, brand, price and title stem) are one card with a colour pick before add, and totals count cards. A subcategory's order is a stored score (typical price, head-noun match, model sold at several stores, accessories down) with brand, model and store caps on the first 48. Results show 12, then the whole set with `מוצגים X מתוך N` and no page numbers. Price bands are thirds of that subcategory's prices. Each department shows at most six needs (essentials first, then the largest); the rest are one collapsed row, not a chip wall. Store chips on the home (הכול and the four stores) recount every need and its thumbnails for the picked stores, and stay picked when a need opens. Search keeps token-AND and adds Hebrew prefixes, plurals, construct form, brand transliteration, need suggestions as you type, and a jump to a named subcategory; with a query the chip row is the needs in the results, not the seven legacy categories. No stock, popularity or sales data (D26). | LOCKED |

## Locked, round nineteen (the pilot deploy)

Taken to put the first real couples on a hosted list; local development is unchanged.

| # | Decision | Detail | Status |
|---|---|---|---|
| D67 | The pilot runs in one Railway project | Postgres; `api` on private networking only, with no public domain; `web` as the only public service, on Railway's generated subdomain (no custom domain for the pilot); and `catalog-sync` as a weekly cron running `python -m app.sync --once`. The API trusts the forwarded `X-Session-Token` and `X-Guest-Id` (D31, D42), so keeping it off the internet is the primary control. The local topology (D21) is unchanged. | LOCKED |
| D68 | Mailpit is local only; production mail goes through Brevo | `MAIL_TRANSPORT=brevo` sends through Brevo's HTTP API, because the host blocks outbound SMTP, from a verified single sender: there is no domain, by the user's choice. Deliverability is best-effort, so the sign-in and invite confirmations tell people to check spam. Resend (`MAIL_TRANSPORT=resend`) is the transport once a domain exists; the switch is env-only. Failures are still logged and swallowed, so the magic-link endpoint keeps answering `202` (D43). Every mail has a plain-text part and an RTL HTML part. | LOCKED |
| D69 | The pilot is gated by an allowlist and a mail budget | A magic link is mailed only to an address in `SIGNUP_ALLOWLIST`, an existing member, or the address of an open partner invite. Login and invite mail are capped per recipient (5 an hour, 10 a day) and globally (90 a day, under the provider's daily limit), counted in `mail_sends`. A refused login still answers `202`; a refused invite answers `429 mail_rate_limited`, since the inviter is signed in and learns nothing new. This revisits D23 for the pilot; a real identity provider is still deferred. | LOCKED |
| D70 | A shared key fronts the API, and production refuses to run misconfigured | When `INTERNAL_API_KEY` is set, every request without a matching `X-Internal-Key` gets a `404`, except `GET /health`. With `APP_ENV=production` the API refuses to boot without that key, an https `WEB_BASE_URL`, Resend or Brevo configured and a non-empty `SIGNUP_ALLOWLIST`, and a preflight runs that check before migrations; it serves no `/docs`, and the seed refuses to write demo registries. Amended (2026-12-14): `GET /health/ready` (runs `SELECT 1`, answers only ok or `503`) stays behind the key; the API is private and Railway's healthcheck uses `/health`. | LOCKED |

## Locked, round twenty (production readiness, still friends-only)

| # | Decision | Detail | Status |
|---|---|---|---|
| D71 | A mailed sign-in link never signs in on GET | Mail scanners (Outlook especially) follow links before the person does, and a GET that spends the single-use token left people on "link expired". `GET /editor/session?token=` only redirects to `/editor/enter/continue`, a page with one button; its form posts the token to `POST /editor/session`, which exchanges it, sets the cookie (D42) and redirects with 303. The page sends no referrer and is not indexed. The mailed URL is unchanged. | LOCKED |
| D72 | Guest writes are capped per hour, counted in Postgres | Holds (in units), contributions and blessings are capped per registry per hour: per guest cookie (20 / 10 / 5) by counting the ledger rows themselves, and per client IP (60 / 20 / 10) in `guest_writes`, which stores only an HMAC of the address keyed by `INTERNAL_API_KEY` (IPv6 per /64) and is pruned after the window. The web relays Railway's `X-Real-IP` as `X-Client-IP`; the API trusts it only because it is private and key-gated (D67, D70), and skips the IP cap without it. Over a cap is `429 rate_limited`, checked after the idempotency replay so a retry is never refused. Reports and releases are uncapped: they only move a guest's own hold (D34, D53). Caps are settings; 0 disables one. Contributions stay immutable (D54): the user chose caps over a couple-side void. Guest `/bff` calls time out after 8 s as `503 upstream_unavailable`. | LOCKED |
| D73 | Mailed tokens never travel in an API path, and dead auth rows are pruned | `POST /auth/session`, `POST /auth/invites/lookup` and `POST /auth/invites/accept` carry their token in the body, so uvicorn's access log never records one; `test_partners.py` asserts no route path contains "token". At the end of each catalog-sync run, login tokens are deleted 7 days after use or expiry, sessions 30 days after revoke or expiry, and `mail_sends` after 2 days (longer than D69's rolling day). SQL errors are logged without bound parameters, and API logs are one JSON object per line. | LOCKED |
| D74 | Production runs on a schedule and deploys only from green CI | A `catalog-sync` Railway cron service (same image as the API, `python -m app.sync --once`, Sundays 03:00 UTC, restart never) keeps D62's weekly refresh in production. `api`, `web` and `catalog-sync` deploy from `main` only after GitHub CI passes; nobody runs `railway up` from a working tree. The web answers `GET /healthz` without calling the API. Runbook: `docs/deploy.md`. | LOCKED |
| D75 | Errors reach Sentry without personal data, and only when configured | API, catalog-sync and the web server report exceptions to Sentry when `SENTRY_DSN` is set and are inert without it. No browser SDK. Events carry no request bodies, cookies, auth or guest headers, `token` query params, or user identity; tracing is off. | LOCKED |

## Locked, round twenty-one (operating it, and the switch that opens it)

Taken for the production launch. D77 is locked as built; the switch itself stays off in production until Daniel says go.

| # | Decision | Detail | Status |
|---|---|---|---|
| D76 | Operations see codes and counts, never people | Extends D73 and D75. Sentry events from the API and the web server are rebuilt from an allowlist before sending (`scrub_event` in `app/observability.py`, `scrubEvent` in `lib/sentry.ts`): event id, time, level, logger, environment, release, the request method, the response status, and per exception its type, mechanism and frames (location and source lines). No exception value, URL, query, headers, user, tags, extra, breadcrumbs or frame variables; a bare message is `[redacted]`. No tracing, ever: the API sets no sample rate and the web drops every transaction. In production the API keeps a log line only when its template is in `_SAFE_MESSAGES` (`app/logs.py`, whose arguments are counts, statuses, chain slugs or class names): any other warning or error reads `[redacted]`, other info lines and every uvicorn access line are dropped, and an exception is its class name and frames. Grafana Cloud gets OTLP only when `REGISTRY_OTLP_ENDPOINT` (https, ending `/otlp`) and `REGISTRY_OTLP_AUTHORIZATION` (`Basic …`) are both set and valid; otherwise nothing starts. The API exports metrics and error events (`app/telemetry.py`), the web server error events only (`lib/ops.ts`). Labels are finite sets: environment, worker, operation by route prefix, status class, mail kind and outcome, chain. Event bodies are codes (`guest_write_failed`, `api_request_failed`, `mail_failed`, `web_request_error`, `guest_upstream_unavailable`, `readiness_failed`). Mail budget and catalog freshness gauges come from one time-boxed read per collection (`app/ops_snapshot.py`). An export failure never fails a request. The web's public `GET /readyz` probes the API's `/health/ready` and answers only `{"ok": true}` or `{"ok": false}` (200 or 503, `no-store`), sharing one probe across concurrent callers; every web response sends `Referrer-Policy: no-referrer`. Alerts are generated by `ops/grafana/render.py` and mailed by Grafana to one contact point; 4xx and 429 never alert. Guarded by `test_observability.py`, `test_telemetry.py`, `apps/web/tests/sentry.test.mjs`, `e2e/r5-ops.spec.mjs` and `ops/grafana/test_render.py`. | LOCKED |
| D77 | Public sign-up is one switch, and off is D69 | Amends D69. `PUBLIC_SIGNUP_ENABLED` is read by the API only and defaults to `false`, which is D69 unchanged. On, an address D69 would refuse becomes a public sign-up, mailed only when all of these hold: the request carries a parsable `X-Client-IP` and `INTERNAL_API_KEY` is set, otherwise it is refused, never uncapped; that source (an HMAC of the IP keyed by the internal key, IPv6 per /64, domain-separated from D72's hash, stored as `mail_sends.source_hash` and pruned with it, D73) sent fewer than `MAIL_PER_SOURCE_HOURLY` (10) public links in the hour; all mail in the last day is under `MAIL_DAILY_CAP` minus `MAIL_DAILY_MEMBER_RESERVE` (90 − 30); and D69's per-recipient caps hold. Pilot mail carries no source and may spend the whole cap. While on, every mail budget check takes a Postgres advisory lock that the commit releases before mail is delivered, so parallel sign-ups cannot overshoot. The login token records `public_signup`: after the switch goes off, an unspent public link answers `401 link_invalid` unless the address has since become pilot-eligible, and members keep signing in. Every valid address still gets `202` (D43): refused, capped or sourceless looks the same as sent. Production preflight requires every mail cap and the reserve to be positive, and in public mode the reserve below the daily cap; `SIGNUP_ALLOWLIST` stays required, as the rollback. The web relays `X-Real-IP` as `X-Client-IP` on every magic-link request and reads no flag. Locked for the implementation only: turning it on in production needs Daniel's explicit go, in writing (`docs/launch-checklist.md`, phase D; runbook `docs/public-registration.md`). Guarded by `test_pilot_gate.py`, `test_production_config.py` and `test_public_signup_race.py`. | LOCKED |

## Target retailers

Design content should look like these chains. None of them is integrated in this phase; all catalog data is mock.

| Chain | Site | What they have today |
|---|---|---|
| Shilav / שילב | [shilav.co.il](https://www.shilav.co.il/pages/baby-registry) | A baby-registry page behind login. Closest thing to a registry in the market. |
| Motsetsim / מוצצים | [motsesim.co.il](https://motsesim.co.il/) | Smart checklist and printable birth list, not a shareable registry. |
| Agalis / עגליס | [agalease-baby.co.il](https://www.agalease-baby.co.il/) | Birth packages and in-branch consultation, no registry. |
| Baby Star / בייבי סטאר | [baby-star.co.il](https://www.baby-star.co.il/) | Birth packages, no registry. |
| BuyMe | [buyme.co.il](https://buyme.co.il/) | Baby boxes and prepaid catalogs. Candidate distribution partner later, not a v1 dependency. |

Market read: the gap is a *universal, shareable, cross-chain* registry. Every local player is single-chain and login-gated, so gift-givers cannot coordinate.

## Parked

| # | Question | Why parked |
|---|---|---|
| P1 | Other occasions (wedding, birthday) | Baby is the wedge. Revisit after visuals. |
| P2 | Real retailer integrations and contracts | Needs a working demo first. |
| P3 | Real payments, PSP selection, invoicing, tax | POC mocks money entirely. |
| P4 | Cloud architecture | Closed for the pilot by D67: one Railway project. Local Docker microservices first, per project priority. |
| P5 | Native apps | Web only. Mobile-first responsive web is enough. |

## Open

Carried forward from the council, not blocking the Figma Make prompt pack.

| # | Question | Council positions |
|---|---|---|
| O1 | Paste-a-URL fidelity in the POC | Closed. D22 kept a live Shopify read for the paste resolver. D59–D61 specify it: four chains, `.js`, variant pick, no couple edits on a resolved card. |
| O2 | Thank-you channel | Product wants an optional guest phone with an explicit reason. Adversary wants no phone ever, only copy-ready text the couple pastes. D13 partially resolves this in the opposite direction: the couple's details are revealed to the guest, not the reverse. |
| O3 | Brand posture on the guest page | Neutral cross-chain with per-item chain marks is assumed. Alternatives are white-label per retailer, or our brand with chains in fine print. |
| O4 | Phase success criterion | Adversary's proposal: five of eight real Israeli parents say they would share the link in their birth-announcement group. The alternative, internal aesthetic sign-off, produces a different design. |
