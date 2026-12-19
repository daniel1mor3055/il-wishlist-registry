"""Render the registry's Grafana dashboard, alert rules, email contact point and template.

Writes local files only and never talks to Grafana. Usage is in README.md.
"""

import argparse
import json
import os
import re
import secrets
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
REPO_DOCS = "https://github.com/daniel1mor3055/il-wishlist-registry/blob/main"
RUNBOOK = f"{REPO_DOCS}/ops/grafana/README.md"
DEPLOY_DOC = f"{REPO_DOCS}/docs/deploy.md"
LOCAL_SITE = "http://localhost:3000"
TEMPLATE_NAME = "registry-email"
API_CODES = ("guest_write_failed", "api_request_failed", "mail_failed")
WEB_CODES = ("web_request_error", "guest_upstream_unavailable", "readiness_failed")
EXPR = {"type": "__expr__", "uid": "__expr__"}
STALE_SECONDS = 8 * 86400
# Workers export every 60s; a dead worker's last DB snapshot must not outlive three exports.
SNAPSHOT_MINUTES = 3
SNAPSHOT_WINDOW = f"{SNAPSHOT_MINUTES}m"
# Longer than Alertmanager's config poll, so the first firing cannot reach the default receiver.
TEST_PENDING_MINUTES = 2
# Scrape job in rehearsal/prometheus.yml; the local TEST window counts from Grafana's own start.
GRAFANA_JOB = "grafana-rehearsal"
# Grafana's minimum rule interval; rule group intervals must be multiples of it, so it never scales.
EVAL_SECONDS = 10
MAX_TIME_SCALE = 10
# Ten of inject.py's shortest (3s) ticks, so a scaled window still holds data to count.
WINDOW_FLOOR_SECONDS = 30
PENDING_FLOOR_SECONDS = 2 * EVAL_SECONDS
# The local Alertmanager polls its config every 10s (rehearsal/docker-compose.yml).
TEST_PENDING_FLOOR_SECONDS = 30
TEST_FIRING_FLOOR_SECONDS = 60
# Local group wait, group interval and repeat interval at x1, in seconds, each with its scaled floor.
LOCAL_TIMING = ((10, 5), (60, EVAL_SECONDS), (3600, EVAL_SECONDS))
TIME_SCALE_FILE = "time-scale.txt"

TEMPLATE = """\
{{ define "registry.status" }}{{ if eq .Status "firing" }}FIRING{{ else }}RESOLVED{{ end }}{{ end }}

{{ define "registry.subject" -}}
[{{ template "registry.status" . }}] {{ or .CommonLabels.severity "unknown" }} | {{ or .CommonLabels.environment "unknown" }} | {{ .GroupLabels.alertname }}
{{- with .CommonLabels.rulename }} ({{ . }}){{ end }}
{{- if gt (len .Alerts.Firing) 1 }} | {{ len .Alerts.Firing }} firing{{ end }}
{{- end }}

{{ define "registry.message" -}}
{{ .GroupLabels.alertname }}: {{ template "registry.status" . }}
Environment: {{ or .CommonLabels.environment "unknown" }}
Severity: {{ or .CommonLabels.severity "unknown" }}
{{ range .Alerts.Firing }}
FIRING since {{ .StartsAt.UTC.Format "2006-01-02 15:04 UTC" }}
{{- if eq .Labels.alertname "DatasourceError" "DatasourceNoData" }}
Affected: this rule could not be evaluated, so its condition is unknown.
First action: check the data source under Connections, then the rule's state history.
{{- else }}
Affected: {{ .Annotations.affected }}
Evidence: {{ .Annotations.evidence }}
Impact: {{ .Annotations.impact }}
First action: {{ .Annotations.first_action }}
{{- end }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- range .Alerts.Resolved }}
RESOLVED at {{ .EndsAt.UTC.Format "2006-01-02 15:04 UTC" }}
Affected: {{ .Annotations.affected }}
The condition has cleared. Confirm on the dashboard that the signal is back to normal.
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
Dashboard: {{ with index .Alerts 0 }}{{ .Annotations.dashboard_url }}{{ end }}

Counts and states only. This message never carries user data.
{{- end }}
"""


@dataclass(frozen=True)
class Target:
    env: str
    prom: str
    loki: str
    grafana_url: str
    folder_uid: str
    folder_title: str
    runbook: str
    readyz_job: str
    recipient: str
    local: bool
    site_url: str

    @property
    def readyz_url(self):
        return f"{self.site_url}/readyz"

    @property
    def dashboard_uid(self):
        return f"registry-{self.env}"

    @property
    def dashboard_url(self):
        return f"{self.grafana_url}/d/{self.dashboard_uid}/registry-{self.env}?orgId=1"

    @property
    def group(self):
        return f"registry-{self.env}"

    @property
    def contact(self):
        return f"registry-{self.env}-email"


