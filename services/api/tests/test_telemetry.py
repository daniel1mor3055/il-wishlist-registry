"""OTLP telemetry (D76): inert without config, finite labels, no PII, never a failed request."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import requests
from fastapi.testclient import TestClient
from opentelemetry.sdk.logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from requests.structures import CaseInsensitiveDict
from sqlalchemy.orm import Session

from app import ops_snapshot, telemetry
from app.config import get_settings
from app.db import get_session
from app.identity import mail
from app.identity.models import MailSend
from app.main import app
from app.ops_snapshot import CHAIN_SLUGS
from app.sync.models import CatalogSyncRun
from app.telemetry import Snapshot

ENDPOINT = "http://127.0.0.1:9/otlp"
HTTPS = "https://otlp.example.invalid/otlp"
AUTH = "Basic dGVzdDpzZWNyZXQtYXV0aA=="
SLUG = "private-slug-7f3a"
ITEM = "6f1c1b7e-0b7a-4a8e-9a43-2f1d8f9a1c55"
GUEST = "0d5e8a52-91a4-4bd5-8f3e-4b1d2c3a4f99"
PII = (
    SLUG,
    ITEM,
    GUEST,
    "secret-idem-key",
    "203.0.113.9",
    "noa@example.com",
    "private-message",
    "private-query",
    "secret-token",
    "dGVzdDpzZWNyZXQtYXV0aA",
    "127.0.0.1:9",
)
OPERATIONS = {"guest_write", "auth", "catalog", "owner", "guest_read", "other"}
STATUS_CLASSES = {"2xx", "3xx", "4xx", "5xx", "429"}


def _logs(sink: InMemoryLogRecordExporter) -> list[Any]:
    return [item.log_record for item in sink.get_finished_logs()]


def _fake_snapshot() -> Snapshot:
    return Snapshot(
        mail_budget_ratio=0.25,
        catalog_last_success={"shilav": 1_700_000_000.0, "motsetsim": 0.0},
        catalog_last_failed={"shilav": 0, "motsetsim": 1},
    )


@pytest.fixture(autouse=True)
def otlp_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REGISTRY_OTLP_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("REGISTRY_OTLP_AUTHORIZATION", AUTH)


@pytest.fixture
def api(session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setattr(get_settings(), "internal_api_key", "")
    app.dependency_overrides[get_session] = lambda: session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@contextmanager
def _enabled(
    read: Callable[[], Snapshot] = _fake_snapshot,
) -> Iterator[tuple[InMemoryMetricReader, InMemoryLogRecordExporter]]:
    reader = InMemoryMetricReader()
    sink = InMemoryLogRecordExporter()
    with telemetry.running(read, reader=reader, processor=SimpleLogRecordProcessor(sink)):
        assert telemetry._signals is not None
        yield reader, sink


def _points(reader: InMemoryMetricReader) -> dict[str, list[Any]]:
    points: dict[str, list[Any]] = {}
    data = reader.get_metrics_data()
    for resource in data.resource_metrics if data else ():
        for scope in resource.scope_metrics:
            for metric in scope.metrics:
                points.setdefault(metric.name, []).extend(metric.data.data_points)
    return points


def _requests(reader: InMemoryMetricReader) -> dict[tuple[str, str], int]:
    return {
        (point.attributes["operation"], point.attributes["status_class"]): point.value
        for point in _points(reader).get("registry_requests_total", [])
    }


def _assert_finite(reader: InMemoryMetricReader) -> None:
    allowed = {
        "environment": {get_settings().app_env},
        "worker": {str(os.getpid())},
        "operation": OPERATIONS,
        "status_class": STATUS_CLASSES,
        "kind": {"login", "invite"},
        "outcome": {"accepted", "failed"},
        "chain": set(CHAIN_SLUGS),
    }
    for name, points in _points(reader).items():
        assert name.startswith("registry_")
        for point in points:
            attributes = dict(point.attributes)
            assert {"environment", "worker"} <= attributes.keys()
            for key, value in attributes.items():
                assert value in allowed[key], (name, key)


def _assert_no_pii(reader: InMemoryMetricReader, sink: InMemoryLogRecordExporter) -> None:
    data = reader.get_metrics_data()
    exported = data.to_json() if data else ""
    exported += json.dumps(
        [[str(record.body), dict(record.attributes or {})] for record in _logs(sink)]
    )
    for marker in PII:
        assert marker not in exported


def _reserve(client: TestClient) -> Any:
    return client.post(
        f"/api/v1/public/registries/{SLUG}/items/{ITEM}/reservations?q=private-query",
        headers={
            "X-Guest-Id": GUEST,
            "Idempotency-Key": "secret-idem-key",
            "X-Client-IP": "203.0.113.9",
        },
    )


@pytest.mark.parametrize(
    ("endpoint", "auth"),
    [
        (None, None),
        (HTTPS, None),
        (None, AUTH),
        ("http://otlp.example.invalid/otlp", AUTH),
        ("https://otlp.example.invalid/v1", AUTH),
        ("https://user:pass@otlp.example.invalid/otlp", AUTH),
        (HTTPS, "Bearer x"),
    ],
)
def test_disabled_mode_creates_nothing(
    endpoint: str | None, auth: str | None, api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = {"REGISTRY_OTLP_ENDPOINT": endpoint, "REGISTRY_OTLP_AUTHORIZATION": auth}
    for key, value in env.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    created: list[str] = []
    for name in ("MeterProvider", "LoggerProvider", "OTLPMetricExporter", "OTLPLogExporter"):
        monkeypatch.setattr(telemetry, name, lambda *_, _n=name, **__: created.append(_n))
    reads: list[int] = []

    with telemetry.running(lambda: reads.append(1) or _fake_snapshot()):
        assert telemetry._signals is None
        assert api.get(f"/api/v1/public/registries/{SLUG}").status_code == 404
        telemetry.record_mail("login", False)

    assert created == []
    assert reads == []
    assert telemetry._signals is None


def test_requests_are_counted_by_route_template_with_finite_labels(api: TestClient) -> None:
    registry = f"/api/v1/public/registries/{SLUG}"
    with _enabled() as (reader, sink):
        assert api.get("/health").status_code == 200
        assert api.get(f"{registry}?q=private-query").status_code == 404
        assert api.post(f"{registry}/items/{ITEM}/reservations").status_code == 422
        assert api.get("/api/v1/me/registry").status_code == 401
        assert api.post("/api/v1/auth/session", json={}).status_code == 422
        assert api.get(f"/{SLUG}/private-query").status_code == 404
        assert api.put(registry).status_code == 405

        assert _requests(reader) == {
            ("guest_read", "4xx"): 1,
            ("guest_write", "4xx"): 1,
            ("owner", "4xx"): 1,
            ("auth", "4xx"): 1,
            ("other", "4xx"): 2,
        }
        durations = _points(reader)["registry_request_duration_seconds"]
        assert {point.attributes["operation"] for point in durations} == {
            "guest_read",
            "guest_write",
            "owner",
            "auth",
            "other",
        }
        assert all("status_class" not in point.attributes for point in durations)
        assert _logs(sink) == []
        _assert_finite(reader)
        _assert_no_pii(reader, sink)

        resource = reader.get_metrics_data().resource_metrics[0].resource.attributes
        assert resource["service.name"] == "registry-api"
        assert resource["deployment.environment.name"] == get_settings().app_env


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (200, "2xx"),
        (204, "2xx"),
        (302, "3xx"),
        (404, "4xx"),
        (429, "429"),
        (500, "5xx"),
        (503, "5xx"),
    ],
)
def test_status_classes(status: int, expected: str) -> None:
    assert telemetry._status_class(status) == expected


def test_uncaught_guest_write_is_5xx_reraised_unchanged_and_logged_by_code_only(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = RuntimeError("private-message noa@example.com")

    def explode(*_: Any, **__: Any) -> None:
        raise error

    monkeypatch.setattr("app.gifting.router.reserve_item", explode)
    with _enabled() as (reader, sink):
        with pytest.raises(RuntimeError) as raised:
            _reserve(api)
        assert raised.value is error

        assert _requests(reader) == {("guest_write", "5xx"): 1}
        [record] = _logs(sink)
        assert record.body == "guest_write_failed"
        assert dict(record.attributes).keys() == {
            "environment",
            "worker",
            "operation",
            "status_class",
        }
        _assert_finite(reader)
        _assert_no_pii(reader, sink)


def test_other_5xx_is_api_request_failed(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*_: Any, **__: Any) -> None:
        raise RuntimeError("private-message noa@example.com")

    monkeypatch.setattr("app.identity.router.request_magic_link", explode)
    client = TestClient(app, raise_server_exceptions=False)
    with _enabled() as (reader, sink):
        response = client.post("/api/v1/auth/magic-link", json={"email": "noa@example.com"})
        assert response.status_code == 500

        assert _requests(reader) == {("auth", "5xx"): 1}
        assert [record.body for record in _logs(sink)] == ["api_request_failed"]
        _assert_no_pii(reader, sink)


def test_mail_counts_the_real_send_result(monkeypatch: pytest.MonkeyPatch) -> None:
    results = iter([True, False])
    monkeypatch.setattr(mail, "_deliver", lambda **_: next(results))
    with _enabled() as (reader, sink):
        assert mail.send_magic_link(to="noa@example.com", link="https://x.test/?t=secret-token")
        assert not mail.send_partner_invite(
            to="noa@example.com", link="https://x.test/?t=secret-token", names="private-message"
        )

        counts = {
            (point.attributes["kind"], point.attributes["outcome"]): point.value
            for point in _points(reader)["registry_mail_total"]
        }
        assert counts == {("login", "accepted"): 1, ("invite", "failed"): 1}
        [record] = _logs(sink)
        assert record.body == "mail_failed"
        assert record.attributes["kind"] == "invite"
        _assert_finite(reader)
        _assert_no_pii(reader, sink)


def test_snapshot_gauges_share_one_read_per_collection() -> None:
    reads: list[int] = []

    def read() -> Snapshot:
        reads.append(1)
        return _fake_snapshot()

    with _enabled(read) as (reader, _):
        points = _points(reader)
        assert len(reads) == 1

        def values(name: str) -> dict[str | None, float]:
            return {point.attributes.get("chain"): point.value for point in points[name]}

        assert values("registry_heartbeat") == {None: 1}
        assert values("registry_snapshot_ok") == {None: 1}
        assert values("registry_mail_budget_ratio") == {None: 0.25}
        assert values("registry_catalog_last_success_timestamp_seconds") == {
            "shilav": 1_700_000_000.0,
            "motsetsim": 0.0,
        }
        assert values("registry_catalog_last_run_failed") == {"shilav": 0, "motsetsim": 1}
        _assert_finite(reader)


def test_a_failed_snapshot_reports_not_ok_and_keeps_the_heartbeat() -> None:
    def read() -> Snapshot:
        raise RuntimeError("SELECT private-message")

    with _enabled(read) as (reader, sink):
        points = _points(reader)
        assert [point.value for point in points["registry_heartbeat"]] == [1]
        assert [point.value for point in points["registry_snapshot_ok"]] == [0]
        for name in (
            "registry_mail_budget_ratio",
            "registry_catalog_last_success_timestamp_seconds",
            "registry_catalog_last_run_failed",
        ):
            assert not points.get(name)
        _assert_no_pii(reader, sink)


@pytest.mark.parametrize("failure", ["refused", "unreachable"])
def test_exporter_failure_never_breaks_a_request(
    failure: str, api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(telemetry, "EXPORT_TIMEOUT_S", 1)
    monkeypatch.setattr(telemetry, "SHUTDOWN_S", 2)
    calls: list[str] = []

    def request(self: requests.Session, method: str, url: str, **kwargs: Any) -> Any:
        assert isinstance(self, telemetry._Session)
        headers = CaseInsensitiveDict(self.headers)
        headers.update(kwargs.get("headers") or {})
        assert headers["Authorization"] == AUTH
        assert kwargs["allow_redirects"] is False
        calls.append(url)
        if failure == "unreachable":
            raise requests.ConnectionError("no route")
        response = requests.Response()
        response.status_code = 503
        return response

    monkeypatch.setattr(requests.Session, "request", request)
    with telemetry.running(_fake_snapshot):
        signals = telemetry._signals
        assert signals is not None
        assert api.get(f"/api/v1/public/registries/{SLUG}").status_code == 404
        telemetry.record_mail("login", False)
        signals.meters.force_flush(timeout_millis=3_000)
        signals.logs.force_flush(timeout_millis=3_000)
        assert api.get(f"/api/v1/public/registries/{SLUG}").status_code == 404
        started = time.monotonic()

    assert time.monotonic() - started < telemetry.SHUTDOWN_S + 1
    assert f"{ENDPOINT}/v1/metrics" in calls
    assert f"{ENDPOINT}/v1/logs" in calls


def test_a_redirect_is_not_followed_and_fails_the_export(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def request(self: requests.Session, method: str, url: str, **kwargs: Any) -> Any:
        seen.update(kwargs)
        response = requests.Response()
        response.status_code = 302
        return response

    monkeypatch.setattr(requests.Session, "request", request)
    with pytest.raises(RuntimeError, match="otlp_export_refused_302"):
        telemetry._Session().request("POST", f"{ENDPOINT}/v1/metrics", allow_redirects=True)
    assert seen["allow_redirects"] is False


def test_d70_internal_key_still_gates_and_counts_as_other(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "internal_api_key", "k" * 32)
    with _enabled() as (reader, _):
        response = api.get(f"/api/v1/public/registries/{SLUG}")
        assert response.status_code == 404
        assert response.json() == {"detail": "Not Found"}
        assert api.get("/health").status_code == 200

        assert _requests(reader) == {("other", "4xx"): 1}


def test_ops_snapshot_reads_budget_and_latest_run_per_chain(session: Session) -> None:
    assert ops_snapshot.snapshot(session, 0).mail_budget_ratio is None
    before = ops_snapshot.snapshot(session, 50).mail_budget_ratio or 0.0

    later = datetime.now(UTC) + timedelta(days=3650)
    first, second = CHAIN_SLUGS[:2]
    rows = [
        (first, later, None),
        (first, later + timedelta(hours=1), "private-message"),
        (second, later - timedelta(hours=1), "private-message"),
        (second, later, None),
    ]
    for chain, finished, error in rows:
        session.add(
            CatalogSyncRun(
                chain_slug=chain,
                mode="full",
                started_at=finished - timedelta(minutes=5),
                finished_at=finished,
                error=error,
            )
        )
    session.add_all(MailSend(kind="login", recipient=f"t{n}@example.com") for n in range(5))
    session.flush()

    result = ops_snapshot.snapshot(session, 50)

    assert result.mail_budget_ratio == pytest.approx(before + 5 / 50)
    assert result.catalog_last_success.keys() == set(CHAIN_SLUGS)
    assert result.catalog_last_failed.keys() == set(CHAIN_SLUGS)
    assert result.catalog_last_success[first] == pytest.approx(later.timestamp())
    assert result.catalog_last_failed[first] == 1
    assert result.catalog_last_success[second] == pytest.approx(later.timestamp())
    assert result.catalog_last_failed[second] == 0
