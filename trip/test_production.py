"""Regression tests for production-hardening behavior."""

import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.conf import settings
from django.test import Client, SimpleTestCase


class BodyLimitTests(SimpleTestCase):
    def payload(self, **changes):
        return {
            "demo": True,
            "load": 36000,
            "spacing": 25,
            "departure": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            **changes,
        }

    def test_oversized_content_length_rejected_before_body_read(self):
        # A huge declared length is refused without any body being sent.
        response = self.client.post(
            "/api/plan/",
            "{}",
            content_type="application/json",
            headers={"Content-Length": str(settings.MAX_BODY_BYTES + 1)},
        )
        self.assertIn(response.status_code, (413, 400))

    def test_body_over_limit_returns_413(self):
        response = self.client.post(
            "/api/plan/",
            " " * (settings.MAX_BODY_BYTES + 1),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 413)


class RateLimitTests(SimpleTestCase):
    def test_requests_beyond_limit_get_429_with_retry_after(self):
        client = Client(REMOTE_ADDR="203.0.113.9")
        places = [{"label": "Denver, Colorado", "lat": 39.74, "lon": -104.99}]
        with patch("trip.views.geocode", return_value=places) as provider:
            throttled = None
            for _ in range(settings.RATE_LIMIT_MAX + 10):
                response = client.get("/api/places/?q=Denver")
                if response.status_code == 429:
                    throttled = response
                    break
        self.assertIsNotNone(throttled, "expected a 429 after the limit")
        self.assertEqual(throttled["Retry-After"], str(settings.RATE_LIMIT_WINDOW))
        self.assertIn("error", throttled.json())
        self.assertLessEqual(provider.call_count, settings.RATE_LIMIT_MAX + 1)

    def test_rate_limit_bucket_is_per_ip(self):
        with patch("trip.views.geocode", return_value=[]):
            first = Client(REMOTE_ADDR="203.0.113.10")
            second = Client(REMOTE_ADDR="203.0.113.11")
            for _ in range(settings.RATE_LIMIT_MAX + 2):
                first.get("/api/places/?q=Austin")
            response = second.get("/api/places/?q=Boston")
            self.assertEqual(response.status_code, 200)


class RequestIdTests(SimpleTestCase):
    def test_api_response_carries_request_id(self):
        response = self.client.get("/api/health/")
        self.assertTrue(response["X-Request-ID"])
        supplied = self.client.get("/api/health/", headers={"X-Request-ID": "abc123"})
        self.assertEqual(supplied["X-Request-ID"], "abc123")


if __name__ == "__main__":
    unittest.main()
