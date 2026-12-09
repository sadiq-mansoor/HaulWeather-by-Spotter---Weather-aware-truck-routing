import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.test import Client, SimpleTestCase

from .planner import MILE, checkpoints, demo_routes, evaluate, get_routes
from .providers import read_weather
from .risk import level, recommend, summarize


class RiskTests(unittest.TestCase):
    def test_wind_edges(self):
        for x, v in (
            (24.999, 0),
            (25, 1),
            (34.999, 1),
            (35, 2),
            (44.999, 2),
            (45, 3),
            (54.999, 3),
            (55, 4),
        ):
            self.assertEqual(level(x, 0, 0, 0), v)

    def test_rain_edges(self):
        for x, v in (
            (0.0999, 0),
            (0.10, 1),
            (0.2499, 1),
            (0.25, 2),
            (0.4999, 2),
            (0.5, 3),
            (1, 3),
            (1.0001, 4),
        ):
            self.assertEqual(level(0, x, 0, 0), v)

    def test_snow_edges(self):
        for x, v in (
            (0.4999, 0),
            (0.5, 1),
            (0.9999, 1),
            (1, 2),
            (1.9999, 2),
            (2, 3),
            (3, 3),
            (3.0001, 4),
        ):
            self.assertEqual(level(0, 0, x, 0), v)

    def test_load_edges(self):
        for wind, lb, r in (
            (35, 40000, 2),
            (35, 40000.01, 3),
            (44.99, 40001, 3),
            (45, 30000, 3),
            (45, 30000.01, 4),
            (54.999, 30001, 4),
            (55, 0, 4),
            (34.999, 100000, 1),
        ):
            self.assertEqual(level(wind, 0, 0, lb), r)

    def test_highest_condition_and_missing(self):
        self.assertEqual(level(35, 0.02, 2.3, 20000), 3)
        self.assertIsNone(level(None, 0, 0, 20000))
        self.assertIsNone(level(20, 0, float("nan"), 20000))

    def test_reason_names_active_conditions(self):
        from .risk import reason

        self.assertEqual(reason(15, 0.01, 0.1, 50000), "no active condition")
        self.assertIn("wind 30 mph", reason(30, 0, 0, 1000))
        self.assertIn("rain 0.30 in/hr", reason(0, 0.3, 0, 1000))
        self.assertIn("snow 1.50 in/hr", reason(0, 0, 1.5, 1000))
        self.assertIn("cargo 40,001 lb > 40,000 lb", reason(40, 0, 0, 40001))
        self.assertIn("wind 40 mph", reason(40, 0, 0, 40001))

    def test_mileage_and_weighting(self):
        p = [{"mile": m, "risk": r} for m, r in ((0, 0), (10, 1), (13, 3), (20, 0))]
        s = summarize(p)
        self.assertEqual(s["riskMiles"], [8.5, 6.5, 0, 5, 0])
        self.assertEqual(s["averageRisk"], 1.075)

    def test_unknown_never_looks_safe(self):
        p = [{"mile": m, "risk": r} for m, r in ((0, 0), (10, None), (13, 4))]
        s = summarize(p)
        self.assertEqual(s["unknownMiles"], 6.5)
        self.assertEqual(s["riskMiles"][4], 1.5)
        self.assertIsNone(s["averageRisk"])

    def test_lexicographic_and_exclusion(self):
        def route(i, severe=0, high=0, avg=0, seconds=50, worst=3, unknown=0):
            return {
                "id": i,
                "seconds": seconds,
                "summary": {
                    "riskMiles": [0, 0, high, severe, 0],
                    "averageRisk": avg,
                    "worst": worst,
                    "unknownMiles": unknown,
                },
            }

        good = route(7, high=20, avg=2)
        self.assertEqual(
            recommend([route(1, severe=0.01), good, route(2, worst=4), route(3, unknown=1)]),
            7,
        )
        self.assertEqual(recommend([route(1, high=3), route(2, high=2, avg=2)]), 2)
        self.assertEqual(recommend([route(1, avg=1), route(2, avg=0.9, seconds=90)]), 2)
        self.assertEqual(recommend([route(1, seconds=90), route(2, seconds=70)]), 2)
        self.assertIsNone(recommend([route(1, worst=4), route(2, unknown=1)]))


