"""Feed synthetic registry telemetry into the local rehearsal stack: a fault window, then healthy.

`suite` runs every scenario back to back from one process, with a healthy feed in every gap.
Speaks the same OTLP shapes as services/api/app/telemetry.py and apps/web/src/lib/ops.ts.
Refuses any endpoint that is not on this machine.
"""

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

LOOPBACK = ("localhost", "127.0.0.1", "::1")
LOCK = "/tmp/registry-rehearsal-inject.lock"
LOG = "/tmp/registry-rehearsal-inject.log"
MARKER = Path(__file__).resolve().parent.parent / "build" / "local" / "marker.txt"
TIME_SCALE = MARKER.with_name("time-scale.txt")
MAX_TIME_SCALE = 10
TICK_SECONDS = 15
TICK_FLOOR_SECONDS = 3
# Grafana still evaluates every 10s when scaled, so scaled faults, tails and gap maxima get this on top.
EVAL_SLACK_SECONDS = 30
INJECTOR = re.compile(r"(?i)python\S*\s+(\S*/)?inject\.py(\s|$)")
PROGRESS_SECONDS = 5 * 60
TEST_RULE = "TEST delivery rehearsal"
CALM = ("healthy", "quiet")
CHAINS = ("shilav", "motsetsim", "agalis", "baby-star")
PROBES = ("Frankfurt", "London", "Paris")
BOUNDS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30)
TRAFFIC = {
    ("guest_read", "2xx"): 4,
    ("guest_write", "2xx"): 1,
    ("guest_write", "4xx"): 1,
    ("auth", "2xx"): 1,
    ("owner", "2xx"): 2,
    ("catalog", "2xx"): 1,
}
# Name: (what happens, default --fault-minutes, default --total-minutes at x1). `suite` runs them in this order.
SCENARIOS = {
    "healthy": ("baseline only; nothing should fire", 4, 10),
    "quiet": ("heartbeat and gauges but zero requests; nothing should fire", 4, 10),
    "client-errors": ("a burst of 4xx and 429; nothing should fire", 4, 10),
    "heartbeat-missing": ("the API exports nothing during the fault", 10, 14),
    "snapshot-failing": ("registry_snapshot_ok 0, budget and catalog gauges vanish", 8, 12),
    "server-errors": ("one owner 5xx per tick plus web render errors", 3, 16),
    "guest-write-failure": ("exactly one guest write 5xx at fault start (first failure)", 1, 14),
    "mail-failure": ("exactly one failed login mail at fault start (first failure)", 1, 19),
    "mail-budget": ("rolling budget ratio 0.85", 7, 12),
    "catalog-failed": ("latest shilav run failed", 17, 22),
    "catalog-stale": ("motsetsim last success 9 days ago, agalis never", 17, 22),
    "readyz-down": ("every probe fails GET /readyz", 7, 12),
}


class Stopped(BaseException):
    """Not an Exception, so the export and poll error handlers cannot swallow a signal."""


def stamp(seconds=None):
    return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(seconds))


class Log:
    def __init__(self, path, echo):
        self.path = path
        self.echo = echo

    def __call__(self, message):
        line = f"{stamp()} {message}"
        with open(self.path, "a", encoding="utf-8") as out:
            out.write(line + "\n")
        if self.echo:
            print(line, flush=True)


class Rules:
    """Logs Grafana rule state changes; `busy` lists rules still pending or firing."""

    def __init__(self, url, log):
        self.url = url.rstrip("/")
        self.log = log
        self.states = {}
        self.reachable = None

    def poll(self):
        if not self.url:
            return None
        try:
            with urllib.request.urlopen(f"{self.url}/api/prometheus/grafana/api/v1/rules", timeout=5) as response:
                groups = json.load(response)["data"]["groups"]
        except Exception as error:
            if self.reachable is not False:
                self.log(f"grafana rules unreadable ({type(error).__name__}); gaps run their full length")
            self.reachable = False
            return None
        self.reachable = True
        states = {rule["name"]: rule.get("state", "") for group in groups for rule in group.get("rules", [])
                  if rule.get("type") == "alerting"}
        for name, state in sorted(states.items()):
            if self.states.get(name, "inactive") != state:
                self.log(f"rule '{name}': {self.states.get(name, 'inactive')} -> {state}")
        self.states = states
        return states

    def busy(self):
        return sorted(name for name, state in self.states.items() if name != TEST_RULE and state != "inactive")


