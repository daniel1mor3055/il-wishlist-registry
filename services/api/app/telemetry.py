"""OTLP metrics and coded error logs for Grafana; inert unless both REGISTRY_OTLP_* are set."""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from math import inf
from threading import Lock, Thread
from time import monotonic, time_ns
from typing import TYPE_CHECKING, Literal
from urllib.parse import urlsplit

import requests
from opentelemetry._logs import LogRecord, SeverityNumber
from opentelemetry.exporter.otlp.proto.http import Compression
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.metrics import CallbackOptions, Observation
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricReader, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings

if TYPE_CHECKING:
    from opentelemetry.sdk._logs import LogRecordProcessor

log = logging.getLogger(__name__)

EXPORT_INTERVAL_MS = 60_000
EXPORT_TIMEOUT_S = 5
SHUTDOWN_S = 5
SNAPSHOT_REUSE_S = 10
DURATION_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
LOOPBACK = ("localhost", "127.0.0.1", "::1")
PREFIXES = (("/api/v1/auth/", "auth"), ("/api/v1/catalog/", "catalog"), ("/api/v1/me/", "owner"))


@dataclass(frozen=True)
class Snapshot:
    mail_budget_ratio: float | None
    catalog_last_success: dict[str, float]
    catalog_last_failed: dict[str, int]


class _Snapshots:
    """All gauge callbacks of one collection share a single read."""

    def __init__(self, read: Callable[[], Snapshot]) -> None:
        self._read = read
        self._lock = Lock()
        self._at = -inf
        self._value: Snapshot | None = None

    def get(self) -> Snapshot | None:
        with self._lock:
            if monotonic() - self._at > SNAPSHOT_REUSE_S:
                self._at = monotonic()
                try:
                    self._value = self._read()
                except Exception:
                    self._value = None
            return self._value


class _Session(requests.Session):
    def __init__(self) -> None:
        super().__init__()
        # No proxy env and no netrc, which would replace the Authorization header.
        self.trust_env = False

    def post(self, url, data=None, json=None, **kwargs):
        kwargs["allow_redirects"] = False
        response = super().post(url, data=data, json=json, **kwargs)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f"otlp_export_refused_{response.status_code}")
        return response


def _operation(scope: Scope) -> str:
    route = scope.get("route")
    path = getattr(route, "path", None)
    method = scope.get("method", "")
    if not isinstance(path, str) or method not in getattr(route, "methods", ()):
        return "other"
    if path.startswith("/api/v1/public/"):
        return "guest_read" if method in ("GET", "HEAD") else "guest_write"
    for prefix, operation in PREFIXES:
        if path.startswith(prefix):
            return operation
    return "other"


def _status_class(status: int) -> str:
    if status == 429:
        return "429"
    return f"{status // 100}xx" if 200 <= status < 600 else "5xx"


class _Signals:
    def __init__(
        self,
        labels: dict[str, str],
        meters: MeterProvider,
        logs: LoggerProvider,
        read: Callable[[], Snapshot],
    ) -> None:
        self.labels = labels
        self.meters = meters
        self.logs = logs
        self._logger = logs.get_logger("registry-api")
        meter = meters.get_meter("registry-api")
        self._requests = meter.create_counter("registry_requests_total")
        self._duration = meter.create_histogram(
            "registry_request_duration_seconds",
            explicit_bucket_boundaries_advisory=DURATION_BUCKETS,
        )
        self._mail = meter.create_counter("registry_mail_total")
        snapshots = _Snapshots(read)

        def heartbeat(_: CallbackOptions) -> list[Observation]:
            return [Observation(1, labels)]

        def snapshot_ok(_: CallbackOptions) -> list[Observation]:
            return [Observation(int(snapshots.get() is not None), labels)]

        def budget(_: CallbackOptions) -> list[Observation]:
            snapshot = snapshots.get()
            if snapshot is None or snapshot.mail_budget_ratio is None:
                return []
            return [Observation(snapshot.mail_budget_ratio, labels)]

        def per_chain(
            pick: Callable[[Snapshot], dict[str, float] | dict[str, int]],
        ) -> Callable[[CallbackOptions], list[Observation]]:
            def observe(_: CallbackOptions) -> list[Observation]:
                snapshot = snapshots.get()
                if snapshot is None:
                    return []
                return [
                    Observation(value, {**labels, "chain": chain})
                    for chain, value in pick(snapshot).items()
                ]

            return observe

        meter.create_observable_gauge("registry_heartbeat", [heartbeat])
        meter.create_observable_gauge("registry_snapshot_ok", [snapshot_ok])
        meter.create_observable_gauge("registry_mail_budget_ratio", [budget])
        meter.create_observable_gauge(
            "registry_catalog_last_success_timestamp_seconds",
            [per_chain(lambda snapshot: snapshot.catalog_last_success)],
        )
        meter.create_observable_gauge(
            "registry_catalog_last_run_failed",
            [per_chain(lambda snapshot: snapshot.catalog_last_failed)],
        )

    def error(self, event: str, labels: dict[str, str]) -> None:
        self._logger.emit(
            LogRecord(
                timestamp=time_ns(),
                severity_text="ERROR",
                severity_number=SeverityNumber.ERROR,
                body=event,
                attributes=labels,
            )
        )

    def request(self, scope: Scope, status: int, seconds: float) -> None:
        with suppress(Exception):
            operation = _operation(scope)
            status_class = _status_class(status)
            self._duration.record(seconds, {**self.labels, "operation": operation})
            labels = {**self.labels, "operation": operation, "status_class": status_class}
            self._requests.add(1, labels)
            if status_class == "5xx":
                guest = operation == "guest_write"
                self.error("guest_write_failed" if guest else "api_request_failed", labels)

    def mail(self, kind: str, accepted: bool) -> None:
        with suppress(Exception):
            labels = {**self.labels, "kind": kind, "outcome": "accepted" if accepted else "failed"}
            self._mail.add(1, labels)
            if not accepted:
                self.error("mail_failed", labels)

    def shutdown(self) -> None:
        def close() -> None:
            with suppress(Exception):
                self.meters.shutdown(timeout_millis=SHUTDOWN_S * 1000)
            with suppress(Exception):
                self.logs.shutdown()

        # Log shutdown has no deadline of its own; the join bounds both flushes.
        worker = Thread(target=close, name="otlp-shutdown", daemon=True)
        worker.start()
        worker.join(timeout=SHUTDOWN_S)


