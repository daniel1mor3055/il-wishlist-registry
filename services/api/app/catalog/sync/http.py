"""Per-host gap: Shopify rate-limits products.json by IP."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
_ATTEMPTS = 5
_MAX_BACKOFF = 32.0
_MAX_RETRY_AFTER = 60.0
_MAX_BYTES = 20_000_000


class FetchError(Exception):
    pass


class RateLimitedError(FetchError):
    pass


class PoliteClient:
    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        min_interval: float = 1.0,
        sleeper: Callable[[float], None] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._client = httpx.Client(
            transport=transport,
            timeout=httpx.Timeout(30.0, connect=10.0),
            follow_redirects=True,
            trust_env=False,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": (
                    "application/json, text/javascript, application/xml, "
                    "text/xml;q=0.9, */*;q=0.8"
                ),
            },
        )
        self._min_interval = min_interval
        self._sleeper = sleeper or time.sleep
        self._clock = clock or time.monotonic
        self._ready: dict[str, float] = {}

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PoliteClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def get(self, url: str) -> httpx.Response:
        delay = 1.0
        response: httpx.Response | None = None
        last_error: FetchError | None = None
        for _attempt in range(_ATTEMPTS):
            self._pace(url)
            try:
                response = self._send(url)
            except httpx.HTTPError as exc:
                last_error = FetchError(str(exc))
                self._sleeper(delay)
                delay = min(delay * 2, _MAX_BACKOFF)
                continue
            if response.status_code == 429 or response.status_code >= 500:
                self._sleeper(_retry_after(response, delay))
                delay = min(delay * 2, _MAX_BACKOFF)
                continue
            return response
        if last_error is not None and response is None:
            raise last_error
        if response is None:
            raise FetchError(url)
        if response.status_code == 429:
            raise RateLimitedError(url)
        return response

    def _send(self, url: str) -> httpx.Response:
        response = self._client.get(url)
        final = (response.url.host or "").lower()
        expected = (urlsplit(url).hostname or "").lower()
        if final and expected and final != expected:
            raise FetchError("redirect left the chain host")
        if len(response.content) > _MAX_BYTES:
            raise FetchError("body too large")
        return response

    def _pace(self, url: str) -> None:
        host = (urlsplit(url).hostname or "").lower()
        now = self._clock()
        wait = self._ready.get(host, 0.0) - now
        if wait > 0:
            self._sleeper(wait)
            now = self._clock()
        gap = self._min_interval
        if gap > 0:
            gap += random.uniform(0, min(0.35, gap * 0.35))
        self._ready[host] = now + gap


def _retry_after(response: httpx.Response, delay: float) -> float:
    raw = response.headers.get("Retry-After")
    if not raw:
        return delay
    try:
        parsed = float(raw)
    except ValueError:
        return delay
    return min(max(parsed, 0.0), _MAX_RETRY_AFTER)
