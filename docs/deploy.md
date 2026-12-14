# Running production on Railway

The pilot is one Railway project, `il-wishlist-registry`, with one environment,
`production` (D67). This file is how it is put together and what to do when
something has to change. It names variables, never their values.

The rule that matters most is at the bottom: never `railway up`.

## Services

| Service | What it does | Reachable at |
|---|---|---|
| `Postgres` | The only database. Template image `postgres-ssl:18`, one 500 MB volume at `/var/lib/postgresql/data` | `postgres.railway.internal:5432`, private only |
| `api` | FastAPI. Migrates on boot, then serves the web app | `api.railway.internal:8000`, private only, no public domain (D67) |
| `web` | Next.js standalone server. The only public service | `https://web-production-7810adb6.up.railway.app` |
| `catalog-sync` | Weekly cron. One full reconcile of the four store catalogs (D62), then exits | nothing, it serves no traffic |

All four run in `iad` (US East, Virginia), one replica each.

## Build and run settings

| | `api` | `web` | `catalog-sync` |
|---|---|---|---|
| Source | GitHub `daniel1mor3055/il-wishlist-registry`, `main` | same | same |
| Root directory | `/services/api` | repo root | `/services/api` |
| Dockerfile | `Dockerfile` (stage `prod`, the last one) | `apps/web/Dockerfile` | `Dockerfile` (stage `prod`) |
| Start command | image `CMD`: `python -m app.preflight`, `alembic upgrade head`, `uvicorn` on `::` | image `CMD`: `node apps/web/server.js` | `python -m app.sync --once` |
| Schedule | always on | always on | cron `0 3 * * 0`, Sunday 03:00 UTC (05:00 or 06:00 in Israel) |
| Restart policy | on failure, 10 retries | on failure, 10 retries | never: a cron job exits |
| Healthcheck | `/health` | none yet, see follow-ups | none |
| Watch paths | `/services/api/**` | `/apps/web/**`, `/package.json`, `/package-lock.json` | `/services/api/**` |

The Dockerfile is picked by the `RAILWAY_DOCKERFILE_PATH` variable on each
service, so a GitHub build and a dashboard redeploy build the same thing. The
`web` image builds from the repo root because it needs the root
`package-lock.json`.

`api` binds `::` because Railway's private network is IPv6.

## Variables

Values live in Railway only. A reference variable (`${{Service.VAR}}`) is
resolved by Railway at deploy time; everything else is a literal set by hand.

**`api`**

| Name | Where the value comes from |
|---|---|
| `APP_ENV` | `production`. Turns on the D70 boot checks and hides `/docs` |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
| `INTERNAL_API_KEY` | Secret, at least 32 characters. Must equal `web`'s (D70) |
| `WEB_BASE_URL` | The public `https://` web URL. Magic links point here |
| `MAIL_TRANSPORT` | `brevo` (D68) |
| `BREVO_API_KEY` | Secret, from the Brevo account |
| `MAIL_FROM` | The verified Brevo single sender, bare address |
| `MAIL_FROM_NAME` | Display name for that sender |
| `SIGNUP_ALLOWLIST` | Comma-separated pilot emails (D69) |
| `PORT` | `8000`. `web`'s `API_INTERNAL_URL` depends on it |
| `SENTRY_DSN` | Optional. The Sentry project DSN; unset means no error reporting |
| `RAILWAY_DOCKERFILE_PATH` | `Dockerfile` |

If any D70 check fails, `python -m app.preflight` prints which and the deploy
fails before migrating. The previous deployment keeps serving.

**`web`**

| Name | Where the value comes from |
|---|---|
| `API_INTERNAL_URL` | `http://api.railway.internal:8000` |
| `INTERNAL_API_KEY` | Secret, same value as `api`'s. Server-side only (`apps/web/src/lib/upstream.ts`) |
| `SENTRY_DSN` | Optional, same DSN as `api`'s. Read at runtime by the server only; never `NEXT_PUBLIC_` |
| `RAILWAY_DOCKERFILE_PATH` | `apps/web/Dockerfile` |

**`catalog-sync`**

| Name | Where the value comes from |
|---|---|
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
| `APP_ENV` | `production`, so a stray `python -m app.seed` in this container still refuses demo data |
| `SENTRY_DSN` | Optional, same DSN as `api`'s. A failed run is reported before the process exits |
| `RAILWAY_DOCKERFILE_PATH` | `Dockerfile` |

That is all it needs. `python -m app.sync` never imports `app.main`, so the D70
boot checks do not run, and the only settings it reads are `DATABASE_URL` and
`SENTRY_DSN`. Give it no mail key and no internal key. Optional: `CATALOG_SYNC_ENABLED=false` turns
a run into a no-op, and `LOG_LEVEL` defaults to `INFO`.

## How a deploy happens

Push to `main`. GitHub Actions runs `ci` (web static checks, the API suite).
Once its check suites pass, Railway builds every service whose watch paths
the push touched. A docs-only push deploys nothing.