class PlannerTests(unittest.TestCase):
    def simple_route(self):
        return {
            "geometry": {
                "type": "LineString",
                "coordinates": [[0, 0], [0.14, 0], [0.42, 0]],
            },
            "distance": 30 * MILE,
            "duration": 3600,
            "legs": [
                {
                    "annotation": {
                        "distance": [10 * MILE, 20 * MILE],
                        "duration": [2400, 1200],
                    }
                }
            ],
        }

    def test_checkpoints_follow_road_segment_times(self):
        p, flag = checkpoints(self.simple_route(), 10)
        self.assertTrue(flag)
        self.assertEqual([round(x["mile"]) for x in p], [0, 10, 20, 30])
        self.assertAlmostEqual(p[1]["elapsed"], 2400)
        self.assertAlmostEqual(p[2]["elapsed"], 3000)

    def test_all_spacing_and_destination(self):
        for n in (10, 25, 50):
            p, _ = checkpoints(self.simple_route(), n)
            self.assertAlmostEqual(p[-1]["mile"], 30)
            self.assertEqual(len(p), {10: 4, 25: 3, 50: 2}[n])

    def test_missing_annotations_flagged(self):
        r = self.simple_route()
        r["legs"] = []
        p, verified = checkpoints(r, 10)
        self.assertFalse(verified)
        self.assertAlmostEqual(p[-1]["elapsed"], 3600)

    def test_endpoint_weather_and_heat_times_are_separate(self):
        start = datetime(2026, 12, 6, 12, 30, tzinfo=UTC)
        base = int(start.timestamp() // 3600) * 3600
        times = [base + i * 3600 for i in range(50)]
        values = {
            "wind_speed_10m": [20, 40] + [5] * 48,
            "rain": [0] * 50,
            "showers": [0] * 50,
            "snowfall": [0] * 50,
        }

        def loader(pts, days):
            return {k: ({t: i for i, t in enumerate(times)}, values, "inch") for k in pts}

        result = evaluate(
            [(self.simple_route(), False)],
            start,
            0,
            10,
            forecast_loader=loader,
            now=start,
        )
        r = result["routes"][0]
        self.assertEqual(r["points"][0]["weather"]["wind"], 40)
        self.assertEqual(r["points"][0]["risk"], 2)
        self.assertEqual(result["heatStart"], result["departure"])
        self.assertEqual(r["points"][-1]["risk"], 0)
        self.assertEqual(r["points"][1]["eta"], "2026-12-06T13:10:00Z")

    def test_hourly_units_and_missing(self):
        a = {0: 0, 3600: 1}
        b = {
            "wind_speed_10m": [20, 40],
            "rain": [0, 0.1],
            "showers": [0, 0.2],
            "snowfall": [0, 1],
        }
        w = read_weather((a, b, "inch"), 1800)
        self.assertAlmostEqual(w["wind"], 40)
        self.assertAlmostEqual(w["rain"], 0.3)
        self.assertAlmostEqual(w["snow"], 1)
        self.assertIsNone(w["gust"])
        self.assertIsNone(read_weather((a, b, "inch"), 3800))

    def test_gusts_are_advisory_only(self):
        a = {0: 0, 3600: 1}
        b = {
            "wind_speed_10m": [20, 20],
            "wind_gusts_10m": [70, 70],
            "rain": [0, 0],
            "showers": [0, 0],
            "snowfall": [0, 0],
        }
        w = read_weather((a, b, "inch"), 1800)
        self.assertAlmostEqual(w["gust"], 70)
        # 70 mph gusts with 20 mph sustained wind must stay Low risk.
        self.assertEqual(
            level(**{"wind": w["wind"], "rain": w["rain"], "snow": w["snow"], "load": 0}), 0
        )

    def test_demo_offline(self):
        now = datetime.now(UTC)
        with patch(
            "trip.planner.forecasts",
            side_effect=AssertionError("demo must not use network"),
        ):
            result = evaluate(
                demo_routes(),
                now + timedelta(hours=1),
                36000,
                25,
                forecast_loader=lambda *args: self.fail("demo must not use network"),
                demo=True,
            )
        self.assertEqual(len(result["routes"]), 3)
        self.assertEqual(result["recommended"], 2)

    def test_osrm_fallback_adds_third_distinct_route(self):
        a, b, c = (r for r, _ in demo_routes())
        with patch(
            "trip.planner.osrm",
            side_effect=[
                {"routes": [a, b]},
                {"routes": [c], "waypoints": [{}, {"distance": 0}, {}]},
            ],
        ) as req:
            rows = get_routes(
                tuple(a["geometry"]["coordinates"][0]),
                tuple(a["geometry"]["coordinates"][-1]),
            )
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[-1][1])
        self.assertEqual(req.call_count, 2)


class ApiTests(SimpleTestCase):
    def test_health_and_validation(self):
        c = Client()
        self.assertEqual(c.get("/api/health/").json(), {"status": "ok"})
        self.assertEqual(
            c.post("/api/plan/", {"spacing": 12}, content_type="application/json").status_code,
            400,
        )

    def test_csrf_is_enforced(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(c.post("/api/plan/", {}, content_type="application/json").status_code, 403)

    def test_demo_endpoint(self):
        now = datetime.now(UTC) + timedelta(hours=1)
        r = Client().post(
            "/api/plan/",
            {"demo": True, "load": 36000, "spacing": 25, "departure": now.isoformat()},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["recommended"], 2)