@dataclass(frozen=True)
class Rule:
    key: str
    title: str
    severity: str
    queries: tuple
    condition: str
    pending: str
    panel: int
    affected: str
    evidence: str
    impact: str
    action: str
    derived: tuple = ()


def duration(seconds):
    for unit, size in (("h", 3600), ("m", 60)):
        if seconds and seconds % size == 0:
            return f"{seconds // size}{unit}"
    return f"{seconds}s"


@dataclass(frozen=True)
class Clock:
    """Rule timings divided by the local rehearsal time scale, with floors; x1 is the production timing."""
    scale: int = 1

    def scaled(self, seconds, floor):
        return max(floor, round(seconds / self.scale))

    def window(self, minutes):
        return duration(self.scaled(60 * minutes, WINDOW_FLOOR_SECONDS))

    def pending_seconds(self, minutes, floor=PENDING_FLOOR_SECONDS):
        whole_evaluations = -(-60 * minutes // (EVAL_SECONDS * self.scale))
        return max(floor, EVAL_SECONDS * whole_evaluations) if minutes else 0

    def pending(self, minutes, floor=PENDING_FLOOR_SECONDS):
        return duration(self.pending_seconds(minutes, floor))

    def test_pending_seconds(self):
        return self.pending_seconds(TEST_PENDING_MINUTES, TEST_PENDING_FLOOR_SECONDS)

    def test_window_seconds(self, minutes):
        return self.scaled(60 * minutes, self.test_pending_seconds() + TEST_FIRING_FLOOR_SECONDS)

    def timing(self):
        return tuple(duration(self.scaled(seconds, floor)) for seconds, floor in LOCAL_TIMING)


def anchor(title):
    return re.sub(r"\s+", "-", re.sub(r"[^a-z0-9 -]", "", title.lower()).strip())


def events(env, *codes):
    names = "|".join(codes)
    api = any(c in API_CODES for c in codes)
    web = any(c in WEB_CODES for c in codes)
    if api and web:
        return (f'{{service_name=~"registry-api|registry-web"}} |~ "^({names})$" '
                f'| environment="{env}" or deployment_environment_name="{env}"')
    if api:
        return f'{{service_name="registry-api"}} |~ "^({names})$" | environment="{env}"'
    return f'{{service_name="registry-web"}} |~ "^({names})$" | deployment_environment_name="{env}"'


def rules(t, clock=Clock()):
    e = f'environment="{t.env}"'
    w = clock.window(SNAPSHOT_MINUTES)
    heartbeat, heartbeat_for = clock.window(5), clock.pending(2)
    snapshot, snapshot_for = clock.window(2), clock.pending(5)
    errors, guest, mail = clock.window(10), clock.window(10), clock.window(15)
    budget_for, catalog_for = clock.pending(5), clock.pending(15)
    readyz, readyz_for = clock.window(5), clock.pending(2)
    return [
        Rule("heartbeat", "API heartbeat missing", "critical",
             (("A", "prom", f"count(max_over_time(registry_heartbeat{{{e}}}[{heartbeat}])) or vector(0)"),),
             "$A < 1", heartbeat_for, 1,
             "API process (every worker) or its telemetry export",
             f"No API worker exported a heartbeat in the last {heartbeat}, sustained {heartbeat_for} "
             '(workers reporting: {{ printf "%.0f" $values.A.Value }}). Heartbeats do not depend on traffic.',
             "The API may be down, or it is up but nothing it does is measured, so every other alert is blind.",
             f"Open {t.readyz_url} and the api service in Railway. If both are healthy, check the api logs "
             "for an otlp telemetry warning, the OTLP variables and the Grafana Cloud ingestion token."),
        Rule("snapshot", "Database snapshot failing", "critical",
             (("A", "prom", f"max(last_over_time(registry_snapshot_ok{{{e}}}[{snapshot}]))"),),
             "$A < 1", snapshot_for, 2,
             "Postgres reachability from the API",
             f"Every reporting API worker failed its once-a-minute database snapshot, sustained {snapshot_for}.",
             "Holds, reports, sign-in and the editor likely fail. Mail budget and catalog panels go blank.",
             "Check the Postgres service in Railway (status, connections, disk), then the api logs for "
             "database errors. Restart the api only after Postgres answers."),
        Rule("errors", "Repeated server errors", "critical",
             (("A", "loki", f"sum(count_over_time({events(t.env, 'api_request_failed', 'web_request_error')} [{errors}])) or vector(0)"),),
             "$A >= 3", "0s", 7,
             "API and web server requests outside guest writes",
             f"Server errors (API 5xx plus web render errors) in the last {errors}: "
             '{{ printf "%.0f" $values.A.Value }}; '
             "fires at 3. 4xx and 429 never count.",
             "Couples or guests see error pages on the affected screens.",
             "Open the 5xx-by-operation panel to find the operation, then compare with the last deploy. "
             f"Roll back a bad release per {DEPLOY_DOC}"),
        Rule("guest", "Guest write failures", "critical",
             (("A", "loki", f"sum(count_over_time({events(t.env, 'guest_write_failed', 'guest_upstream_unavailable')} [{guest}])) or vector(0)"),),
             "$A >= 1", "0s", 10,
             "Guest holds, reports, contributions and blessings",
             f"Failed guest actions in the last {guest} (API 5xx on a guest write, or the web could not reach "
             'the API): {{ printf "%.0f" $values.A.Value }}; fires on the first one.',
             "A guest's gift action was not recorded, so double-buying protection may be off for that item.",
             "Check the api service and Postgres first, then the guest writes panel. Never replay guest "
             "writes by hand; the guest retries with the same idempotency key."),
        Rule("mail", "Mail delivery failures", "critical",
             (("A", "loki", f"sum by (kind) (count_over_time({events(t.env, 'mail_failed')} [{mail}]))"),),
             "$A >= 1", "0s", 13,
             "{{ $labels.kind }} mail (login = sign-in links, invite = partner invitations)",
             "Failed {{ $labels.kind }} mail submissions at the provider "
             f"in the last {mail}: "
             '{{ printf "%.0f" $values.A.Value }}; fires on the first one.',
             "The requester saw 202 but no mail arrives, so they cannot sign in or join the list.",
             "Check Brevo status, the API key and the sender domain's authentication, then the daily quota. "
             "Confirm recovery with a [TEST] sign-in to an authorized inbox."),
        Rule("budget", "Mail budget high", "warning",
             (("A", "prom", f"max(last_over_time(registry_mail_budget_ratio{{{e}}}[{w}]))"),),
             "$A >= 0.8", budget_for, 12,
             "Sign-in and partner-invite mail capacity",
             'Rolling 24h mail sends are at {{ printf "%.0f" $values.P.Value }}% of MAIL_DAILY_CAP, '
             f"sustained {budget_for}; fires at 80%.",
             "At 100% the API stops sending sign-in and invite mail until the 24h window rolls over.",
             "Look for a spike in the mail panel (one recipient, one source). Compare with Brevo's real "
             "quota before raising MAIL_DAILY_CAP.",
             (("P", "floor($A * 100)"),)),
        Rule("catalog", "Catalog sync failed or stale", "warning",
             (("A", "prom", f"max by (chain) (last_over_time(registry_catalog_last_run_failed{{{e}}}[{w}]))"),
              ("B", "prom", f"time() - max by (chain) (last_over_time(registry_catalog_last_success_timestamp_seconds{{{e}}}[{w}]))")),
             f"$A > 0 || $B > {STALE_SECONDS}", catalog_for, 14,
             "Catalog store {{ $labels.chain }}",
             "Store {{ $labels.chain }}: latest run {{ if gt $values.A.Value 0.0 }}failed{{ else }}succeeded{{ end }}; "
             "last success {{ if gt $values.B.Value 1000000000.0 }}never"
             "{{ else if lt $values.H.Value 1.0 }}under an hour ago"
             "{{ else if eq $values.H.Value 1.0 }}1 hour ago"
             '{{ else if lt $values.H.Value 48.0 }}{{ printf "%.0f" $values.H.Value }} hours ago'
             '{{ else }}{{ printf "%.0f" $values.D.Value }} days ago{{ end }}. '
             f"Fires on a failed latest run or no success for 8 days, sustained {catalog_for}.",
             "Prices and new products from that store go stale in search. Existing list items are untouched.",
             "Check the catalog-sync cron's last run in Railway for that store. Respect the retailer's "
             f"backoff; one approved one-off sync only, per {DEPLOY_DOC}",
             (("H", "round($B / 3600)"), ("D", "round($B / 86400)"))),
        Rule("readyz", "Public readiness down", "critical",
             (("A", "prom", f'avg(avg_over_time(probe_success{{job="{t.readyz_job}"}}[{readyz}])) or vector(0)'),),
             "$A < 0.5", readyz_for, 3,
             "Public site: web to API to database",
             f"Synthetic Monitoring probes that passed GET {t.readyz_url} over the last {readyz}: "
             '{{ printf "%.0f" $values.P.Value }}%, '
             f"sustained {readyz_for}; fires below 50% (also when no probe result exists).",
             "Guests and couples cannot load the site, or the web cannot reach the API.",
             f"Open {t.readyz_url} yourself, then the web and api services in Railway. If only the probe is "
             "wrong, check the check's settings in Synthetic Monitoring.",
             (("P", "floor($A * 100)"),)),
    ]


def test_rule(expr, window, pending=f"{TEST_PENDING_MINUTES}m"):
    return Rule("test", "TEST delivery rehearsal", "test",
                (("A", "prom", expr),),
                "$A > 0", pending, 1,
                "Nothing. DEV-ONLY delivery rehearsal",
                f"Synthetic signal, true {window}.",
                "None. This checks that firing and resolved mail arrive and read well.",
                "Confirm both messages carry this run's marker, then delete the test resources.")


def deadline_test_rule(deadline):
    return test_rule(f"vector(time() < bool {deadline})", f"until {utc(deadline)}")


def grafana_start_test_rule(minutes, clock=Clock()):
    """True for `minutes` (scaled) after the Grafana process started, however long after the render that was."""
    seconds = clock.test_window_seconds(minutes)
    return test_rule(f'time() - max(process_start_time_seconds{{job="{GRAFANA_JOB}"}}) < bool {seconds}',
                     f"for the first {duration(seconds)} after Grafana started",
                     duration(clock.test_pending_seconds()))


def utc(seconds):
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(seconds))


