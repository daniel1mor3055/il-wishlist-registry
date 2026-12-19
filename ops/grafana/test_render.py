"""Generated Grafana alerts stay on finite labels and never alert on 4xx or 429 (D76)."""

import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from render import (GRAFANA_JOB, HERE, MAX_TIME_SCALE, SNAPSHOT_WINDOW, TEMPLATE, TIME_SCALE_FILE,
                    WINDOW_FLOOR_SECONDS, main, render_cloud, render_local)

RECIPIENT = "checks@example.invalid"
LOCAL_RECIPIENT = "registry-alerts@example.invalid"
SITE = "https://site.example.invalid"
CLOUD = dict(env="production", prom_uid="metrics", loki_uid="events",
             grafana_url="https://stack.grafana.invalid", site_url=SITE, recipient=RECIPIENT)
# Rule: (lookback windows, pending period) at x1, the production timing, and at --time-scale 5.
TIMINGS = {
    "heartbeat": ((["5m"], "2m"), (["1m"], "30s")),
    "snapshot": ((["2m"], "5m"), (["30s"], "1m")),
    "errors": ((["10m"], "0s"), (["2m"], "0s")),
    "guest": ((["10m"], "0s"), (["2m"], "0s")),
    "mail": ((["15m"], "0s"), (["3m"], "0s")),
    "budget": ((["3m"], "5m"), (["36s"], "1m")),
    "catalog": ((["3m", "3m"], "15m"), (["36s", "36s"], "3m")),
    "readyz": ((["5m"], "2m"), (["1m"], "30s")),
}
STATES_ITS_WINDOW = ("heartbeat", "errors", "guest", "mail", "readyz")


def queries(rule):
    return [q for q in rule["data"] if q["datasourceUid"] != "__expr__"]


def windows(rule):
    return [w for q in queries(rule) for w in re.findall(r"\[(\d+[smh])\]", q["model"]["expr"])]


def seconds(text):
    return int(text[:-1]) * {"s": 1, "m": 60, "h": 3600}[text[-1]]


def local_group(out, **kwargs):
    render_local(out, recipient=LOCAL_RECIPIENT, **kwargs)
    return json.loads((out / "provisioning" / "alerting" / "registry.yaml").read_text())["groups"][0]


class RenderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "out"

    def read(self, *parts):
        return json.loads(self.out.joinpath(*parts).read_text())

    def cloud_rules(self):
        render_cloud(self.out, **CLOUD)
        return {r["uid"].removeprefix("registry-production-"): r
                for r in self.read("api", "04-rule-group.json")["rules"]}

    def assert_timings(self, rules, scale_index):
        for key, timings in TIMINGS.items():
            expected, pending = timings[scale_index]
            rule = rules[key]
            evidence = rule["annotations"]["evidence"]
            with self.subTest(rule=key):
                self.assertEqual(windows(rule), expected)
                self.assertEqual(rule["for"], pending)
                # The rolling 24h budget is the API's own window, not the rule's.
                self.assertLessEqual(set(re.findall(r"\b\d+[smh]\b", evidence)) - {"24h"}, {*expected, pending})
                if pending != "0s":
                    self.assertIn(f"sustained {pending}", evidence)
                if key in STATES_ITS_WINDOW:
                    self.assertIn(f"last {expected[0]}", evidence)

    def test_cloud_rules_route_only_to_their_own_contact_point(self):
        self.assertIsNone(render_cloud(self.out, **CLOUD))
        manifest = self.read("api", "manifest.json")
        self.assertFalse(any("polic" in step["path"] for step in manifest))
        contact = self.read("api", "03-contact-point.json")
        self.assertFalse(contact["disableResolveMessage"])
        group = self.read("api", "04-rule-group.json")
        self.assertEqual(group["folderUid"], self.read("api", "01-folder.json")["uid"])
        self.assertEqual(len(group["rules"]), 8)
        for rule in group["rules"]:
            self.assertEqual(rule["notification_settings"]["receiver"], contact["uid"])
            self.assertEqual(rule["labels"]["environment"], "production")
            self.assertNotIn(RECIPIENT, json.dumps(rule))
        self.assertNotIn(RECIPIENT, json.dumps(self.read("dashboard.json")))

    def test_queries_ignore_4xx_and_count_first_failures(self):
        rules = self.cloud_rules()
        for rule in rules.values():
            for query in queries(rule):
                self.assertNotRegex(query["model"]["expr"], r'4xx|"429"')
        self.assertIn('environment="production"', rules["guest"]["data"][0]["model"]["expr"])
        self.assertEqual(rules["guest"]["data"][-1]["model"]["expression"], "$A >= 1")
        self.assertEqual(rules["mail"]["data"][-1]["model"]["expression"], "$A >= 1")
        self.assertIn("or vector(0)", rules["heartbeat"]["data"][0]["model"]["expr"])

    def test_template_has_required_parts(self):
        render_cloud(self.out, **CLOUD)
        template = self.read("api", "02-template.json")["template"]
        for part in ("FIRING", "RESOLVED", "environment", "severity", "Evidence", "First action",
                     "Runbook", "Dashboard"):
            self.assertIn(part, template)

    def test_resolved_mail_claims_no_start_time(self):
        """Grafana resets StartsAt on resolution, so a resolved mail showed the wrong 'firing since'."""
        resolved = TEMPLATE.split("{{- range .Alerts.Resolved }}")[1].split("{{ end }}")[0]
        self.assertNotIn("StartsAt", resolved)

    def test_runbook_links_match_readme_headings(self):
        """Every rule, the TEST delivery rule included, links to a heading that exists."""
        render_cloud(self.out, **CLOUD, test=True)
        render_local(self.out / "local", recipient="registry-alerts@example.invalid")
        local = json.loads((self.out / "local" / "provisioning" / "alerting" / "registry.yaml").read_text())
        readme = (HERE / "README.md").read_text()
        headings = {re.sub(r"\s+", "-", re.sub(r"[^a-z0-9 -]", "", h.lower()).strip())
                    for h in re.findall(r"^### (.+)$", readme, re.M)}
        rules = (self.read("api", "04-rule-group.json")["rules"]
                 + self.read("api-test", "02-rule-group.json")["rules"]
                 + local["groups"][0]["rules"])
        self.assertEqual(sum(r["labels"]["severity"] == "test" for r in rules), 2)
        for rule in rules:
            with self.subTest(rule=rule["title"]):
                self.assertIn(rule["annotations"]["runbook_url"].split("#")[1], headings)

    def test_first_actions_name_full_urls(self):
        rules = self.cloud_rules()
        for key in ("heartbeat", "readyz"):
            self.assertIn(f"{SITE}/readyz", rules[key]["annotations"]["first_action"])
        for rule in rules.values():
            for name in ("first_action", "evidence"):
                text = rule["annotations"][name]
                self.assertNotRegex(text, r"(?<![\w.])/readyz", name)
                self.assertNotRegex(text, r"(?<!/)docs/", name)

    def test_mail_numbers_are_rounded(self):
        """Annotations render only rounded values, and only values the rule computes."""
        rules = self.cloud_rules()
        for rule in rules.values():
            refs = {q["refId"] for q in rule["data"]}
            text = " ".join(rule["annotations"].values())
            self.assertNotRegex(text, r"humanize(Duration|Percentage)?\b")
            self.assertLessEqual(set(re.findall(r"\$values\.(\w+)\.", text)), refs)
            for value in re.findall(r"\{\{[^}]*\$values\.\w+\.Value[^}]*\}\}", text):
                if not re.search(r"\b(if|else if)\b", value):
                    self.assertIn('printf "%.0f"', value)
        evidence = rules["catalog"]["annotations"]["evidence"]
        self.assertIn("never", evidence)
        self.assertIn("days ago", evidence)
        self.assertIn("hours ago", evidence)

    def test_snapshot_gauges_resolve_within_a_few_exports(self):
        """A worker that stopped reporting must not hold a catalog or budget alert for long."""
        rules = self.cloud_rules()
        for key in ("catalog", "budget"):
            for query in queries(rules[key]):
                self.assertIn(f"[{SNAPSHOT_WINDOW}]", query["model"]["expr"])
                self.assertNotIn("[10m]", query["model"]["expr"])

    def test_cloud_test_resources_are_marked_and_separate(self):
        marker = render_cloud(self.out, **CLOUD, test=True)
        self.assertRegex(marker, r"^rt[0-9a-f]{10}$")
        manifest = self.read("api-test", "manifest.json")
        contact = self.read("api-test", "01-contact-point.json")
        self.assertTrue(contact["settings"]["subject"].startswith(f"[TEST] {marker} "))
        rule, = self.read("api-test", "02-rule-group.json")["rules"]
        self.assertEqual(rule["notification_settings"]["receiver"], contact["uid"])
        self.assertIn("time() < bool", rule["data"][0]["model"]["expr"])
        self.assertLess(manifest["apply_by"], manifest["true_until"])
        self.assertTrue(all(step["method"] == "DELETE" for step in manifest["cleanup"]))

    def test_local_test_rule_counts_from_grafana_start_not_the_render(self):
        """A stack started minutes after the render used to miss the whole window and never fire."""
        render_local(self.out, recipient="registry-alerts@example.invalid", test_minutes=7)
        alerting = self.read("provisioning", "alerting", "registry.yaml")
        rule, = [r for r in alerting["groups"][0]["rules"] if r["labels"]["severity"] == "test"]
        expr = rule["data"][0]["model"]["expr"]
        self.assertIn(f'process_start_time_seconds{{job="{GRAFANA_JOB}"}}', expr)
        self.assertTrue(expr.endswith("< bool 420"))
        self.assertNotRegex(expr, r"time\(\) < bool \d")
        self.assertEqual(rule["for"], "2m")
        scrape = (HERE / "rehearsal" / "prometheus.yml").read_text()
        self.assertIn(f"job_name: {GRAFANA_JOB}", scrape)
        self.assertIn('"grafana:3000"', scrape)
        with self.assertRaises(ValueError):
            render_local(self.out / "short", recipient="registry-alerts@example.invalid", test_minutes=3)

    def test_every_mail_uses_the_registry_template(self):
        """The first firing must not beat the contact point to Alertmanager and get Grafana's subject."""
        marker = render_cloud(self.out, **CLOUD, test=True)
        contacts = [self.read("api", "03-contact-point.json"), self.read("api-test", "01-contact-point.json")]
        local = render_local(self.out / "local", recipient="registry-alerts@example.invalid")
        alerting = json.loads((self.out / "local" / "provisioning" / "alerting" / "registry.yaml").read_text())
        contacts += [r for cp in alerting["contactPoints"] for r in cp["receivers"]]
        self.assertEqual(len(contacts), 3)
        for contact in contacts:
            self.assertIn('{{ template "registry.subject" . }}', contact["settings"]["subject"])
            self.assertIn('{{ template "registry.message" . }}', contact["settings"]["message"])
        self.assertIn(marker, contacts[1]["settings"]["subject"])
        self.assertIn(local, contacts[2]["settings"]["subject"])

        apply = self.read("api", "manifest.json") + self.read("api-test", "manifest.json")["apply"]
        for step in apply:
            if "/rule-groups/" in step["path"]:
                self.assertGreaterEqual(step["wait_before_seconds"], 60)
        test_rules = [r for r in alerting["groups"][0]["rules"] if r["labels"]["severity"] == "test"]
        test_rules += self.read("api-test", "02-rule-group.json")["rules"]
        for rule in test_rules:
            self.assertNotEqual(rule["for"], "0s")

    def test_local_rehearsal_provisions_everything_with_a_marker(self):
        marker = render_local(self.out, recipient="registry-alerts@example.invalid")
        alerting = self.read("provisioning", "alerting", "registry.yaml")
        self.assertIn(marker, alerting["contactPoints"][0]["receivers"][0]["settings"]["subject"])
        rules = alerting["groups"][0]["rules"]
        self.assertEqual(len(rules), 9)
        self.assertNotIn("production", json.dumps(alerting))
        self.assertIn("http://localhost:3000/readyz", json.dumps(alerting))
        uids = {d["uid"] for d in self.read("provisioning", "datasources", "registry.yaml")["datasources"]}
        for rule in rules:
            self.assertTrue({q["datasourceUid"] for q in queries(rule)} <= uids)

    def test_cloud_takes_no_time_scale_and_keeps_production_timing(self):
        with self.assertRaises(TypeError):
            render_cloud(self.out, **CLOUD, time_scale=5)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["cloud", "--prom-uid", "metrics", "--loki-uid", "events", "--grafana-url", CLOUD["grafana_url"],
                  "--site-url", SITE, "--out", str(self.out), "--time-scale", "5"])
        self.assertFalse(self.out.exists())
        rules = self.cloud_rules()
        self.assert_timings(rules, 0)
        self.assertEqual(self.read("api", "04-rule-group.json")["interval"], 60)
        for rule in rules.values():
            settings = rule["notification_settings"]
            self.assertEqual((settings["group_wait"], settings["group_interval"], settings["repeat_interval"]),
                             ("30s", "5m", "4h"))
        self.assertNotIn("time scale", json.dumps(self.read("api", "03-contact-point.json")))

    def test_local_time_scale_divides_rule_timing_with_floors(self):
        group = local_group(self.out, time_scale=5)
        rules = {r["uid"].removeprefix("registry-rehearsal-"): r for r in group["rules"]}
        self.assert_timings(rules, 1)
        self.assertEqual(group["interval"], "10s")
        for rule in rules.values():
            settings = rule["notification_settings"]
            self.assertEqual((settings["group_wait"], settings["group_interval"], settings["repeat_interval"]),
                             ("5s", "12s", "12m"))
        test = rules["test"]
        self.assertEqual(test["for"], "30s")
        self.assertTrue(test["data"][0]["model"]["expr"].endswith("< bool 90"))
        self.assertIn("for the first 90s after Grafana started", test["annotations"]["evidence"])
        marker = (self.out / "marker.txt").read_text().strip()
        receiver = self.read("provisioning", "alerting", "registry.yaml")["contactPoints"][0]["receivers"][0]
        self.assertTrue(receiver["settings"]["message"].endswith(
            f"Test marker: {marker}\nRehearsal time scale: x5"))
        self.assertEqual((self.out / TIME_SCALE_FILE).read_text(), "5\n")
        self.assertIn(f'"{TIME_SCALE_FILE}"', (HERE / "rehearsal" / "inject.py").read_text())
        datasource = self.read("provisioning", "datasources", "registry.yaml")["datasources"][0]
        scrape = (HERE / "rehearsal" / "prometheus.yml").read_text()
        self.assertIn(f"scrape_interval: {datasource['jsonData']['timeInterval']}", scrape)

    def test_local_x1_keeps_production_rule_timing(self):
        group = local_group(self.out)
        self.assert_timings({r["uid"].removeprefix("registry-rehearsal-"): r for r in group["rules"]}, 0)
        self.assertEqual((self.out / TIME_SCALE_FILE).read_text(), "1\n")

    def test_every_time_scale_stays_evaluable(self):
        """Grafana evaluates at most every 10s and the injector ticks at most every 3s, whatever the scale."""
        for scale in range(1, MAX_TIME_SCALE + 1):
            group = local_group(self.out / f"x{scale}", time_scale=scale)
            with self.subTest(scale=scale):
                self.assertEqual(group["interval"], "10s")
                for rule in group["rules"]:
                    pending = seconds(rule["for"])
                    self.assertEqual(pending % 10, 0)
                    self.assertTrue(pending == 0 or pending >= 20)
                    for window in windows(rule):
                        self.assertGreaterEqual(seconds(window), WINDOW_FLOOR_SECONDS)
                    settings = rule["notification_settings"]
                    self.assertGreaterEqual(seconds(settings["group_interval"]), 10)
                    self.assertGreaterEqual(seconds(settings["repeat_interval"]), seconds(settings["group_interval"]))
                test, = [r for r in group["rules"] if r["labels"]["severity"] == "test"]
                true_for = int(test["data"][0]["model"]["expr"].rsplit(" ", 1)[1])
                self.assertGreaterEqual(seconds(test["for"]), 30)
                self.assertGreaterEqual(true_for - seconds(test["for"]), 60)

    def test_local_time_scale_is_bounded(self):
        for scale in (0, MAX_TIME_SCALE + 1, 2.5):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                render_local(self.out, recipient=LOCAL_RECIPIENT, time_scale=scale)
            self.assertFalse(self.out.exists())

    def test_invalid_input_writes_nothing(self):
        for invalid in ({"recipient": ""}, {"recipient": "a@example.invalid,b@example.invalid"},
                        {"env": 'x"}'}, {"env": "rehearsal"}, {"grafana_url": "http://stack.grafana.invalid"},
                        {"grafana_url": "https://user:pwd@stack.grafana.invalid"}, {"prom_uid": ""},
                        {"site_url": ""}, {"site_url": "http://site.example.invalid"},
                        {"site_url": "https://site.example.invalid/readyz"}, {"test": True, "test_minutes": 4}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                render_cloud(self.out, **{**CLOUD, **invalid})
            self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