- `api` boots through preflight and `alembic upgrade head`, then has to answer
  `/health` before Railway switches traffic to it.
- `web` switches as soon as the container starts.
- `catalog-sync` only gets a new image. It does not run until the next Sunday,
  or until someone runs it by hand.

> **Not active yet.** The GitHub triggers need the Railway GitHub app, which is
> not connected to the Railway account. Until it is, a push to `main` deploys
> nothing. See "Connecting GitHub" below.

To deploy by hand, redeploy from the dashboard, or deploy a `main` commit by
SHA through the GraphQL API (`serviceInstanceDeployV2`). Never upload from a
laptop.

## First load of a fresh environment

The schema comes from the `api` boot. Catalog data does not: load the
committed snapshot once, then bring it up to date.

```bash
railway ssh -s api -e production -- python -m app.seed --catalog-only
```

Then run `catalog-sync` once (below). `--catalog-only` is required: in
production the seed refuses to write demo registries (D70). Never run the
plain seed against production.

## Running a sync now

```bash
railway cron run -s catalog-sync -e production --yes
railway cron list -s catalog-sync -e production     # status and duration of recent runs
```

`cron run` redeploys the current commit and then executes it. A healthy run
takes about two and a half minutes for all four stores.

A store that keeps answering `429` gives up. That chain records an error in
`catalog_sync_runs`; products already fetched stay, and nothing is marked
removed. The other chains still sync. Rerun later with `railway cron run`.

From a shell instead, in the `api` container (the session has to stay open
for the whole run, so prefer `cron run`):

```bash
railway ssh -s api -e production -- python -m app.sync --once
```

Two runs at once are safe: the second finds the advisory lock held and exits.
Each run writes one `catalog_sync_runs` row per chain, with
`fetched`/`created`/`updated`/`removed`/`prices_applied` and `error` (null on
success). The store counts are not in the log, only in that table.

## Adding a pilot email

`api` → **Variables** → `SIGNUP_ALLOWLIST`, append the address after a comma,
then **Deploy** the staged change. The API reads the list at boot, so the
address works only once the new deployment is live. Asking for a magic link
answers `202` either way (D69), so a missing address looks like lost mail.

## Rollback

`api` or `web` → **Deployments** → a previous successful deployment →
**Redeploy**. That runs the old image again.

Migrations only go forward. Rolling `api` back does not undo a migration that
the newer deployment already ran, so the old code has to work against the new
schema. Additive migrations are fine; check any migration that drops or
renames before relying on a rollback across it.

## Logs

Dashboard: service → **Deployments** → a deployment → **Deploy Logs** or
**Build Logs**. From the CLI:

```bash
railway logs -s api -e production -n 200            # latest deployment's runtime log
railway logs -s catalog-sync -e production -d -n 200
railway logs -s web -e production -b -n 200         # build log
```

## Healthchecks

`api` checks `GET /health`. It is the one path the internal key does not cover
(D70), so Railway's checker gets a `200` without the key. It applies from the
next `api` deploy.

`web` has none yet. Follow-up: once the `/healthz` route is on `main`, set
`web` → **Settings** → **Healthcheck Path** to `/healthz`.

## Backups and restore

Volume backups are not on. Railway allows backups and backup schedules only
for Pro workspaces, and this one is on Hobby (project still on trial). Once on
Pro: `Postgres` → **Backups** → schedule daily and weekly; restore from the
same tab.

Until then, take a dump by hand. This only reads:

```bash
railway ssh -s Postgres -e production -- 'pg_dump -U "$PGUSER" -d "$PGDATABASE" --no-owner' > registry-$(date +%F).sql
```

To restore, load the file with `psql` into a fresh Postgres service, then
point `api` and `catalog-sync`'s `DATABASE_URL` at it.

## Region

Everything is in `iad`. The EU option is EU West, Amsterdam
(`europe-west4-drams3a`). Moving `api`, `web` and `catalog-sync` is a setting
and a redeploy. Moving `Postgres` migrates its volume to the new region, and
the database is down while it copies. Move all four together, or every request
pays a transatlantic hop on the private network.

## Connecting GitHub

Once only, by the account owner:

1. Railway → avatar → **Account Settings** → connect GitHub as
   `daniel1mor3055`.
2. Install the Railway GitHub app on `daniel1mor3055`, with access to
   `il-wishlist-registry`.
3. For each of `api`, `web` and `catalog-sync`: **Settings** → **Source** →
   connect `daniel1mor3055/il-wishlist-registry`, branch `main`, and turn on
   **Wait for CI**. Leave the root directory as in the table above
   (`/services/api`, repo root, `/services/api`).

Check it worked: the next push to `main` shows "Waiting for CI" on the
changed services, then builds.

## Never `railway up`

`railway up` uploads the local working tree, uncommitted changes included,
and deploys it. Production then runs code that CI never saw and that is in no
commit. Deploy only from `main`: a push, or a redeploy in the dashboard.

Also never:

- run `python -m app.seed` without `--catalog-only` against production;
- give `catalog-sync` the mail or internal keys;
- add a public domain to `api` (D67).
