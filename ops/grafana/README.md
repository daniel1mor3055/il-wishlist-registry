# Monitoring: Grafana dashboard and email alerts

One dashboard, eight alert rules, one email contact point and one notification template, all
generated from `render.py` (Python stdlib, no network). The same output works on Grafana Cloud
(free tier, EU stack) and on the local OSS Grafana in `rehearsal/`.

| File                           | What it is                                                                          |
| ------------------------------ | ----------------------------------------------------------------------------------- |
| `render.py`                    | Generator. `cloud` writes HTTP API request bodies; `local` writes file provisioning |
| `test_render.py`               | Generator unit tests (`cd ops/grafana && python3 -m unittest`)                      |
| `rehearsal/docker-compose.yml` | Throwaway Grafana + Prometheus + Loki + OTLP collector                              |
| `rehearsal/inject.py`          | Synthetic incidents in the app's OTLP shapes, local endpoint only                   |
| `build/`                       | Rendered output, git-ignored. Cloud output contains the recipient address           |

Rules live in their own folder and route straight to their own contact point through
`notification_settings` (simplified routing). Nothing here reads or writes the notification
policy tree, and no step below may call `/api/v1/provisioning/policies`.

## Telemetry variables

Set both on `api` and on `web`. With either unset, telemetry is off and the app behaves the same.

| Variable                      | Value                                                                                                                     |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `REGISTRY_OTLP_ENDPOINT`      | The stack's OTLP gateway, ending in `/otlp`, e.g. `https://otlp-gateway-prod-eu-west-2.grafana.net/otlp`                  |
| `REGISTRY_OTLP_AUTHORIZATION` | `Basic <base64(instanceId:token)>`. The token comes from a Cloud access policy with only `metrics:write` and `logs:write` |

The ingestion token is write-only. The token used to push dashboards and rules is a separate
Grafana service account token (below). Neither belongs in chat, tickets or this repo.

## What the queries assume

Prometheus names after OTLP translation. Every series carries `environment` and `worker` (one per
API process): rates are summed across workers, snapshot gauges take the max.

| Metric                                            | Labels                                                                                                       | Meaning                                                        |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------- |
| `registry_requests_total`                         | `operation` = guest_write, auth, catalog, owner, guest_read, other; `status_class` = 2xx, 3xx, 4xx, 5xx, 429 | Counter                                                        |
| `registry_request_duration_seconds_bucket`        | `operation`, `le`                                                                                            | Histogram                                                      |
| `registry_mail_total`                             | `kind` = login, invite; `outcome` = accepted, failed                                                         | Provider submissions                                           |
| `registry_mail_budget_ratio`                      |                                                                                                              | Rolling 24h sends / `MAIL_DAILY_CAP`; absent when the cap is 0 |
| `registry_heartbeat`                              |                                                                                                              | 1, exported every 60s whatever the traffic                     |
| `registry_snapshot_ok`                            |                                                                                                              | 1 when the worker's DB snapshot succeeded                      |
| `registry_catalog_last_success_timestamp_seconds` | `chain`                                                                                                      | 0 = never                                                      |
| `registry_catalog_last_run_failed`                | `chain`                                                                                                      | 1 when the latest finished run failed                          |
| `probe_success`                                   | `job`, `instance`, `probe`                                                                                   | Synthetic Monitoring, job `registry-<env>-readyz`              |

Loki events: the body is only a code. `registry-api` sends `guest_write_failed`,
`api_request_failed`, `mail_failed` with structured metadata `environment`, `operation`,
`status_class`, `kind`, `outcome`. `registry-web` sends `web_request_error`,
`guest_upstream_unavailable`, `readiness_failed` with `deployment_environment_name`.

Error, guest-write and mail alerts count these events instead of using counter rates: every 5xx
and every failed mail emits exactly one event, so the first failure on a quiet day is seen, while
`increase()` misses the first increment of a counter series that did not exist before.

## Alerts

| Alert                        | Fires when                                                      | Severity |
| ---------------------------- | --------------------------------------------------------------- | -------- |
| API heartbeat missing        | no worker heartbeat for 5m, sustained 2m                        | critical |
| Database snapshot failing    | every worker's snapshot failed for 5m                           | critical |
| Repeated server errors       | 3+ API 5xx (not guest writes) or web render errors in 10m       | critical |
| Guest write failures         | 1+ guest write 5xx or web-to-API failure in 10m                 | critical |
| Mail delivery failures       | 1+ failed login or invite submission in 15m, per kind           | critical |
| Mail budget high             | budget ratio at 80%+ for 5m                                     | warning  |
| Catalog sync failed or stale | per store: latest run failed, or no success for 8 days, for 15m | warning  |
| Public readiness down        | under 50% of probes pass `/readyz` over 5m, for 2m              | critical |