_signals: _Signals | None = None


def record_mail(kind: Literal["login", "invite"], accepted: bool) -> None:
    signals = _signals
    if signals is not None and kind in ("login", "invite"):
        signals.mail(kind, accepted)


class RequestMetrics:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        signals = _signals
        if signals is None or scope["type"] != "http" or scope["path"].startswith("/health"):
            await self.app(scope, receive, send)
            return
        started = monotonic()
        status: int | None = None

        async def capture(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        except Exception:
            status = 500
            raise
        finally:
            if status is not None:
                signals.request(scope, status, monotonic() - started)


def _target() -> tuple[str, str] | None:
    base = os.environ.get("REGISTRY_OTLP_ENDPOINT", "").strip().rstrip("/")
    auth = os.environ.get("REGISTRY_OTLP_AUTHORIZATION", "").strip()
    if not base or not auth:
        return None
    url = urlsplit(base)
    loopback = url.scheme == "http" and url.hostname in LOOPBACK
    if (
        (url.scheme != "https" and not loopback)
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or not url.path.endswith("/otlp")
        or not re.fullmatch(r"Basic [A-Za-z0-9+/]+=*", auth)
    ):
        log.warning("otlp telemetry disabled: endpoint or authorization rejected")
        return None
    return base, auth


def _start(
    target: tuple[str, str],
    read: Callable[[], Snapshot],
    reader: MetricReader | None,
    processor: LogRecordProcessor | None,
) -> _Signals:
    base, auth = target
    environment = get_settings().app_env
    worker = str(os.getpid())
    resource = Resource(
        {
            "service.name": "registry-api",
            "service.instance.id": worker,
            "deployment.environment.name": environment,
        }
    )
    options = {
        "headers": {"Authorization": auth},
        "timeout": EXPORT_TIMEOUT_S,
        "compression": Compression.Gzip,
    }
    if reader is None:
        exporter = OTLPMetricExporter(
            endpoint=f"{base}/v1/metrics", session=_Session(), **options
        )
        reader = PeriodicExportingMetricReader(
            exporter,
            export_interval_millis=EXPORT_INTERVAL_MS,
            export_timeout_millis=EXPORT_TIMEOUT_S * 1000,
        )
    if processor is None:
        processor = BatchLogRecordProcessor(
            OTLPLogExporter(endpoint=f"{base}/v1/logs", session=_Session(), **options),
            schedule_delay_millis=5_000,
            max_queue_size=512,
            max_export_batch_size=128,
            export_timeout_millis=EXPORT_TIMEOUT_S * 1000,
        )
    meters = MeterProvider(metric_readers=[reader], resource=resource, shutdown_on_exit=False)
    logs = LoggerProvider(resource=resource, shutdown_on_exit=False)
    logs.add_log_record_processor(processor)
    return _Signals({"environment": environment, "worker": worker}, meters, logs, read)


@contextmanager
def running(
    read: Callable[[], Snapshot],
    *,
    reader: MetricReader | None = None,
    processor: LogRecordProcessor | None = None,
) -> Iterator[None]:
    """Per-worker telemetry; `reader` and `processor` replace the OTLP exporters in tests."""
    global _signals
    target = _target()
    if target is None:
        yield
        return
    try:
        _signals = _start(target, read, reader, processor)
    except Exception:
        log.warning("otlp telemetry failed to start")
        _signals = None
    try:
        yield
    finally:
        signals, _signals = _signals, None
        if signals is not None:
            signals.shutdown()