def rule_json(r, t, receiver, timing):
    data = []
    for ref, kind, expr in r.queries:
        uid = t.prom if kind == "prom" else t.loki
        ds = {"type": "prometheus" if kind == "prom" else "loki", "uid": uid}
        model = {"refId": ref, "datasource": ds, "expr": expr, "intervalMs": 1000, "maxDataPoints": 43200}
        model.update({"instant": True, "range": False} if kind == "prom" else {"queryType": "instant"})
        data.append({"refId": ref, "datasourceUid": uid, "relativeTimeRange": {"from": 900, "to": 0},
                     "model": model})
    # Annotation templates have no arithmetic, so rounded values for the mail are math nodes.
    for ref, expression in (*r.derived, ("C", r.condition)):
        data.append({"refId": ref, "datasourceUid": "__expr__", "relativeTimeRange": {"from": 0, "to": 0},
                     "model": {"refId": ref, "datasource": EXPR, "type": "math", "expression": expression}})
    wait, interval, repeat = timing
    return {
        "uid": f"registry-{t.env}-{r.key}",
        "title": r.title,
        "condition": "C",
        "data": data,
        "noDataState": "OK",
        "execErrState": "Error",
        "for": r.pending,
        "isPaused": False,
        "labels": {"environment": t.env, "severity": r.severity},
        "annotations": {
            "affected": r.affected,
            "evidence": r.evidence,
            "impact": r.impact,
            "first_action": r.action,
            "runbook_url": f"{t.runbook}#{anchor(r.title)}",
            "dashboard_url": t.dashboard_url,
            "__dashboardUid__": t.dashboard_uid,
            "__panelId__": str(r.panel),
        },
        "notification_settings": {
            "receiver": receiver,
            "group_by": ["alertname", "grafana_folder"],
            "group_wait": wait,
            "group_interval": interval,
            "repeat_interval": repeat,
        },
    }