4xx and 429 never feed an alert. Zero traffic does not alert: event counts are 0, the
heartbeat keeps coming, and missing budget or catalog series (cap off, snapshot down) resolve
instead of firing; heartbeat and snapshot cover those gaps. A query error becomes a
`DatasourceError` email for that rule.

Budget and catalog read each worker's latest snapshot over the last 3m (three 60s exports) and
take the max. A worker that stopped reporting (deploy, restart, crash) keeps its last value in
that window, so a recovered store or budget resolves within about 3m plus one group interval.
The `for` period only delays firing; recovery has no pending period.

Notifications are grouped by alert name, so four stale stores are one email. Production timing:
group wait 30s, group interval 5m, repeat every 4h while firing, resolved mail on. Every email
has `[FIRING]` or `[RESOLVED]`, severity, environment and alert name in the subject, and in the
body the affected area, evidence with its window, impact, first action, runbook and dashboard
links. First actions name full URLs (the public `/readyz` from `--site-url`, `docs/deploy.md` on
GitHub). Evidence numbers are rounded: counts and percentages are whole numbers, catalog ages are
hours or days, and a store that never synced reads "never". Only counts and states, never user data.

A new contact point reaches the running Alertmanager on its next config poll (up to 1m). A rule
that fires before then goes to the default notification policy, which mails Grafana's default
contact point with Grafana's own subject (`[FIRING:1] <alert> <folder> (...)`), possibly to
another recipient. So rule groups are pushed at least 70s after their contact point
(`wait_before_seconds` in the manifests), and the `TEST` rule waits 2m before firing.

## Playbooks

### API heartbeat missing

No API worker has exported anything for 5 minutes. Either the API is down or telemetry is broken,
and while it lasts every other alert is blind.

1. Open the public `/readyz` (the email names the full URL). A 503 means the API or the database
   is down: go to the `api` service in Railway (latest deploy, crash loop, memory).
2. If `/readyz` is 200, the app is up and only telemetry is missing. Search the `api` logs for
   `otlp telemetry disabled: endpoint or authorization rejected` (a malformed `REGISTRY_OTLP_*`
   value) or `otlp telemetry failed to start`. Check that both `REGISTRY_OTLP_*` variables are set
   on `api`, the ingestion token is not revoked, and the stack's ingestion usage is not over its
   limit.
3. Resolves on its own once heartbeats arrive.

### Database snapshot failing

Every worker failed its once-a-minute SQL snapshot for 5 minutes. Postgres is unreachable or slow
from the API.

1. Check the Postgres service in Railway: status, disk, connection count.
2. Check `api` logs for database errors. A migration in progress shows the same symptom.
3. Restart `api` only once Postgres answers; a restart does not fix the database.

### Repeated server errors

Three or more API 5xx outside guest writes, or web server render errors, within 10 minutes.

1. Open the dashboard's 5xx-by-operation panel and the event log panel to see which operation.
2. Compare with the latest deploy. If it started right after one, roll back per `docs/deploy.md`.
3. Otherwise follow the operation: `auth` → mail provider and sessions; `catalog` → search;
   `owner` → editor flows.

### Guest write failures

A guest hold, report, contribution or blessing failed with a server error, or the web could not
reach the API. Fires on the first one because each failure is a gift action that was not recorded.

1. Check the `api` service and Postgres. Most causes are the same as the two alerts above.
2. Check the guest writes panel for a pattern (one registry, all registries).
3. Do not replay guest writes by hand. The guest's retry carries the same idempotency key (D32).

### Mail delivery failures

Brevo rejected or failed a sign-in or invite submission. The requester still got 202 (D69), so
nobody on the site sees the failure.

1. Check Brevo's status page, the `BREVO_API_KEY`, and the sender domain's SPF/DKIM state.
2. Check Brevo's daily quota against the mail panel.
3. Confirm recovery with a `[TEST]` sign-in to an authorized inbox, not from a provider 2xx.

### Mail budget high

Rolling 24h sends reached 80% of `MAIL_DAILY_CAP`. At 100% the API stops sending sign-in and
invite mail until the window rolls.