def attrs(values):
    return [{"key": k, "value": {"stringValue": str(v)}} for k, v in values.items()]


def ns(seconds):
    return str(int(seconds * 1e9))


class Emitter:
    def __init__(self, endpoint, env):
        self.endpoint = endpoint.rstrip("/")
        self.env = env
        self.start = time.time()
        self.worker = f"rehearsal-{os.getpid()}"
        self.base = {"environment": env, "worker": self.worker}
        self.requests = {}
        self.histogram = {}
        self.mail = {}

    def post(self, kind, payload):
        request = urllib.request.Request(
            f"{self.endpoint}/v1/{kind}", data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Basic cmVoZWFyc2FsOnJlaGVhcnNhbA=="})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                response.read()
        except Exception as error:
            print(f"{stamp()}   {kind} export failed: {error}", file=sys.stderr, flush=True)

    def count(self, operation, status_class, n=1, seconds=0.04):
        key = (operation, status_class)
        self.requests[key] = self.requests.get(key, 0) + n
        buckets = self.histogram.setdefault(operation, [[0] * (len(BOUNDS) + 1), 0.0])
        index = next((i for i, bound in enumerate(BOUNDS) if seconds <= bound), len(BOUNDS))
        buckets[0][index] += n
        buckets[1] += seconds * n

    def send_mail(self, kind, accepted):
        key = (kind, "accepted" if accepted else "failed")
        self.mail[key] = self.mail.get(key, 0) + 1

    def metrics(self, now, snapshot_ok=1, budget=0.12, catalog=None):
        start, stamp = ns(self.start), ns(now)

        def gauge(name, value, extra=None):
            point = {"attributes": attrs({**self.base, **(extra or {})}), "timeUnixNano": stamp, "asDouble": value}
            return {"name": name, "gauge": {"dataPoints": [point]}}

        def counter(name, values, keys):
            points = [{"attributes": attrs({**self.base, **dict(zip(keys, key))}), "startTimeUnixNano": start,
                       "timeUnixNano": stamp, "asInt": str(value)} for key, value in values.items()]
            return {"name": name, "sum": {"aggregationTemporality": 2, "isMonotonic": True, "dataPoints": points}}

        items = [gauge("registry_heartbeat", 1), gauge("registry_snapshot_ok", snapshot_ok)]
        if snapshot_ok:
            if budget is not None:
                items.append(gauge("registry_mail_budget_ratio", budget))
            for chain, (success, failed) in (catalog or {}).items():
                items.append(gauge("registry_catalog_last_success_timestamp_seconds", success, {"chain": chain}))
                items.append(gauge("registry_catalog_last_run_failed", failed, {"chain": chain}))
        if self.requests:
            items.append(counter("registry_requests_total", self.requests, ("operation", "status_class")))
            items.append({"name": "registry_request_duration_seconds", "histogram": {
                "aggregationTemporality": 2,
                "dataPoints": [{"attributes": attrs({**self.base, "operation": op}), "startTimeUnixNano": start,
                                "timeUnixNano": stamp, "count": str(sum(b)), "sum": total,
                                "bucketCounts": [str(c) for c in b], "explicitBounds": list(BOUNDS)}
                               for op, (b, total) in self.histogram.items()]}})
        if self.mail:
            items.append(counter("registry_mail_total", self.mail, ("kind", "outcome")))
        self.post("metrics", {"resourceMetrics": [{
            "resource": {"attributes": attrs({"service.name": "registry-api", "service.instance.id": self.worker})},
            "scopeMetrics": [{"scope": {"name": "registry-api"}, "metrics": items}]}]})

    def probes(self, now, ok):
        points = [{"attributes": attrs({"probe": p}), "timeUnixNano": ns(now), "asDouble": 1 if ok else 0}
                  for p in PROBES]
        self.post("metrics", {"resourceMetrics": [{
            "resource": {"attributes": attrs({"service.name": f"registry-{self.env}-readyz",
                                              "service.instance.id": "https://rehearsal.example.invalid/readyz"})},
            "scopeMetrics": [{"scope": {"name": "synthetic-monitoring"},
                              "metrics": [{"name": "probe_success", "gauge": {"dataPoints": points}}]}]}]})

    def event(self, now, service, code, labels=None):
        if service == "registry-api":
            resource = {"service.name": service, "service.instance.id": self.worker}
            record_attrs = attrs({**self.base, **(labels or {})})
        else:
            resource = {"service.name": service, "deployment.environment.name": self.env}
            record_attrs = []
        record = {"timeUnixNano": ns(now), "observedTimeUnixNano": ns(now), "severityNumber": 17,
                  "severityText": "ERROR", "body": {"stringValue": code}, "attributes": record_attrs}
        self.post("logs", {"resourceLogs": [{"resource": {"attributes": attrs(resource)},
                                             "scopeLogs": [{"scope": {"name": service}, "logRecords": [record]}]}]})


def tick(emitter, scenario, fault, first, tick_index, now):
    api_up = not (fault and scenario == "heartbeat-missing")
    if scenario != "quiet" and api_up:
        for (operation, status_class), n in TRAFFIC.items():
            emitter.count(operation, status_class, n)
        if tick_index % 4 == 0:
            emitter.send_mail("login", True)
    if fault and scenario == "client-errors":
        emitter.count("guest_write", "4xx", 20)
        emitter.count("guest_write", "429", 10)
        emitter.count("auth", "429", 5)
    if fault and scenario == "server-errors":
        emitter.count("owner", "5xx", 1, seconds=0.3)
        emitter.event(now, "registry-api", "api_request_failed", {"operation": "owner", "status_class": "5xx"})
        if tick_index % 2 == 0:
            emitter.event(now, "registry-web", "web_request_error")
    if first and scenario == "guest-write-failure":
        emitter.count("guest_write", "5xx", 1, seconds=0.3)
        emitter.event(now, "registry-api", "guest_write_failed", {"operation": "guest_write", "status_class": "5xx"})
    if first and scenario == "mail-failure":
        emitter.send_mail("login", False)
        emitter.event(now, "registry-api", "mail_failed", {"kind": "login", "outcome": "failed"})

    catalog = {chain: (now - 2 * 86400, 0) for chain in CHAINS}
    if fault and scenario == "catalog-failed":
        catalog["shilav"] = (now - 7 * 86400, 1)
    if fault and scenario == "catalog-stale":
        catalog["motsetsim"] = (now - 9 * 86400, 0)
        catalog["agalis"] = (0.0, 0)
    if api_up:
        emitter.metrics(now, snapshot_ok=0 if fault and scenario == "snapshot-failing" else 1,
                        budget=0.85 if fault and scenario == "mail-budget" else 0.12, catalog=catalog)
    emitter.probes(now, ok=not (fault and scenario == "readyz-down"))


class Feed:
    def __init__(self, emitter, rules, log, lock, interval, scale):
        self.emitter = emitter
        self.rules = rules
        self.log = log
        self.lock = lock
        self.interval = interval
        self.scale = scale
        self.progress_seconds = max(30, PROGRESS_SECONDS / scale)
        self.phase = None
        self.next_progress = 0.0

    def seconds(self, minutes, slack=True):
        """x1 minutes as wall-clock seconds at this run's time scale."""
        if self.scale == 1 or minutes <= 0:
            return 60 * minutes
        return 60 * minutes / self.scale + (EVAL_SLACK_SECONDS if slack else 0)

    def step(self, label, started, scenario, fault, index):
        """One tick plus a rules poll; logs progress every 5 minutes (x1) so a quiet phase never looks stalled."""
        if self.phase != (label, started):
            self.phase, self.next_progress = (label, started), started + self.progress_seconds
        self.lock.check(self.log)
        tick(self.emitter, scenario, fault, index == 0, index, time.time())
        polled = self.rules.poll()
        if time.time() >= self.next_progress:
            self.next_progress += self.progress_seconds
            busy = ", ".join(self.rules.busy()) or ("none" if polled is not None else "unknown")
            self.log(f"{label}: {(time.time() - started) / 60:.0f}m in, still feeding; pending or firing: {busy}")
        return polled

    def scenario(self, name, fault_minutes, total_minutes):
        started = time.time()
        fault_until = started + (0 if name in CALM else self.seconds(fault_minutes))
        stop = started + self.seconds(total_minutes)
        if name in CALM:
            self.log(f"{name}: start, until {stamp(stop)}")
        else:
            self.log(f"{name}: fault start, fault until {stamp(fault_until)}, healthy until {stamp(stop)}")
        index, recovered = 0, name in CALM
        while time.time() < stop:
            fault = time.time() < fault_until
            if not fault and not recovered:
                recovered = True
                self.log(f"{name}: recovered")
            self.step(name, started, name, fault, index)
            index += 1
            time.sleep(self.interval)
        self.log(f"{name}: end")

    def keep_healthy(self, label, min_minutes, max_minutes):
        """Healthy feed for at least `min_minutes` (x1), then until Grafana shows nothing pending or firing."""
        if max_minutes <= 0:
            return
        least, most = self.seconds(min_minutes, slack=False), self.seconds(max_minutes)
        started = time.time()
        self.log(f"{label}: healthy feed, {least / 60:g} to {most / 60:g} minutes")
        index = 0
        while (elapsed := time.time() - started) < most:
            polled = self.step(label, started, "healthy", False, index)
            index += 1
            if polled is not None and elapsed >= least and not self.rules.busy():
                self.log(f"{label}: no rule pending or firing")
                return
            time.sleep(self.interval)
        if self.rules.busy():
            self.log(f"{label}: still active after {most / 60:g} minutes: {', '.join(self.rules.busy())}")


def other_injectors():
    """Live injector processes other than this one; the lock alone misses one whose lock file was deleted."""
    try:
        listing = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True,
                                 timeout=5, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    processes = {}
    for line in listing.splitlines():
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
            processes[int(fields[0])] = (int(fields[1]), fields[2])
    # A launching shell (`zsh -c "python3 inject.py suite"`) carries our command line too.
    ours, pid = set(), os.getpid()
    while pid not in ours:
        ours.add(pid)
        if pid not in processes:
            break
        pid = processes[pid][0]
    return [f"{pid} ({command[:120]})" for pid, (_, command) in sorted(processes.items())
            if pid not in ours and INJECTOR.search(command)]


class Lock:
    """flock on LOCK; `check` re-takes it if the file was deleted or replaced while we hold it."""

    def __init__(self):
        self.fd = None

    def take(self):
        fd = os.open(LOCK, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            holder = os.read(fd, 32).decode(errors="replace").strip() or "unknown"
            os.close(fd)
            return holder
        if self.fd is not None:
            os.close(self.fd)
        self.fd = fd
        return None

    def write_pid(self):
        os.ftruncate(self.fd, 0)
        os.lseek(self.fd, 0, os.SEEK_SET)
        os.write(self.fd, f"{os.getpid()}\n".encode())

    def check(self, log):
        try:
            same = os.stat(LOCK).st_ino == os.fstat(self.fd).st_ino
        except FileNotFoundError:
            same = False
        if same:
            return
        holder = self.take()
        if holder is not None:
            log(f"lock {LOCK} was replaced and is now held by pid {holder}; stopping, two feeds spoil the run")
            raise Stopped("a second injector")
        self.write_pid()
        log(f"lock {LOCK} was deleted or replaced; re-created it")


def detach(log_path):
    """New session, so closing the launching shell or its process group cannot stop the run."""
    child = os.fork()
    if child:
        print(f"detached as pid {child}; log {log_path}", flush=True)
        os._exit(0)
    os.setsid()
    stdin = os.open(os.devnull, os.O_RDONLY)
    out = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.dup2(stdin, 0)
    os.dup2(out, 1)
    os.dup2(out, 2)


def stop_on_signal(signum, _frame):
    raise Stopped(signal.Signals(signum).name)


def rendered_scale():
    """The time scale `render.py local` wrote; a render without the file is x1."""
    try:
        text = TIME_SCALE.read_text().strip()
    except FileNotFoundError:
        return 1
    return int(text) if text.isdigit() else None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Minutes are x1 minutes; every one is divided by the render's time scale.\n" + "\n".join(
            f"  {k:20} {d} (default {f:g}/{t:g} min)" for k, (d, f, t) in SCENARIOS.items()))
    parser.add_argument("scenario", choices=[*SCENARIOS, "suite"])
    parser.add_argument("--fault-minutes", type=float, help="single scenario only; default from the table")
    parser.add_argument("--total-minutes", type=float, help="single scenario only; default from the table")
    parser.add_argument("--only", help="suite only: comma-separated scenarios, in suite order")
    parser.add_argument("--lead-minutes", type=float,
                        help="healthy feed before the first scenario; suite then also waits up to 10 more "
                             "minutes for Grafana to show nothing pending or firing (default 0, suite 3)")
    parser.add_argument("--then-healthy-minutes", type=float,
                        help="healthy feed after each scenario, ending early once Grafana shows no rule "
                             "pending or firing (default 0, suite 15)")
    parser.add_argument("--time-scale", type=int,
                        help=f"must match the scale render.py local wrote to {TIME_SCALE} (the default)")
    parser.add_argument("--grafana-url", default="http://localhost:3300", help="'' to skip rule polling")
    parser.add_argument("--log", default=LOG, help=f"phase log, appended (default {LOG})")
    parser.add_argument("--detach", action="store_true", help="run in a new session, output to --log")
    parser.add_argument("--env", default="rehearsal")
    parser.add_argument("--endpoint", default="http://localhost:14318/otlp")
    parser.add_argument("--interval", type=float,
                        help=f"seconds between ticks, taken as given (default {TICK_SECONDS} divided by the time "
                             f"scale, at least {TICK_FLOOR_SECONDS})")
    args = parser.parse_args(argv)
    scale = rendered_scale()
    if scale is None or not 1 <= scale <= MAX_TIME_SCALE:
        parser.error(f"{TIME_SCALE} does not hold a time scale from 1 to {MAX_TIME_SCALE}; re-render")
    if args.time_scale is not None and args.time_scale != scale:
        parser.error(f"--time-scale {args.time_scale} does not match the render's x{scale} ({TIME_SCALE}); "
                     "re-render and restart Grafana, or drop the flag")
    interval = args.interval if args.interval is not None else max(TICK_FLOOR_SECONDS, TICK_SECONDS / scale)
    if urlsplit(args.endpoint).hostname not in LOOPBACK:
        parser.error("the injector only talks to the local rehearsal collector")
    if args.grafana_url and urlsplit(args.grafana_url).hostname not in LOOPBACK:
        parser.error("the injector only reads the local rehearsal Grafana")
    suite = args.scenario == "suite"
    if suite and (args.fault_minutes is not None or args.total_minutes is not None):
        parser.error("suite takes each scenario's minutes from the table; use --only to pick scenarios")
    if not suite and args.only:
        parser.error("--only applies to suite")
    names = [n.strip() for n in args.only.split(",")] if args.only else list(SCENARIOS)
    unknown = [n for n in names if n not in SCENARIOS]
    if unknown:
        parser.error(f"unknown scenarios: {', '.join(unknown)}")
    names = [n for n in SCENARIOS if n in names] if suite else [args.scenario]
    lead = args.lead_minutes if args.lead_minutes is not None else (3 if suite else 0)
    then = args.then_healthy_minutes if args.then_healthy_minutes is not None else (15 if suite else 0)

    others = other_injectors()
    if others is None:
        print("warning: could not list processes; relying on the lock file alone", file=sys.stderr)
    elif others:
        parser.error(f"another inject.py is running: {'; '.join(others)}; stop it first")
    lock = Lock()
    holder = lock.take()
    if holder is not None:
        parser.error(f"another inject.py is running (pid {holder}, lock {LOCK}); stop it first")
    if args.detach:
        detach(args.log)
    lock.write_pid()
    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(signum, stop_on_signal)

    log = Log(args.log, echo=not args.detach)
    emitter = Emitter(args.endpoint, args.env)
    feed = Feed(emitter, Rules(args.grafana_url, log), log, lock, interval, scale)
    marker = MARKER.read_text().strip() if MARKER.exists() else "none"
    log(f"start pid {os.getpid()} worker {emitter.worker} marker {marker} time scale x{scale} "
        f"tick {interval:g}s: {', '.join(names)}")
    try:
        feed.keep_healthy("lead-in", lead, lead + (10 if suite else 0))
        for name in names:
            _, fault, total = SCENARIOS[name]
            fault = fault if args.fault_minutes is None else args.fault_minutes
            total = total if args.total_minutes is None else args.total_minutes
            feed.scenario(name, fault, total)
            feed.keep_healthy(f"{name} gap", 0, then)
    except Stopped as reason:
        log(f"stopped by {reason}")
        return 1
    log("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
