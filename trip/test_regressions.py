"""Failure paths and acceptance cases from the weather-routing brief."""

import json
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.test import Client, SimpleTestCase

from .planner import MILE, checkpoints, demo_routes, evaluate, get_routes
from .providers import ProviderError, forecasts, geocode, osrm, read_weather


class ProviderTests(unittest.TestCase):
    def setUp(self):
        from django.core.cache import caches

        caches["weather"].clear()

    def tearDown(self):
        osrm.cache_clear()
        geocode.cache_clear()

    def test_invalid_weather_values_are_unknown(self):
        for invalid in (-1, float("nan"), float("inf"), True, "20", None):
            for field in ("wind_speed_10m", "rain", "showers", "snowfall"):
                with self.subTest(value=invalid, field=field):
                    block = {
                        key: [0, 0] for key in ("wind_speed_10m", "rain", "showers", "snowfall")
                    }
                    block[field][1] = invalid
                    self.assertIsNone(read_weather(({0: 0, 3600: 1}, block, "inch"), 1800))

    def test_forecast_cache_prevents_repeat_provider_calls(self):
        calls = []

        def fake_fetch(url, params, service, **kwargs):
            calls.append(params["latitude"])
            n = len(params["latitude"].split(","))
            block = {
                "utc_offset_seconds": 0,
                "hourly_units": {
                    "time": "unixtime",
                    "wind_gusts_10m": "mp/h",
                    "wind_speed_10m": "mph",
                    "rain": "inch",
                    "showers": "inch",
                    "snowfall": "inch",
                },
                "hourly": {
                    "time": [0],
                    "wind_speed_10m": [5],
                    "wind_gusts_10m": [8],
                    "rain": [0],
                    "showers": [0],
                    "snowfall": [0],
                },
            }
            return [dict(block) for _ in range(n)]

        points = [(39.74, -104.99), (41.14, -104.81)]
        with patch("trip.services.openmeteo.fetch", side_effect=fake_fetch):
            first = forecasts(points, 3)
            second = forecasts(points, 3)
        self.assertEqual(first, second)
        self.assertEqual(len(calls), 1)

    def test_weather_batch_failure_preserves_other_batches(self):
        coordinates = [(0, i) for i in range(51)]
        good = {
            "utc_offset_seconds": 0,
            "hourly_units": {
                "time": "unixtime",
                "wind_gusts_10m": "mp/h",
                "wind_speed_10m": "mp/h",
                "rain": "inch",
                "showers": "inch",
                "snowfall": "inch",
            },
            "hourly": {
                "time": [0],
                "wind_speed_10m": [5],
                "rain": [0],
                "showers": [0],
                "snowfall": [0],
            },
        }

        def fetch_batch(url, params, service, **kwargs):
            if "," in params["latitude"]:
                raise ProviderError("unavailable")
            return good

        with patch("trip.services.openmeteo.fetch", side_effect=fetch_batch):
            result = forecasts(coordinates, 3)
        self.assertEqual(list(result), [(0, 50)])

    def test_malformed_weather_batches_are_unknown(self):
        payloads = [
            None,
            "bad",
            [],
            [None],
            {"hourly_units": None},
            {
                "utc_offset_seconds": 0,
                "hourly_units": {
                    "time": "unixtime",
                    "wind_gusts_10m": "mp/h",
                    "wind_speed_10m": "km/h",
                },
            },
            {
                "utc_offset_seconds": 0,
                "hourly_units": {
                    "time": "unixtime",
                    "wind_gusts_10m": "mp/h",
                    "wind_speed_10m": "mph",
                    "rain": "inch",
                    "showers": "inch",
                    "snowfall": "inch",
                },
                "hourly": None,
            },
        ]
        for payload in payloads:
            with (
                self.subTest(payload=payload),
                patch("trip.services.openmeteo.fetch", return_value=payload),
            ):
                self.assertEqual(forecasts([(0, 0)], 3), {})

    def test_invalid_routing_payloads_raise_controlled_errors(self):
        for payload in (
            None,
            [],
            {"code": "Error"},
            {"code": "Ok", "routes": [None]},
            {"code": "Ok", "routes": [{"distance": float("nan")}]},
        ):
            with (
                self.subTest(payload=payload),
                patch("trip.services.osrm.fetch", return_value=payload),
                patch("trip.services.osrm.time.sleep"),
            ):
                with self.assertRaises(ProviderError):
                    osrm(((0, 0), (1, 1)), 3)

    def test_no_route_response_is_a_valid_empty_result(self):
        with (
            patch("trip.services.osrm.fetch", return_value={"code": "NoRoute"}),
            patch("trip.services.osrm.time.sleep"),
        ):
            self.assertEqual(osrm(((0, 0), (1, 1)), 3)["routes"], [])

    def test_coordinates_bypass_geocoding_and_validate_range(self):
        with patch(
            "trip.services.geocode.fetch",
            side_effect=AssertionError("coordinates need no network"),
        ):
            self.assertEqual(geocode("39.74, -104.99")[0]["lat"], 39.74)
            for text in ("nan, 0", "86, 0", "0, 181"):
                with self.assertRaises(ValueError):
                    geocode(text)

    def test_bad_geocoding_payload_is_controlled(self):
        with patch("trip.services.geocode.fetch", return_value=[]):
            with self.assertRaises(ProviderError):
                geocode("Denver")