1. Look for a spike in the mail panel: one kind, one time window.
2. Compare with Brevo's real quota and the expected traffic.
3. Raise `MAIL_DAILY_CAP` only with headroom confirmed at the provider, never on speculation.

### Catalog sync failed or stale

A store's latest weekly run failed, or it has had no successful run for 8 days (or ever). Prices
and new products from that store go stale; list items are untouched (D62).

1. Check the `catalog-sync` cron's last run in Railway for that store.
2. If the retailer blocked or changed its site, respect its backoff. One approved one-off sync at
   most (`docs/deploy.md`).
3. "Never recorded" right after a fresh deploy means no run has finished yet.

### Public readiness down

Fewer than half of the Synthetic Monitoring probes got a 200 from `/readyz` over 5 minutes. Also
fires when there are no probe results at all, so a deleted or paused check does not go silent.

1. Open the public `/readyz` yourself (the email names the full URL). 503 means web cannot reach
   the API or the database; follow the two alerts above.
2. If it loads but the probes fail, check TLS, the Railway domain and the check settings below.

### TEST delivery rehearsal

DEV/TEST only, never a production signal. A synthetic rule (severity `test`) that fires on purpose
to prove that firing and resolved mail arrive and read well. Every subject starts with
`[TEST] <marker>`, and it goes to its own contact point. Nothing needs fixing when it fires.

1. Confirm the firing and the resolved mail both carry this run's marker and the registry subject,
   not Grafana's `[FIRING:1] ...` default.
2. Local (`render.py local`): it is part of the throwaway stack and resolves on its own
   `--test-minutes` after Grafana starts. Clean up per the local rehearsal section below (export
   the mail first, then delete only those IDs and `down -v`).
3. Cloud (`render.py cloud --test`): run the `cleanup` steps of
   `build/cloud-production/api-test/manifest.json`, rule first, then the `-test` contact point. If
   forgotten, the rule stays resolved after `true_until`, but delete it anyway.

## Synthetic Monitoring check

Create in Grafana Cloud → Testing & synthetics → Synthetics → Add check → HTTP:

| Setting                           | Value                                                                                     |
| --------------------------------- | ----------------------------------------------------------------------------------------- |
| Job name                          | `registry-production-readyz` (the rule filters on this)                                   |
| Target                            | `https://web-production-7810adb6.up.railway.app/readyz` (`--site-url` plus `/readyz`)     |
| Method                            | GET, no body, no headers, no auth                                                         |
| Frequency                         | 120s                                                                                      |
| Timeout                           | 10s                                                                                       |
| Probe locations                   | 3 European public probes, e.g. Frankfurt, London, Paris                                   |
| Valid status codes                | 200 only                                                                                  |
| Follow redirects                  | off                                                                                       |
| Fail if not SSL                   | on                                                                                        |
| Fail if body does not match regex | `"ok":true`                                                                               |
| Alert sensitivity                 | None. The rule above alerts; Synthetic Monitoring's own rules would use the global policy |
| Metrics                           | basic (`probe_success` is included)                                                       |

3 probes every 2 minutes is about 67,000 executions a month; confirm the free tier's allowance on
the stack's usage page before adding probes or shortening the frequency.

## Push to Grafana Cloud

Composer runs this; Daniel creates the stack and the tokens.

1. Service account token for these resources only: role None plus the fixed roles for alert
   rules, contact points, notification templates, folder creation, dashboard creation, and data
   source read/query. If the free tier offers no fixed roles, use Editor and revoke the token
   after the push. Keep it in a local file, never in chat:
   `export GRAFANA_URL=https://<stack>.grafana.net GRAFANA_TOKEN="$(cat ~/.config/registry/grafana-token)"`.
2. Find the data source UIDs: `curl -s -H "Authorization: Bearer $GRAFANA_TOKEN" "$GRAFANA_URL/api/datasources" | python3 -c 'import json,sys; [print(d["uid"], d["type"], d["name"]) for d in json.load(sys.stdin)]'`
   (on Cloud usually `grafanacloud-prom` and `grafanacloud-logs`), or the Grafana MCP's data source
   list tool.
3. Render, with the recipient from the environment only. `--site-url` (or `REGISTRY_SITE_URL`) is
   the public web root the Synthetic Monitoring check probes; first actions link its `/readyz`:
   ```bash
   REGISTRY_ALERT_EMAIL=... python3 ops/grafana/render.py cloud \
     --prom-uid grafanacloud-prom --loki-uid grafanacloud-logs --grafana-url "$GRAFANA_URL" \
     --site-url https://web-production-7810adb6.up.railway.app
   ```
