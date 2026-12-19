# Privacy and terms: review pack (231400)

Input for Daniel and an Israeli privacy-law reviewer. It describes what the code does; it is not a legal opinion or an approval. The Hebrew texts live in `apps/web/src/lib/legal.ts` and render at `/privacy` and `/terms`. `e2e/deploy-privacy.spec.mjs` pins the load-bearing sentences, so change all three together.

## Data map

| Who | Data | Where it is stored | Who can see it | How long |
|---|---|---|---|---|
| Couple (editors) | Member and invitee emails, invite state, hashed login and session tokens, `mail_sends` recipient and time | Postgres (`couple_members`, `couple_invites`, `login_tokens`, `sessions`, `mail_sends`) | Both editors see each other's email; never guests | Members and invites have no expiry. Pruned at the end of the weekly catalog-sync: login tokens 7 days after use or expiry, sessions 30 days after revoke or expiry, mail sends after 2 days (D73) |
| Couple | Display names, story, cover photo (bytes in Postgres), city, due date, baby name and gender, items and notes | Postgres (`registries`, `registry_covers`, `registry_items`) | Anyone holding a published link (D30); also WhatsApp/OG preview caches | Until someone deletes it; no expiry or delete button |
| Couple | Full shipping address and notes; Bit/PayBox numbers and recipient name | Postgres (`registries`) | Anyone holding the link, on tap: address while published even when closed (D49), numbers only while open (D13, D41). No identity or purchase check | As above |
| Guest | Per-list random id (`gst_{slug}` cookie, 180 days), reservations incl. released, report times, optional giver name, contribution amounts, blessings | Postgres (`reservations`, `contributions`, `blessings`) | Editors see names, blessings, gifts and amounts (D52); other guests see only status, totals and counts | No expiry. Contributions are immutable (D54) |
| Guest | HMAC of client IP (IPv6 per /64), action, units, time | Postgres (`guest_writes`, D72) | Nobody in the product | Rows older than 1 hour pruned only when a later capped write with an IP hits the same list |
| Browser | `sess` (30 days), `gst_{slug}` (180 days), `ilwr.holds.{slug}` in sessionStorage | Visitor's browser | Server-only cookies (`HttpOnly`) | As listed. No analytics or third-party scripts (CSP `script-src 'self'`) |
| Support | Request emails | Daniel's Gmail | Daniel | No policy |

Recipients outside the database:

- **Railway**: hosts `web`, `api`, `catalog-sync` and Postgres in `iad` (Virginia, US). Its own edge and HTTP logs (IP, path) are outside our control. App logs are coded JSON lines with no access log and no SQL parameters in production (D73).
- **Brevo**: recipient address and message body: login link, or invite link plus the inviter's list names (D68).
- **Sentry**, only with `SENTRY_DSN`: server errors from `api`, `web` and `catalog-sync`, scrubbed to method, status, exception type and file/function/line. No cookies, headers, bodies, query strings or URL paths (`observability.py`, `apps/web/src/lib/sentry.ts`).
- **Grafana (OTLP)**, only with `REGISTRY_OTLP_ENDPOINT`: request counts, latency, mail outcomes, catalog freshness and fixed error codes. No personal data (`telemetry.py`, `apps/web/src/lib/ops.ts`).
- **Shops, Bit, PayBox**: only what the guest gives them. Outbound links are `noreferrer` and the site sends `Referrer-Policy: no-referrer`, so the shop does not get the list URL.
- **Backups**: manual `age`-encrypted dumps on the operator's machine, kept for about five weeks (`docs/deploy.md`). This is a runbook step, not code.

## Open questions for the reviewer

1. Which Amendment 13 notice items are still missing: legal basis or purposes per field, whether supplying data is voluntary and what happens if it isn't, a database registration or controller identity, and the right to complain to the Privacy Protection Authority?
2. Is one notice reached from the footer enough at each point of collection? Consider the due date, children's details and photos, address notes, and data about third parties such as the partner and gift givers.
3. Is "anyone with the link can tap to see the address or payment numbers" acceptable with no access control, given D13, D41 and D49? Is closing, which keeps the address reveal open, an adequate control?
4. Transfers abroad: Railway (US), Brevo, Gmail, and Sentry and Grafana if they are turned on. Their processing regions have not been checked. What is required: agreements, notice wording?
5. How does an erasure request apply to shared records? Guest contributions are immutable by design (D54), and a list with history is kept on partner join (D65).
6. Retention: do member, list and gift data need a defined limit instead of "until asked"? Do backups, Railway logs and support mail need one?
7. Terms: are liability, governing law and a changes or "last updated" clause needed for a free pilot?

## Daniel's decisions before public sign-up

- Contact: the notice still names `daniel.3.mor@gmail.com` and "private friends pilot". The ticket asks for a mailbox on our own domain. Change `copy.privacy` and the spec together.
- Erasure: the notice says requests are handled manually and that shared records may not be fully deleted. No unpublish, export or erasure tool exists (`docs/privacy-operations.md`). Decide whether to build one before launch or keep the manual wording.
- Public sign-up (`PUBLIC_SIGNUP_ENABLED`) changes the pilot sentence in the notice. It also starts storing an HMAC of the requester's IP on `mail_sends`, so the notice needs a line for it.
- Whether to name backups, and their five-week window, in the notice. It currently says only that deleted data "may remain for a while in backups and provider logs".
- Approve both Hebrew texts and record the approved version and date here.