class PlannerRegressionTests(unittest.TestCase):
    def test_invalid_annotations_fall_back_to_distance(self):
        for annotation in (
            None,
            {"distance": None},
            {"distance": ["bad"] * 4, "duration": [1] * 4},
        ):
            route = demo_routes()[0][0]
            route["legs"] = [{"annotation": annotation}]
            points, precise = checkpoints(route, 25)
            self.assertFalse(precise)
            self.assertAlmostEqual(points[-1]["elapsed"], route["duration"])

    def test_missing_forecast_never_produces_a_recommendation(self):
        now = datetime.now(UTC)
        result = evaluate(demo_routes(), now, 36000, 25, forecast_loader=lambda *args: {}, now=now)
        self.assertIsNone(result["recommended"])
        for route in result["routes"]:
            self.assertAlmostEqual(route["summary"]["unknownMiles"], route["mile"])
            self.assertIsNone(route["summary"]["averageRisk"])

    def test_heatmap_starts_at_now_and_contains_49_frames(self):
        from .corridor import heatmap

        start = datetime(2026, 12, 6, 12, 37, tzinfo=UTC)
        result = evaluate(
            demo_routes(), start + timedelta(hours=6), 36000, 25, demo=True, now=start
        )
        self.assertEqual(result["heatStart"], "2026-12-06T12:37:00Z")
        self.assertTrue(
            all(
                len(cell["risk"]) == 49
                for cell in heatmap(demo_routes(), start.timestamp(), 36000, "example")
            )
        )

    def test_duplicate_routes_are_not_fabricated_into_three_options(self):
        route = demo_routes()[0][0]
        with patch(
            "trip.planner.osrm",
            side_effect=[{"routes": [route, route, route]}, ProviderError("offline")],
        ):
            result = get_routes(
                tuple(route["geometry"]["coordinates"][0]),
                tuple(route["geometry"]["coordinates"][-1]),
            )
        self.assertEqual(len(result), 1)

    def test_route_mileage_is_fully_accounted_for_at_each_spacing(self):
        for spacing in (10, 25, 50):
            result = evaluate(demo_routes(), datetime.now(UTC), 36000, spacing, demo=True)
            for route in result["routes"]:
                self.assertAlmostEqual(
                    sum(route["summary"]["riskMiles"]) + route["summary"]["unknownMiles"],
                    route["mile"],
                )
                self.assertEqual(route["points"][0]["mile"], 0)
                self.assertAlmostEqual(route["points"][-1]["mile"], route["mile"])

    def test_checkpoint_limit_rejects_unbounded_work(self):
        route = demo_routes()[0][0]
        route["distance"] = 6000 * MILE
        with self.assertRaisesRegex(ValueError, "too long"):
            evaluate([(route, False)], datetime.now(UTC), 0, 10, demo=True)