4. Apply `build/cloud-production/api/manifest.json` in order. Each step is a method, a path and a
   body file; a step with `wait_before_seconds` waits that long after the previous one (see
   Alerts):
   ```bash
   cd ops/grafana/build/cloud-production/api
   h=(-H "Authorization: Bearer $GRAFANA_TOKEN" -H "Content-Type: application/json")
   curl -sf "${h[@]}" -X POST "$GRAFANA_URL/api/folders" -d @01-folder.json   # 409/412: already there
   curl -sf "${h[@]}" -X PUT  "$GRAFANA_URL/api/v1/provisioning/templates/registry-email" -d @02-template.json
   curl -sf "${h[@]}" -X POST "$GRAFANA_URL/api/v1/provisioning/contact-points" -d @03-contact-point.json \
     || curl -sf "${h[@]}" -X PUT "$GRAFANA_URL/api/v1/provisioning/contact-points/registry-production-email" -d @03-contact-point.json
   sleep 70   # the contact point must reach Alertmanager before any rule can fire
   curl -sf "${h[@]}" -X PUT  "$GRAFANA_URL/api/v1/provisioning/folder/registry-production-alerts/rule-groups/registry-production" -d @04-rule-group.json
   curl -sf "${h[@]}" -X POST "$GRAFANA_URL/api/dashboards/db" -d @05-dashboard.json
   ```
   With the Grafana MCP, use its folder, dashboard and alert-rule tools with the same bodies, and
   the HTTP calls above for whatever it does not cover (templates, contact points). Re-running is
   safe: every call targets a fixed UID or name.
5. Delivery test on the real channel: render with `--test` (prints a marker such as
   `rt3f9a1c2b7d`, and on stderr the time to apply by). Apply
   `build/cloud-production/api-test/manifest.json` `apply` steps by its `apply_by` (same 70s wait
   before the rule group), wait for the firing mail about 2m later, then the resolved mail after
   `true_until` (render time plus `--test-minutes`, default 10, minimum 5). Both subjects must start with `[TEST] <marker>
[FIRING]` / `[RESOLVED]`; a `[FIRING:1] TEST delivery rehearsal ...` subject means the rule beat
   the contact point to Alertmanager. Then run the `cleanup` steps (rule first, then contact
   point). The test rule expires on its own if cleanup is forgotten.
6. Readback: `GET /api/v1/provisioning/alert-rules/registry-production-heartbeat` and
   `GET /api/dashboards/uid/registry-production` return what was pushed.

## Local rehearsal (A2 loop)

Throwaway stack on this machine; all mail lands in the repo's Mailpit. This is the one way to
run it:

```bash
docker compose up -d mailpit                         # repo root: SMTP 1025, UI/API 8025
python3 ops/grafana/render.py local --time-scale 5   # prints this run's marker; writes build/local/marker.txt and time-scale.txt
docker compose -f ops/grafana/rehearsal/docker-compose.yml up -d
python3 ops/grafana/rehearsal/inject.py suite --detach   # prints its pid; all 12 scenarios at the render's scale
tail -f /tmp/registry-rehearsal-inject.log
```

To repeat some scenarios, the same command with `--only catalog-stale,readyz-down` (suite order).
Stop a run with `kill <pid>`; it logs `stopped by SIGTERM`.

### Time scale

`render.py local --time-scale N` (1 to 10, default 1) runs the same alert logic N times faster.
In the local render only, it divides every rule's lookback window and pending period, the TEST
rule's window and pending period, and the group wait, group interval and repeat interval. The
evidence text states the scaled windows (`in the last 2m` at x5), and every local mail ends with
`Rehearsal time scale: xN` under the marker. Thresholds and counts stay the same, and so do the
8-day staleness and the never-synced store: those are timestamps the injector writes, not waits.
`render.py cloud` has no such option.

| Rule timing                        | x1            | x5             |
| ---------------------------------- | ------------- | -------------- |
| Heartbeat window / pending         | 5m / 2m       | 1m / 30s       |
| Snapshot window / pending          | 2m / 5m       | 30s / 1m       |
| Server errors, guest writes window | 10m           | 2m             |
| Mail failures window               | 15m           | 3m             |
| Budget, catalog window             | 3m            | 36s            |
| Budget / catalog pending           | 5m / 15m      | 1m / 3m        |
| Readiness window / pending         | 5m / 2m       | 1m / 30s       |
| TEST pending / true for            | 2m / 5m       | 30s / 90s      |
| Evaluation interval                | 10s           | 10s            |
| Group wait / interval / repeat     | 10s / 1m / 1h | 5s / 12s / 12m |