def contact_point(t, uid, marker="", time_scale=None):
    prefix = f"[TEST] {marker} " if marker else ""
    suffix = f"\n\nTest marker: {marker}" if marker else ""
    if time_scale is not None:
        suffix += f"\nRehearsal time scale: x{time_scale}"
    return {
        "uid": uid,
        "name": uid,
        "type": "email",
        "disableResolveMessage": False,
        "settings": {
            "addresses": t.recipient,
            "singleEmail": True,
            "subject": prefix + '{{ template "registry.subject" . }}',
            "message": '{{ template "registry.message" . }}' + suffix,
        },
    }


def prom(expr, legend="", instant=False):
    return {"expr": expr, "legendFormat": legend, "instant": instant, "range": not instant}


def loki(expr, legend="", instant=False):
    return {"expr": expr, "legendFormat": legend, "queryType": "instant" if instant else "range"}


def steps(*pairs):
    return {"mode": "absolute", "steps": [{"color": c, "value": v} for c, v in pairs]}


def dashboard(t):
    e = f'environment="{t.env}"'
    pds = {"type": "prometheus", "uid": t.prom}
    lds = {"type": "loki", "uid": t.loki}
    all_codes = events(t.env, *API_CODES, *WEB_CODES)
    stat_options = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                    "colorMode": "background", "graphMode": "none", "textMode": "auto",
                    "justifyMode": "auto", "orientation": "auto"}
    panels = []

    def row(pid, title, y):
        panels.append({"id": pid, "type": "row", "title": title, "collapsed": False, "panels": [],
                       "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}})

    def add(pid, kind, title, pos, ds, target, unit="short", thresholds=None, mappings=(), options=None,
            description=None, **defaults):
        x, y, w, h = pos
        panel = {
            "id": pid, "type": kind, "title": title, "datasource": ds,
            "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "targets": [{"refId": "A", "datasource": ds, **target}],
            "fieldConfig": {"defaults": {"unit": unit, "mappings": list(mappings), **defaults}, "overrides": []},
            "options": options or {},
        }
        if thresholds:
            panel["fieldConfig"]["defaults"]["thresholds"] = thresholds
        if description:
            panel["description"] = description
        panels.append(panel)

    row(20, "Health", 0)
    add(1, "stat", "API workers reporting", (0, 1, 6, 4), pds,
        prom(f"count(max_over_time(registry_heartbeat{{{e}}}[5m])) or vector(0)", instant=True),
        thresholds=steps(("red", None), ("green", 1)), options=stat_options,
        description="Workers that exported a heartbeat in the last 5m. 0 means the API or telemetry is down, "
                    "not that the app is quiet.")
    add(2, "stat", "Database snapshot", (6, 1, 6, 4), pds,
        prom(f"max(last_over_time(registry_snapshot_ok{{{e}}}[2m]))", instant=True),
        thresholds=steps(("red", None), ("green", 1)), options=stat_options, noValue="no data",
        mappings=[{"type": "value", "options": {"0": {"text": "failing", "color": "red", "index": 0},
                                                 "1": {"text": "OK", "color": "green", "index": 1}}}])
    add(3, "stat", "Public /readyz probes passing (10m)", (12, 1, 6, 4), pds,
        prom(f'avg(avg_over_time(probe_success{{job="{t.readyz_job}"}}[10m]))', instant=True),
        unit="percentunit", thresholds=steps(("red", None), ("orange", 0.5), ("green", 0.99)),
        options=stat_options, noValue="no probe data")
    add(4, "stat", "Coded error events (1h)", (18, 1, 6, 4), lds,
        loki(f"sum(count_over_time({all_codes} [1h])) or vector(0)", instant=True),
        thresholds=steps(("green", None), ("orange", 1), ("red", 3)), options=stat_options)

    row(21, "Requests", 5)
    add(5, "timeseries", "Requests per second by operation", (0, 6, 12, 8), pds,
        prom(f"sum by (operation) (rate(registry_requests_total{{{e}}}[$__rate_interval]))", "{{operation}}"),
        unit="reqps")
    add(6, "timeseries", "Responses per second by status class", (12, 6, 12, 8), pds,
        prom(f"sum by (status_class) (rate(registry_requests_total{{{e}}}[$__rate_interval]))", "{{status_class}}"),
        unit="reqps")
    add(7, "timeseries", "Server errors (5xx) per minute by operation", (0, 14, 12, 8), pds,
        prom(f'sum by (operation) (rate(registry_requests_total{{{e},status_class="5xx"}}[$__rate_interval])) * 60',
             "{{operation}}"))
    add(8, "timeseries", "p95 latency by operation", (12, 14, 12, 8), pds,
        prom(f"histogram_quantile(0.95, sum by (le, operation) "
             f"(rate(registry_request_duration_seconds_bucket{{{e}}}[$__rate_interval])))", "{{operation}}"),
        unit="s")

    row(22, "Guest writes", 22)
    add(9, "timeseries", "Guest writes per minute by result", (0, 23, 12, 8), pds,
        prom(f'sum by (status_class) (rate(registry_requests_total{{{e},operation="guest_write"}}[$__rate_interval])) * 60',
             "{{status_class}}"),
        description="4xx here is normal: conflicts, sold-out items and validation. 429 is the D72 rate cap.")
    add(10, "timeseries", "Failed guest actions per 5m (exact, from events)", (12, 23, 12, 8), lds,
        loki(f"sum by (service_name) (count_over_time({events(t.env, 'guest_write_failed', 'guest_upstream_unavailable')} [5m]))",
             "{{service_name}}"))

    row(23, "Mail", 31)
    add(11, "timeseries", "Mail submissions per hour by kind and outcome", (0, 32, 12, 8), pds,
        prom(f"sum by (kind, outcome) (increase(registry_mail_total{{{e}}}[1h]))", "{{kind}} {{outcome}}"))
    add(12, "gauge", "Mail budget used (rolling 24h)", (12, 32, 6, 8), pds,
        prom(f"max(last_over_time(registry_mail_budget_ratio{{{e}}}[{SNAPSHOT_WINDOW}]))", instant=True),
        unit="percentunit", min=0, max=1, noValue="no cap or no data",
        thresholds=steps(("green", None), ("orange", 0.8), ("red", 1)))
    add(13, "stat", "Mail failures (24h, exact)", (18, 32, 6, 8), lds,
        loki(f"sum(count_over_time({events(t.env, 'mail_failed')} [24h])) or vector(0)", instant=True),
        thresholds=steps(("green", None), ("red", 1)), options=stat_options)

    row(24, "Catalog", 40)
    add(14, "stat", "Days since last successful sync, per store", (0, 41, 12, 6), pds,
        prom(f"(time() - max by (chain) (last_over_time(registry_catalog_last_success_timestamp_seconds{{{e}}}[{SNAPSHOT_WINDOW}]))) / 86400",
             "{{chain}}", instant=True),
        unit="suffix: d", decimals=1, options=stat_options,
        thresholds=steps(("green", None), ("orange", 7), ("red", 8)),
        mappings=[{"type": "range", "options": {"from": 10000, "to": None,
                                                 "result": {"text": "never", "color": "red", "index": 0}}}])
    add(15, "stat", "Latest sync result, per store", (12, 41, 12, 6), pds,
        prom(f"max by (chain) (last_over_time(registry_catalog_last_run_failed{{{e}}}[{SNAPSHOT_WINDOW}]))", "{{chain}}", instant=True),
        options=stat_options, thresholds=steps(("green", None), ("red", 1)),
        mappings=[{"type": "value", "options": {"0": {"text": "succeeded", "color": "green", "index": 0},
                                                 "1": {"text": "failed", "color": "red", "index": 1}}}])

    row(25, "Coded events", 47)
    add(16, "logs", "Operational events (codes and labels only)", (0, 48, 24, 10), lds,
        loki(f"{all_codes} | keep service_name, operation, status_class, kind, outcome"),
        options={"showTime": True, "wrapLogMessage": True, "sortOrder": "Descending",
                 "enableLogDetails": True, "dedupStrategy": "none", "showLabels": False},
        description="Only the six coded event names. Bodies are codes, never request data.")

    return {
        "uid": t.dashboard_uid,
        "title": f"Registry · {t.env}",
        "tags": ["registry", t.env],
        "timezone": "utc",
        "editable": True,
        "schemaVersion": 39,
        "version": 1,
        "time": {"from": "now-24h", "to": "now"},
        "refresh": "1m",
        "links": [{"title": "Runbook", "type": "link", "url": t.runbook, "targetBlank": True}],
        "templating": {"list": []},
        "annotations": {"list": []},
        "panels": panels,
    }


def write(path, content):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def new_marker():
    return "rt" + secrets.token_hex(5)


def check_common(env, prom_uid, loki_uid, recipient, runbook):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,20}", env):
        raise ValueError("--env must be lowercase letters, digits and dashes")
    for name, uid in (("--prom-uid", prom_uid), ("--loki-uid", loki_uid)):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", uid or ""):
            raise ValueError(f"{name} must be a Grafana data source UID")
    if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", recipient or ""):
        raise ValueError("Set REGISTRY_ALERT_EMAIL to exactly one address")
    if urlsplit(runbook).scheme != "https":
        raise ValueError("--runbook-url must be https")


def check_url(url, local, name="--grafana-url", root_only=False):
    parts = urlsplit(url or "")
    allowed = {"https"} | ({"http"} if local else set())
    if (parts.scheme not in allowed or not parts.hostname or "@" in parts.netloc or parts.query
            or parts.fragment or (root_only and parts.path not in ("", "/"))):
        raise ValueError(f"{name} must be an https:// root URL, without credentials, path or query")
    if parts.scheme == "http" and parts.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError(f"http:// in {name} is only allowed for localhost")
    return url.rstrip("/")


def check_test_minutes(test_minutes, minimum):
    if test_minutes < minimum:
        raise ValueError(f"--test-minutes must be at least {minimum}: the test rule waits "
                         f"{TEST_PENDING_MINUTES}m before firing")


def check_time_scale(time_scale):
    if type(time_scale) is not int or not 1 <= time_scale <= MAX_TIME_SCALE:
        raise ValueError(f"--time-scale must be a whole number from 1 to {MAX_TIME_SCALE}")


def render_cloud(out, *, env, prom_uid, loki_uid, grafana_url, site_url, recipient, folder_uid=None,
                 runbook=RUNBOOK, readyz_job=None, test=False, test_minutes=10):
    check_common(env, prom_uid, loki_uid, recipient, runbook)
    if env == "rehearsal":
        raise ValueError("'rehearsal' is reserved for the local target")
    folder_uid = folder_uid or f"registry-{env}-alerts"
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", folder_uid):
        raise ValueError("--folder-uid must be a Grafana UID")
    if test:
        check_test_minutes(test_minutes, TEST_PENDING_MINUTES + 3)
    t = Target(env, prom_uid, loki_uid, check_url(grafana_url, local=False), folder_uid,
               f"Registry alerts · {env}", runbook, readyz_job or f"registry-{env}-readyz", recipient, False,
               check_url(site_url, local=False, name="--site-url", root_only=True))
    timing = ("30s", "5m", "4h")
    # Until Alertmanager's next config poll (up to 1m) a firing rule would reach the default contact point.
    sync_wait = {"wait_before_seconds": 70}

    def group(name, items, receiver):
        return {"title": name, "folderUid": t.folder_uid, "interval": 60,
                "rules": [{**rule_json(r, t, receiver, timing), "folderUID": t.folder_uid,
                           "ruleGroup": name, "orgID": 1} for r in items]}

    api = out / "api"
    write(out / "dashboard.json", dashboard(t))
    write(api / "01-folder.json", {"uid": t.folder_uid, "title": t.folder_title})
    write(api / "02-template.json", {"template": TEMPLATE})
    write(api / "03-contact-point.json", contact_point(t, t.contact))
    write(api / "04-rule-group.json", group(t.group, rules(t), t.contact))
    write(api / "05-dashboard.json", {"dashboard": dashboard(t), "folderUid": t.folder_uid,
                                      "overwrite": True, "message": "ops/grafana/render.py"})
    write(api / "manifest.json", [
        {"method": "POST", "path": "/api/folders", "body": "01-folder.json",
         "if_exists": "409 or 412 means the folder is already there; continue"},
        {"method": "PUT", "path": f"/api/v1/provisioning/templates/{TEMPLATE_NAME}", "body": "02-template.json"},
        {"method": "POST", "path": "/api/v1/provisioning/contact-points", "body": "03-contact-point.json",
         "if_exists": f"PUT /api/v1/provisioning/contact-points/{t.contact} with the same body"},
        {"method": "PUT", "path": f"/api/v1/provisioning/folder/{t.folder_uid}/rule-groups/{t.group}",
         "body": "04-rule-group.json", **sync_wait},
        {"method": "POST", "path": "/api/dashboards/db", "body": "05-dashboard.json"},
    ])
    if not test:
        return None

    marker = new_marker()
    test_contact = f"{t.contact}-test"
    test_group = f"{t.group}-test"
    deadline = int(time.time()) + 60 * test_minutes
    item = deadline_test_rule(deadline)
    api = out / "api-test"
    write(api / "01-contact-point.json", contact_point(t, test_contact, marker))
    write(api / "02-rule-group.json", group(test_group, [item], test_contact))
    write(api / "manifest.json", {
        "marker": marker,
        # The rule group lands 70s after the contact point and then pends 2m; it must still be true by then.
        "apply_by": utc(deadline - 60 * (TEST_PENDING_MINUTES + 2)),
        "true_until": utc(deadline),
        "apply": [
            {"method": "POST", "path": "/api/v1/provisioning/contact-points", "body": "01-contact-point.json"},
            {"method": "PUT", "path": f"/api/v1/provisioning/folder/{t.folder_uid}/rule-groups/{test_group}",
             "body": "02-rule-group.json", **sync_wait},
        ],
        "cleanup": [
            {"method": "DELETE", "path": f"/api/v1/provisioning/alert-rules/registry-{t.env}-test"},
            {"method": "DELETE", "path": f"/api/v1/provisioning/contact-points/{test_contact}"},
        ],
    })
    return marker


def render_local(out, *, recipient, test_minutes=5, site_url=LOCAL_SITE, time_scale=1):
    prom_uid, loki_uid = "rehearsal-prom", "rehearsal-loki"
    check_common("rehearsal", prom_uid, loki_uid, recipient, RUNBOOK)
    check_test_minutes(test_minutes, TEST_PENDING_MINUTES + 2)
    check_time_scale(time_scale)
    t = Target("rehearsal", prom_uid, loki_uid, "http://localhost:3300", "registry-rehearsal-alerts",
               "Registry alerts · rehearsal", RUNBOOK, "registry-rehearsal-readyz", recipient, True,
               check_url(site_url, local=True, name="--site-url", root_only=True))
    marker = new_marker()
    clock = Clock(time_scale)
    items = rules(t, clock) + [grafana_start_test_rule(test_minutes, clock)]
    receiver = contact_point(t, t.contact, marker, time_scale)

    write(out / "provisioning" / "datasources" / "registry.yaml", {"apiVersion": 1, "datasources": [
        {"name": "Rehearsal Prometheus", "type": "prometheus", "uid": prom_uid, "access": "proxy",
         "url": "http://prometheus:9090", "isDefault": True, "jsonData": {"timeInterval": "5s"}},
        {"name": "Rehearsal Loki", "type": "loki", "uid": loki_uid, "access": "proxy",
         "url": "http://loki:3100"},
    ]})
    write(out / "provisioning" / "dashboards" / "registry.yaml", {"apiVersion": 1, "providers": [
        {"name": "registry", "type": "file", "folder": "Registry", "disableDeletion": True,
         "allowUiUpdates": False, "options": {"path": "/var/lib/registry-dashboards"}},
    ]})
    write(out / "provisioning" / "alerting" / "registry.yaml", {
        "apiVersion": 1,
        "templates": [{"orgId": 1, "name": TEMPLATE_NAME, "template": TEMPLATE}],
        "contactPoints": [{"orgId": 1, "name": t.contact,
                           "receivers": [{k: v for k, v in receiver.items() if k != "name"}]}],
        "groups": [{"orgId": 1, "name": t.group, "folder": t.folder_title, "interval": f"{EVAL_SECONDS}s",
                    "rules": [rule_json(r, t, t.contact, clock.timing()) for r in items]}],
    })
    write(out / "dashboards" / f"{t.dashboard_uid}.json", dashboard(t))
    (out / "marker.txt").write_text(marker + "\n", encoding="utf-8")
    (out / TIME_SCALE_FILE).write_text(f"{time_scale}\n", encoding="utf-8")
    return marker


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="target", required=True)
    cloud = sub.add_parser("cloud", help="request bodies for the Grafana HTTP API or MCP")
    cloud.add_argument("--env", default="production")
    cloud.add_argument("--prom-uid", required=True)
    cloud.add_argument("--loki-uid", required=True)
    cloud.add_argument("--grafana-url", required=True, help="e.g. https://<stack>.grafana.net")
    cloud.add_argument("--site-url", default=os.environ.get("REGISTRY_SITE_URL", ""),
                       help="public web root that serves /readyz, default $REGISTRY_SITE_URL")
    cloud.add_argument("--folder-uid")
    cloud.add_argument("--readyz-job", help="Synthetic Monitoring job name, default registry-<env>-readyz")
    cloud.add_argument("--runbook-url", default=RUNBOOK)
    cloud.add_argument("--test", action="store_true", help="also render a [TEST] rule and contact point")
    cloud.add_argument("--test-minutes", type=int, default=10, help="test rule is true this long after the render")
    cloud.add_argument("--out", type=Path)
    local = sub.add_parser("local", help="file provisioning for the rehearsal stack")
    local.add_argument("--test-minutes", type=int, default=5,
                       help="test rule is true this long after Grafana starts")
    local.add_argument("--site-url", default=LOCAL_SITE, help=f"web root named in first actions, default {LOCAL_SITE}")
    local.add_argument("--time-scale", type=int, default=1,
                       help=f"divide rule windows, pending periods and mail timing by this, 1 to {MAX_TIME_SCALE}, "
                            "with floors; inject.py reads it from the render (default 1)")
    local.add_argument("--out", type=Path, default=HERE / "build" / "local")
    args = parser.parse_args(argv)
    try:
        if args.target == "cloud":
            out = args.out or HERE / "build" / f"cloud-{args.env}"
            marker = render_cloud(
                out, env=args.env, prom_uid=args.prom_uid,
                loki_uid=args.loki_uid, grafana_url=args.grafana_url, site_url=args.site_url,
                recipient=os.environ.get("REGISTRY_ALERT_EMAIL", ""), folder_uid=args.folder_uid,
                runbook=args.runbook_url, readyz_job=args.readyz_job, test=args.test,
                test_minutes=args.test_minutes)
            if marker:
                test = json.loads((out / "api-test" / "manifest.json").read_text(encoding="utf-8"))
                print(f"Apply api-test by {test['apply_by']}; the TEST rule is true until {test['true_until']}, "
                      "then the resolved mail follows.", file=sys.stderr)
        else:
            marker = render_local(
                args.out, recipient=os.environ.get("REGISTRY_ALERT_EMAIL") or "registry-alerts@example.invalid",
                test_minutes=args.test_minutes, site_url=args.site_url, time_scale=args.time_scale)
            clock = Clock(args.time_scale)
            print(f"Start or restart Grafana to load this render (time scale x{args.time_scale}). The TEST rule "
                  f"fires about {duration(clock.test_pending_seconds())} after Grafana starts and resolves "
                  f"{duration(clock.test_window_seconds(args.test_minutes))} after it started, however long "
                  "after this render that is.", file=sys.stderr)
    except ValueError as error:
        parser.error(str(error))
    if marker:
        print(marker)
    return 0


if __name__ == "__main__":
    sys.exit(main())
