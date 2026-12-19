# Privacy requests and leaked registry links

**Launch gate:** The editor supports scoped reads, corrections and partial containment. It has no general unpublish, link rotation, complete personal export or irreversible erasure workflow. Keep unsupported requests open with the product owner. This playbook does not authorize direct database changes.

## 1. Verify the requester

Assign an opaque case number. In a restricted channel collect only the request type, affected fields, role and return contact. Acknowledge without confirming a list exists. Never request forwarded links, cookies, identity documents, payment receipts or screenshots.

- **Owner or partner:** Confirm control through the existing member mailbox and have them sign in themselves for editor actions. Check current membership and role, not just `couples.email` or knowledge of the public link. Both edit the same list (D44, D65). Neither can authorize erasing the other's records.
- **Guest:** Direct them to the original browser and list. Its `HttpOnly` cookie authorizes only their own hold actions, not a support disclosure. There is no guest account. A giver name, amount or slug is not proof. Escalate lost access, disputed authority and requests beyond self-service without disclosing matches.

## 2. Contain unwanted sharing

1. Ask the member to stop distributing the link and QR code and remove posts they control. Cancel open invites if needed. The owner can remove a partner; a partner can leave. This ends that member's sessions, not public access.
2. **Closing is not revocation** (D56). Close to stop new holds, contributions and payment reveal. The page, cover and configured shipping address remain readable; reports, releases, blessings and couple corrections still work. Clear sensitive address fields, payment details, story and cover as appropriate. Check for a fallback legacy cover URL.
3. Escalate an exposed link immediately. Unpublished lists look missing (D30), but republishing the same slug restores access. Do not use partner joining as a takedown. Removing a photo at origin cannot recall downloads or previews. Check all versions of `/r/{slug}/cover` and `/editor/cover`; public and private caches respectively can retain immutable responses for a year. Request purges where controlled and record outstanding copies.
4. Warn about outstanding holds: unpublishing blocks guest reports and releases. Rotation would change both `gst_{slug}` and the tab's `ilwr.holds.{slug}` lookup. Neither losing the cookie nor changing the link frees units. Have the couple reconcile each unit in the tracker; never release by assumption.

## 3. Scope and respond

Inventory only the verified scope, including records outside the current editor:

- Memberships, creator details, invites in every state, sessions (including legacy owner sessions), email-based login tokens and mail sends.
- Draft, closed and abandoned lists, family and baby details, delivery and payment fields, uploads, item notes and URLs, including inactive items. Under D65 joining another list removes a prior owned list without guest history; **any** reservation (even released), contribution or blessing keeps it unpublished, potentially without its former owner.
- All reservation units, giver names, contribution reports, standalone and linked blessings, guest identifiers, retry keys and `guest_writes` IP hashes. Include applicable mail provider records, logs, support copies and backups.

**Access:** Use the authenticated editor or guest hold view first. Neither is a full export. Require approved review and secure delivery to the verified requester for anything further; exclude other people's data and credentials.

**Correction:** Use editor fields and supported reservation transitions only (D53). Escalate unsupported identity and guest-text changes. Never edit, void or delete contributions (D54), or remove items to clear history (D45). Zero claimed units do not rule out released reservations.

**Erasure:** Report precisely what was removed, hidden or retained. Do not cascade-delete a couple or list. Catalog sync prunes login tokens over seven days past use or expiry, sessions over 30 days past revocation or expiry, and mail sends over two days old (D73). Hour-old IP records are pruned opportunistically on later qualifying writes to the same list. Neither process erases dormant registries or invites.

## 4. Require decisions and rehearse before launch

The product owner must approve verification and delivery for non-self-service cases, emergency revocation and hold recovery, and a retention/erasure policy covering shared history, providers and backups. Resolve any conflict with [D45 and D54](decisions.md) before implementing irreversible changes. Define a restricted restore record separate from the audit log.

Dry-run with synthetic owner, partner, two guests and an abandoned list. Require:

- Unverified requests disclose nothing; removed partner sessions fail; another guest's data stays private.
- Closing behaves as above. For a future revocation, the old link, cover and reveals return not found at origin, including after republishing. Check warm caches separately.
- Held plus purchased units equal claimed units; contribution sums and counts reconcile; unrelated records remain unchanged.
- After an isolated restore, keep traffic and mail off, reapply approved removals, corrections and revocations since the snapshot, repeat cache cleanup and rerun these checks before reopening. Block reopening if replay cannot be verified.

Record only case number, timestamps, role, verification outcome, approval reference, action categories, counts, checks and unresolved follow-up. Keep names, contacts, slugs, identifiers, secrets and payloads out of audit logs. Mark missing controls **blocked**, not passed.