Floors keep a high scale working. Evaluation stays every 10s (Grafana's minimum, and the rule
interval must be a multiple of it). Pending periods round up to whole 10s evaluations and stay at
least 20s; the TEST rule's stays at least 30s, past the local 10s Alertmanager config poll, and it
stays true at least 60s after that. Windows stay at least 30s, ten of the injector's shortest
ticks. Group wait stays at least 5s and group interval at least 10s.

The render writes N to `build/local/time-scale.txt`. `inject.py` reads it, divides the scenario
table, every minute option and its 15s tick (at least 3s) by it, and refuses a `--time-scale` that
differs. Evaluation does not speed up, so scaled faults, tails and gap maxima get 30s more (three
evaluations); each fault still outlasts its pending period by at least the x1 margin divided by N.
Prometheus scrapes every 5s and the collector flushes every 1s, short enough for any scale.

A full suite takes about 3 to 3.5 hours at x1 and about 45 minutes at x5. Validate timing
fidelity at x1 once, after changing a rule's window or pending period and before quoting fire and
resolve times for production; iterate at x5. Changing the scale is a re-render (rules below).

Rules for a run:

- **One runner at a time.** `inject.py` refuses to start while another injector process is alive
  or holds `/tmp/registry-rehearsal-inject.lock`, and a running suite re-creates the lock file if
  it is deleted. Do not run other harnesses that start their own injectors: a second feed masks
  the first one's fault, and a killed injector's last gauge values linger for the rule's lookback.
- **Never re-render mid-run.** A render writes a new marker into the subject and possibly a new
  time scale, and Grafana only loads them on restart, so mail, `marker.txt` and the injector's
  timing stop matching. Render before `up`, or between runs followed by
  `docker compose -f ops/grafana/rehearsal/docker-compose.yml restart grafana`.
- **Edits to `rehearsal/*.yml|yaml` load only on recreate**
  (`docker compose -f ops/grafana/rehearsal/docker-compose.yml up -d --force-recreate`). That drops
  every series and the rule state history like `down -v`, so only between runs, after the export.
- **Never `down -v` or delete mail until the review is exported** (below). `down -v` drops the
  rule state history and every series; deleted mail is the only evidence of what was sent.
- **Use `--detach`, not `&`.** `--detach` starts the injector in a new session with its output in
  the log. A trailing `&` (or `nohup ... &`) from an agent or tool shell dies with that shell's
  process group when its command ends or times out, and the stack goes silent mid-scenario.

Grafana is at http://localhost:3300 (anonymous admin, local only), Prometheus at :9390, Loki at
:3110, the OTLP collector at `http://localhost:14318/otlp` (same path shape as Cloud). First
actions in local mail link `http://localhost:3000/readyz` (`render.py local --site-url` to change).

The suite runs every scenario in one process, so there is one worker label and the feed never
stops (without one, heartbeat and readiness fire from silence and pollute the run). It runs a
healthy lead-in (3m, then until Grafana shows nothing pending or firing, at most 10m more), then
each scenario with its fault and healthy tail. After each scenario comes a healthy gap that ends
once Grafana shows nothing pending or firing (at most 15m, `--then-healthy-minutes`). These are x1
minutes, divided by the time scale like the progress line's 5 minutes. Every
phase, every Grafana rule state change (`rule 'X': pending -> firing`) and a progress line every
5 minutes (`... 10m in, still feeding; pending or firing: ...`) are appended with UTC timestamps
to `/tmp/registry-rehearsal-inject.log`. Fire and resolve times come from there; mail times come
from Mailpit.

The `local` render adds a DEV-ONLY rule, `TEST delivery rehearsal`. Prometheus scrapes
Grafana's own `/metrics`, and the rule counts from that Grafana process's start, not from the
render: it fires about 2m after Grafana starts and resolves `--test-minutes` (default 5) after it
started, however long `up` took (30s and 90s at x5). Every local subject starts with
`[TEST] <marker>` and every body ends with `Test marker: <marker>` and
`Rehearsal time scale: xN`. A subject starting `[FIRING:1]` or `[RESOLVED]` without the
marker came from Grafana's default contact point (see Alerts) and is a failure.

