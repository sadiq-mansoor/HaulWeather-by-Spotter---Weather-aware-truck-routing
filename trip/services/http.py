import math
import os
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar

import requests

AGENT = "HaulWeather/1.0 (educational road-weather prototype)"
request_deadline = ContextVar("request_deadline", default=None)
# Bound the number of concurrent provider requests regardless of worker or
# thread counts, so provider latency cannot exhaust all serving capacity.
PROVIDER_CONCURRENCY = int(os.getenv("PROVIDER_CONCURRENCY", "6"))
provider_slots = threading.BoundedSemaphore(PROVIDER_CONCURRENCY)


class ProviderError(Exception):
    pass


class ProviderBusyError(ProviderError):
    """Raised when provider capacity is exhausted; retried client-side."""


def finite_number(value):
    """Provider numbers must be real, finite values; booleans are not readings."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


@contextmanager
def request_budget(seconds=90):
    """Keep provider retries and queued batches within one request budget."""
    token = request_deadline.set(time.monotonic() + seconds)
    try:
        yield
    finally:
        request_deadline.reset(token)


def fetch(url, params, service, deadline=None):
    deadline = deadline if deadline is not None else request_deadline.get()
    if not provider_slots.acquire(timeout=5):
        raise ProviderBusyError(f"{service} is busy. Wait a moment and try again.")
    try:
        for attempt in range(2):
            remaining = deadline - time.monotonic() if deadline is not None else 14
            if remaining <= 0:
                raise ProviderError(
                    f"{service} took too long. Try again or use wider checkpoint spacing."
                )
            connect_timeout = min(4, remaining / 3)
            read_timeout = min(10, remaining - connect_timeout)
            try:
                response = requests.get(
                    url,
                    params=params,
                    timeout=(connect_timeout, read_timeout),
                    headers={"User-Agent": AGENT},
                )
                response.raise_for_status()
                return response.json()
            except (requests.Timeout, requests.ConnectionError) as exc:
                if attempt == 0:
                    continue
                raise ProviderError(f"{service} is unavailable. Try again shortly.") from exc
            except (requests.RequestException, ValueError) as exc:
                # Do not immediately retry rate limits or malformed responses.
                raise ProviderError(
                    f"{service} is unavailable or rate limited. Try again shortly."
                ) from exc
    finally:
        provider_slots.release()
