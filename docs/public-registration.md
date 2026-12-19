# Public registration switch

`PUBLIC_SIGNUP_ENABLED` on the `api` service opens sign-up to addresses outside
the pilot. It is off by default, and off is exactly D69: the allowlist, existing
members and open invitees, under the per-recipient and daily caps. D77 locks the
behaviour and amends D69. Production stays off until Daniel says go, in writing
(D77, `docs/launch-checklist.md` phase D).

## What changes when it is on

An address that D69 would refuse becomes a *public sign-up*. It still gets a
`202` either way, and is mailed only if all of these hold:

| Check | Setting | Default |
|---|---|---|
| The request carries a parsable `X-Client-IP` and `INTERNAL_API_KEY` is set | — | — |
| Public links from that source in the last hour | `MAIL_PER_SOURCE_HOURLY` | 10 |
| All mail in the last day is below the cap minus the member reserve | `MAIL_DAILY_CAP` − `MAIL_DAILY_MEMBER_RESERVE` | 90 − 30 |
| The D69 per-recipient caps | `MAIL_PER_RECIPIENT_HOURLY` / `_DAILY` | 5 / 10 |

A source is an HMAC of the client IP keyed by `INTERNAL_API_KEY` (IPv4, or the
IPv6 /64), stored on `mail_sends.source_hash` and pruned with the rest of
`mail_sends` after two days (D73). The raw IP is never stored. Pilot traffic
(allowlist, members, invitees, partner invites) has no source and can still
spend the whole daily cap, including the reserve. While the switch is on, mail
budget accounting is serialized with a Postgres advisory lock that is released
before any mail is delivered.

The web always relays Railway's `X-Real-IP` as `X-Client-IP` on a magic-link
request, as it does for guest writes (D72). It needs no variable of its own.

## Before switching on

1. **The edge IP header is trustworthy.** Railway must overwrite `X-Real-IP`.
   Check it without opening sign-up: hold a gift twice on a test list from the
   same machine, sending a different forged `X-Real-IP` each time, then compare
   the two newest `guest_writes.ip_hash` values. They must be equal. If they
   differ, a client can mint a new source per request; do not switch on.
2. **The provider has quota headroom.** `MAIL_DAILY_CAP` must stay below the
   Brevo plan's daily limit with room to spare (D68, D69). Raise the cap only
   with the plan.
3. **The sender is authenticated.** Mail to strangers is filtered harder than
   mail to friends. The sending domain should pass SPF, DKIM and DMARC in Brevo,
   not only a verified single sender; send a test link to Gmail and Outlook
   addresses outside the allowlist on a staging copy and check it lands in the
   inbox.
4. **The release is deployed.** Migration `c5e7a9b1d3f6` (applied when `api`
   starts) and the web build that relays `X-Real-IP` must both be live.
5. **`SIGNUP_ALLOWLIST` is still set.** Preflight refuses production without it
   in either mode, because it is the rollback.

## Switching on

On `api` → **Variables**, set `PUBLIC_SIGNUP_ENABLED=true`. Adjust
`MAIL_PER_SOURCE_HOURLY` or `MAIL_DAILY_MEMBER_RESERVE` in the same change if
needed. Railway redeploys the current image; preflight refuses to start if a cap
is not positive or the reserve is not below `MAIL_DAILY_CAP`. Do not
`railway up` from a working tree (D74).

Then ask for a link with an address outside the allowlist and confirm it
arrives.

## What to watch

- **API logs** (JSON lines, no addresses):
  - `magic link suppressed: no client source` — steady counts mean the edge
    header is not arriving. Every public sign-up is being refused.
  - `magic link suppressed: rate limited` — a source or the public share is
    spent. A sustained climb means abuse or a cap set too low.
- **The daily budget**, against `MAIL_DAILY_CAP`:

  ```sql
  SELECT source_hash IS NOT NULL AS public, count(*)
  FROM mail_sends WHERE created_at > now() - interval '1 day' GROUP BY 1;
  ```

- **Heavy sources** in the last hour; one source near `MAIL_PER_SOURCE_HOURLY`
  all day is a script:

  ```sql
  SELECT source_hash, count(*) FROM mail_sends
  WHERE source_hash IS NOT NULL AND created_at > now() - interval '1 hour'
  GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
  ```

- **Brevo**: daily sends against the plan, bounces, and spam complaints.
- **Sentry**: errors from `/api/v1/auth/magic-link`.

## Rollback

On `api` → **Variables**, set `PUBLIC_SIGNUP_ENABLED=false` (or delete it).
After the redeploy:

- Unknown addresses get a `202` and nothing else again, as in D69.
- Public links already mailed but not yet followed stop working
  (`link_invalid`).
- Anyone who already signed in is a member and keeps their list, so their
  sign-in keeps working.

No data change is needed. The migration is additive and can stay in place.
