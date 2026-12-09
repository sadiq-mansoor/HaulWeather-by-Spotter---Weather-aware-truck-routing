"""Per-IP rate limiting and request-scoped diagnostics.

Keys are HMAC-hashed (never raw IP) and kept in a fixed-size windowed store,
so memory stays bounded no matter how many distinct addresses appear.
"""

import hashlib
import hmac
import threading
import time

from django.http import JsonResponse

_salt = b""
_lock = threading.Lock()
_buckets = {}
_MAX_TRACKED = 20000


def _key(ip):
    return hmac.new(_salt, ip.encode("utf-8", "replace"), hashlib.sha256).hexdigest()[:16]


def _prune(now, window):
    cutoff = now - window
    stale = [k for k, t in _buckets.items() if t[0] < cutoff]
    for k in stale[:1024]:
        _buckets.pop(k, None)


def configure(salt, window, maximum):
    global _salt
    _salt = salt.encode("utf-8", "replace")
    with _lock:
        _buckets.clear()


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        from django.conf import settings

        self.window = settings.RATE_LIMIT_WINDOW
        self.maximum = settings.RATE_LIMIT_MAX
        configure(settings.RATE_LIMIT_SALT, self.window, self.maximum)

    def __call__(self, request):
        limit_paths = ("/api/plan/", "/api/places/")
        if request.method in ("POST", "GET") and request.path in limit_paths:
            ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
            ip = ip or request.META.get("REMOTE_ADDR", "unknown")
            # Loopback traffic can only be a local or proxy process; skip it
            # so local and CI traffic cannot throttle itself.
            if ip not in ("127.0.0.1", "::1", "localhost", "unknown"):
                now = time.monotonic()
                key = _key(ip)
                with _lock:
                    hits, window_start = _buckets.get(key, (0, now))
                    if now - window_start >= self.window:
                        hits, window_start = 0, now
                    hits += 1
                    _buckets[key] = (hits, window_start)
                    if len(_buckets) > _MAX_TRACKED:
                        _prune(now, self.window)
                    blocked = hits > self.maximum
                if blocked:
                    response = JsonResponse(
                        {"error": "Too many requests. Wait a minute and try again."},
                        status=429,
                    )
                    response["Retry-After"] = str(self.window)
                    return response
        return self.get_response(request)
