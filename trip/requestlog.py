"""Attach a request ID and log provider timing for every API request."""

import logging
import time
import uuid

logger = logging.getLogger("trip.request")

_HEADER = "X-Request-ID"


class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get(_HEADER) or uuid.uuid4().hex[:12]
        started = time.monotonic()
        response = self.get_response(request)
        duration_ms = round((time.monotonic() - started) * 1000, 1)
        response[_HEADER] = request_id
        if request.path.startswith("/api/"):
            extra = {"request_id": request_id}
            logger.info(
                "%s %s %s %.1fms",
                request.method,
                request.path,
                response.status_code,
                duration_ms,
                extra=extra,
            )
        return response