class ApiRegressionTests(SimpleTestCase):
    def payload(self, **changes):
        return {
            "demo": True,
            "load": 36000,
            "spacing": 25,
            "departure": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            **changes,
        }

    def test_invalid_payloads_return_json_errors(self):
        for payload in (
            [],
            None,
            True,
            {},
            self.payload(load=True),
            self.payload(load="nan"),
            self.payload(load=-1),
            self.payload(load=250001),
            self.payload(spacing=True),
            self.payload(spacing=25.0),
            self.payload(departure="2026-12-06T12:00:00"),
            self.payload(departure=(datetime.now(UTC) + timedelta(days=14)).isoformat()),
            self.payload(departure=(datetime.now(UTC) - timedelta(hours=1)).isoformat()),
        ):
            with self.subTest(payload=payload):
                response = self.client.post(
                    "/api/plan/", json.dumps(payload), content_type="application/json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json())

    def test_methods_content_type_size_and_malformed_json(self):
        self.assertEqual(self.client.get("/api/plan/").status_code, 405)
        self.assertEqual(self.client.post("/api/places/").status_code, 405)
        self.assertEqual(
            self.client.post("/api/plan/", "bad", content_type="text/plain").status_code,
            415,
        )
        self.assertEqual(
            self.client.post("/api/plan/", "{", content_type="application/json").status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/plan/", " " * 8193, content_type="application/json").status_code,
            413,
        )

    def test_identical_endpoints_do_not_call_routing(self):
        with patch("trip.views.get_routes") as provider:
            response = self.client.post(
                "/api/plan/",
                self.payload(
                    demo=False,
                    origin={"lat": 0, "lon": 0},
                    destination={"lat": 0, "lon": 0},
                ),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 400)
        provider.assert_not_called()

    def test_provider_failure_is_a_readable_502(self):
        with patch("trip.views.get_routes", side_effect=ProviderError("Routing unavailable")):
            response = self.client.post(
                "/api/plan/",
                self.payload(
                    demo=False,
                    origin={"lat": 0, "lon": 0},
                    destination={"lat": 1, "lon": 1},
                ),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "Routing unavailable")

    def test_csrf_cookie_allows_same_origin_post(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/api/csrf/")
        response = client.post(
            "/api/plan/",
            self.payload(),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        self.assertEqual(response.status_code, 200)


class RequestBudgetTests(unittest.TestCase):
    def test_transient_timeout_is_retried_once(self):
        from unittest.mock import Mock

        import requests

        from .providers import fetch

        response = Mock()
        response.json.return_value = {"ok": True}
        with patch(
            "trip.services.http.requests.get", side_effect=[requests.Timeout(), response]
        ) as call:
            self.assertEqual(fetch("https://example.test", {}, "Weather"), {"ok": True})
        self.assertEqual(call.call_count, 2)

    def test_rate_limit_is_not_immediately_retried(self):
        from unittest.mock import Mock

        import requests

        from .providers import fetch

        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("429")
        with patch("trip.services.http.requests.get", return_value=response) as call:
            with self.assertRaises(ProviderError):
                fetch("https://example.test", {}, "Weather")
        self.assertEqual(call.call_count, 1)

    def test_expired_request_budget_does_not_make_network_call(self):
        from .providers import fetch, request_budget

        with request_budget(-1), patch("trip.services.http.requests.get") as call:
            with self.assertRaises(ProviderError):
                fetch("https://example.test", {}, "Weather")
        call.assert_not_called()

    def test_forecast_workers_inherit_the_budget(self):
        from .providers import request_budget

        with request_budget(-1), patch("trip.services.http.requests.get") as call:
            self.assertEqual(forecasts([(0, 0)], 3), {})
        call.assert_not_called()