Grafana wraps our message in its stock email layout: a `*1 firing* alert instance` summary, a
dashed `📁 <folder> › <alert>` header, our text, then a `Sent by Grafana` footer. That is
expected. The contact point's `subject` and `message` settings replace only the subject and the
message block; the layout comes from Grafana's bundled email files (`public/emails/`, the
`[smtp] templates_pattern` setting). Only a self-hosted Grafana can swap those, Grafana Cloud
cannot, so the rehearsal keeps the stock layout that production mail will have. The header
carries only the folder and alert name.

| Scenario                            | Expected at x1                                                              | Default `--fault-minutes` / `--total-minutes` |
| ----------------------------------- | --------------------------------------------------------------------------- | --------------------------------------------- |
| `healthy`, `quiet`, `client-errors` | no mail except the test rule                                                | 4 / 10                                        |
| `heartbeat-missing`                 | API heartbeat missing fires about 7-8m in, resolves about 1m after recovery | 10 / 14                                       |
| `snapshot-failing`                  | Database snapshot failing about 5-6m in                                     | 8 / 12                                        |
| `server-errors`                     | Repeated server errors within about 1m, resolves 10m after recovery         | 3 / 16                                        |
| `guest-write-failure`               | Guest write failures on one event, resolves after 10m                       | 1 / 14                                        |
| `mail-failure`                      | Mail delivery failures (login) on one event, resolves after 15m             | 1 / 19                                        |
| `mail-budget`                       | Mail budget high about 5m in, resolves within about 3m of recovery          | 7 / 12                                        |
| `catalog-failed`                    | Catalog sync failed or stale for shilav about 15m in, resolves within ~3m   | 17 / 22                                       |
| `catalog-stale`                     | one email for motsetsim (9 days) and agalis (never), resolves within ~3m    | 17 / 22                                       |
| `readyz-down`                       | Public readiness down about 5m in, resolves about 3m after recovery         | 7 / 12                                        |

At xN divide every time in this table by N; faults and totals then get 30s more. At x5,
heartbeat-missing fires about 1.5m into a 2.5m fault and catalog-failed about 3m into a 3.9m one.

Export this run's mail for review. Mailpit's search API sometimes answers an empty `messages`
list with a non-zero total, so tooling pages `/api/v1/messages` and filters by subject instead:

```bash
python3 - <<'EOF'
import json, pathlib, urllib.request
api = "http://localhost:8025/api/v1"
marker = pathlib.Path("ops/grafana/build/local/marker.txt").read_text().strip()
out = pathlib.Path("ops/grafana/build/local/mail")
out.mkdir(exist_ok=True)
start, ours = 0, []
while True:
    page = json.load(urllib.request.urlopen(f"{api}/messages?start={start}&limit=100"))["messages"]
    if not page:
        break
    start += len(page)
    for m in page:
        if marker in m["Subject"]:
            ours.append(m)
        elif m["Subject"].startswith(("[FIRING:", "[RESOLVED]")):
            print("DEFAULT SUBJECT (failure):", m["Created"], m["Subject"])
for m in sorted(ours, key=lambda m: m["Created"]):
    text = json.load(urllib.request.urlopen(f"{api}/message/{m['ID']}"))["Text"]
    (out / f"{m['Created'][:19].replace(':', '')}-{m['ID']}.txt").write_text(f"{m['Subject']}\n\n{text}")
    print(m["Created"], m["Subject"])
(out / "ids.json").write_text(json.dumps([m["ID"] for m in ours]))
EOF
cp /tmp/registry-rehearsal-inject.log ops/grafana/build/local/mail/
```

Only after the review, delete exactly those messages, then the stack. An empty ID list would
make Mailpit delete every message, so the snippet refuses it:

```bash
python3 - <<'EOF'
import json, pathlib, urllib.request
ids = json.loads(pathlib.Path("ops/grafana/build/local/mail/ids.json").read_text())
assert ids, "no exported IDs; refusing, an empty list deletes all mail"
urllib.request.urlopen(urllib.request.Request("http://localhost:8025/api/v1/messages", method="DELETE",
    data=json.dumps({"IDs": ids}).encode(), headers={"Content-Type": "application/json"}))
print("deleted", len(ids))
EOF
docker compose -f ops/grafana/rehearsal/docker-compose.yml down -v
```

The real web dev server can also export here (`REGISTRY_OTLP_ENDPOINT=http://localhost:14318/otlp`,
any `Basic` value), but it labels itself `development`, so rehearsal rules ignore it. The API
container cannot: it only accepts plain http for `localhost`, which inside its container is
itself. That is why the injector exists.
