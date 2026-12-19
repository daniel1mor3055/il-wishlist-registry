# Launch checklist

The release gate for a production deploy, and separately for opening
registration. Work top to bottom. Every line is yes or no; a line that cannot
be checked is **blocked**, not passed, and stops the phase.

Record each pass with the date and commit SHA only. No secrets, email
addresses, slugs, tokens or screenshots with personal data in the record.

The pilot gate (D69) stays on through phases A to C. Only phase D opens
registration, and only on Daniel's explicit go. Daniel deploys; downtime is
acceptable while there are no real users. Nothing here is a purchase or a plan
change without his approval.

## A. Candidate

- [ ] One commit on `main` has `web`, `api`, `images`, `audit` and `e2e` green
      in the same `ci` run.
- [ ] That commit is what Railway will deploy: the head of `main`, or deployed
      by that SHA ([deploy.md](deploy.md), "How a deploy happens").
- [ ] `api`, `web` and `catalog-sync` take their source from GitHub `main`
      with **Wait for CI** on ([deploy.md](deploy.md), "Connecting GitHub").
      Until that is connected, a deploy by SHA from `main` is the only
      alternative. Never `railway up`.
- [ ] The previous green deployment of `api`, `web` and `catalog-sync` is
      identified in Railway as the rollback target.
- [ ] Every migration between production's `alembic_version` and the
      candidate's head is listed under [Rollback](#rollback) and classified.

## B. Pre-deploy

- [ ] An encrypted backup was taken today, after the last production change
      that matters and before this deploy ([deploy.md](deploy.md), "Taking a
      backup").
- [ ] The missed-backup check prints `fresh`.
- [ ] That backup passed a restore rehearsal: same `alembic_version`, matching
      per-table counts, no rows printed.
- [ ] Daniel confirmed the plan, trial status and spend limit in Railway, and
      that CPU, memory and the 500 MB `Postgres` volume have headroom.
- [ ] Brevo's daily sending quota covers `MAIL_DAILY_CAP` plus the smoke run.
- [ ] A message from `MAIL_FROM` arrives with SPF, DKIM and DMARC passing in
      its `Authentication-Results` header.
- [ ] Region decided: stay in `iad`, or move all four services to EU West
      together after the backup ([deploy.md](deploy.md), "Region").
- [ ] Variables present, checked by name only:
      - `api`: `APP_ENV`, `DATABASE_URL`, `INTERNAL_API_KEY`, `WEB_BASE_URL`,
        `MAIL_TRANSPORT`, `BREVO_API_KEY`, `MAIL_FROM`, `MAIL_FROM_NAME`,
        `SIGNUP_ALLOWLIST`, `PORT`, `RAILWAY_DOCKERFILE_PATH`, and the
        telemetry variables in [ops/grafana/README.md](../ops/grafana/README.md).
      - `web`: `API_INTERNAL_URL`, `INTERNAL_API_KEY`,
        `RAILWAY_DOCKERFILE_PATH`, and the same telemetry variables.
      - `catalog-sync`: `DATABASE_URL`, `APP_ENV`, `RAILWAY_DOCKERFILE_PATH`.
        No mail key and no internal key.
      - `PUBLIC_SIGNUP_ENABLED` unset or `false` on `api`, the only service
        that reads it (D77).
- [ ] Healthchecks: `api` → `/health` and `web` → `/healthz` in Railway; an
      external uptime check on `web` `/readyz`.

## C. Post-deploy smoke

Two roles on a phone viewport, each in its own browser profile: a couple
signed in with an allowlisted address, and a guest with no session. Use
synthetic names and a list titled `[TEST]`. One person on the shared test
inbox at a time.

**Couple**

- [ ] Sign-in mail arrives; the link opens the continue page and only
      **continue** signs in (D71).
- [ ] Create the list, add a catalog item and a group gift.
- [ ] Set a Bit handle and a shipping address, then publish.

**Guest**

- [ ] Hold an item, release it, hold it again and report it purchased.
- [ ] Contribute to the group gift. The payment handle and the address appear
      only on tap.
- [ ] Leave a blessing.

**Couple**

- [ ] The tracker shows the purchase and the contribution. A correction from
      purchased to released moves the counter (D53).
- [ ] A partner invite reaches the partner's inbox and accepting it joins the
      list (D65).

**Gates and edge**

- [ ] A sign-in request for an address not on the allowlist answers the same
      as an allowlisted one, and no mail arrives or shows in Brevo's log (D69).
- [ ] One sign-in request past the per-recipient hourly cap (5 by default)
      sends nothing; one blessing past the guest hourly cap (5 by default)
      shows the rate-limited message (D69, D72).
- [ ] `http://` redirects to `https://`. Responses carry
      `Strict-Transport-Security`, `X-Content-Type-Options`,
      `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy` and the CSP.
- [ ] The `sess` and `gst_{slug}` cookies are `HttpOnly`, `Secure` and
      `SameSite=Lax`. `api` has no public domain.

**Operations**

- [ ] This deployment's telemetry is visible on the dashboard, heartbeat
      included ([ops/grafana/README.md](../ops/grafana/README.md)).
- [ ] A `[TEST]` alert arrives by email, then its resolved mail arrives.
- [ ] The next `catalog-sync` run, weekly or `railway cron run`, leaves one
      `catalog_sync_runs` row per chain with `error` null for all four stores.

**Cleanup**

- [ ] On the `[TEST]` list: clear the payment handle, address and story,
      remove the partner, close the list, sign out both roles.
- [ ] Addresses added to `SIGNUP_ALLOWLIST` only for the smoke are removed and
      the change is deployed.

## D. Opening registration

- [ ] Daniel says go, in writing, after A to C passed on the deployed commit.
- [ ] The privacy notice and terms are approved by Daniel and Israeli counsel
      ([privacy-review.md](privacy-review.md)), and the launch gate in
      [privacy-operations.md](privacy-operations.md) is resolved.
- [ ] Mail quota re-checked for public sign-up volume.
- [ ] Turned on as described in [public-registration.md](public-registration.md)
      (D77).
- [ ] A new address signs up and an existing member still signs in.
- [ ] Capacity, mail budget and errors watched on the dashboard for the first
      day.

**Back to the allowlist:** set `PUBLIC_SIGNUP_ENABLED` to `false` on `api` and
deploy ([public-registration.md](public-registration.md)). Unspent
public sign-up links stop working; couples who already signed up keep access.

## Rollback

`api`, `web` or `catalog-sync` → **Deployments** → the previous green
deployment → **Redeploy** ([deploy.md](deploy.md), "Rollback").

Migrations only go forward, and `alembic downgrade` never runs against
production. A rollback runs old code on the new schema, so it is safe only
across additive migrations. Rolling back past a non-additive one needs a
restore of a backup taken before it, with the replay in
[deploy.md](deploy.md), "Restoring for real".

| Revision | Change | Rollback across it |
|---|---|---|
| `c5e7a9b1d3f6` public sign-up | Adds nullable `mail_sends.source_hash`, its index, and `login_tokens.public_signup` defaulting to false | Additive. Old code ignores the flag, so turn public sign-up off first and wait 20 minutes for open links to expire |
| `b4d6f8a0c2e4` guest writes | New `guest_writes` table | Additive. Old code just stops capping by IP |
| `a9c1e3b5d7f2` catalog image optional | `catalog_items.image_url` becomes nullable | Treat as non-additive once sync has stored a product without an image: older code was written for a non-null column |
| `3c9e5a7b1d24` mail sends | New `mail_sends` table | Additive. Old code just stops counting sends |
