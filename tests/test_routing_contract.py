import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from django.core.cache import caches
from django.test import Client

from trip.corridor import grid, heatmap
from trip.inputs import parse_departure
from trip.planner import demo_routes, evaluate
from trip.providers import osrm, read_weather
from trip.routing.checkpoints import MILE, checkpoints
from trip.routing.ranking import recommend, summarize
from trip.routing.risk import level


@pytest.mark.parametrize(
    "field,value,expected",
    [
        *(
            ("wind", x, r)
            for x, r in [
                (24.99, 0),
                (25, 1),
                (34.6, 1),
                (34.99, 1),
                (35, 2),
                (44.99, 2),
                (45, 3),
                (54.99, 3),
                (55, 4),
            ]
        ),
        *(
            ("rain", x, r)
            for x, r in [(0.099, 0), (0.10, 1), (0.25, 2), (0.50, 3), (1, 3), (1.001, 4)]
        ),
        *(("snow", x, r) for x, r in [(0.49, 0), (0.5, 1), (1, 2), (2, 3), (3, 3), (3.001, 4)]),
    ],
)
def test_band_edges(field, value, expected):
    weather = dict(wind=0, rain=0, snow=0)
    weather[field] = value
    assert level(**weather, load=0) == expected


@pytest.mark.parametrize(
    "wind,load,risk", [(45, 30000, 3), (45, 30001, 4), (35, 40000, 2), (35, 40001, 3), (55, 0, 4)]
)
def test_load_edges(wind, load, risk):
    assert level(wind, 0, 0, load) == risk


def test_decimal_liquid_accumulation_at_threshold():
    h = {"wind_speed_10m": [0], "rain": [0.09], "showers": [0.01], "snowfall": [0]}
    assert level(**read_weather(({0: 0}, h, "inch"), 0), load=0) == 1


def test_shorter_route_breaks_rounded_average_tie():
    def route(i, d, seconds):
        summary = summarize([{"mile": m, "risk": r} for m, r in [(0, 0), (2 * d, 0), (100, 1)]])
        return {"id": i, "seconds": seconds, "summary": summary}

    slow = route(1, 10, 1200)
    fast = route(2, 9.9, 900)
    assert slow["summary"]["averageRisk"] < fast["summary"]["averageRisk"]
    assert recommend([slow, fast]) == 2


def test_last_five_miles_and_endpoint_once():
    route = demo_routes()[0][0]
    route["distance"] = 105 * MILE
    points, _ = checkpoints(route, 10)
    assert [p["mile"] for p in points] == pytest.approx([*range(0, 101, 10), 105])


def test_chicago_denver_uses_one_utc_clock():
    start = parse_departure({"departureLocal": "2026-12-08T08:00"}, "America/Chicago")
    route = {
        "geometry": {"type": "LineString", "coordinates": [[-87.63, 41.88], [-104.99, 39.74]]},
        "distance": 1000 * MILE,
        "duration": 16 * 3600,
        "legs": [],
    }
    result = evaluate([(route, False)], start, 42000, 50, demo=True, now=start)
    end = datetime.fromisoformat(result["routes"][0]["eta"])
    assert start.hour == 14 and end - start == timedelta(hours=16)
    assert end.astimezone(ZoneInfo("America/Denver")).isoformat() == "2026-12-08T23:00:00-07:00"


@pytest.mark.parametrize("wall", ["2026-03-08T02:30", "2026-11-01T01:30"])
def test_dst_transition_needs_unambiguous_departure(wall):
    with pytest.raises(ValueError, match="daylight saving"):
        parse_departure({"departureLocal": wall}, "America/Chicago")


def test_capped_arrival_outside_forecast_is_rejected_before_weather():
    now = datetime(2026, 12, 8, tzinfo=UTC)
    with pytest.raises(ValueError, match="seven days"):
        evaluate(
            demo_routes(),
            now + timedelta(days=7),
            42000,
            25,
            forecast_loader=lambda *_: pytest.fail("forecast called"),
            now=now,
        )


def test_corridor_cells_are_unique_and_replay_uses_cargo():
    chosen = demo_routes("closure")
    start = datetime(2024, 4, 6, 23, tzinfo=UTC).timestamp()
    cells = grid(chosen)
    assert cells and len({point for point, bounds in cells}) == len(cells)
    light = heatmap(chosen, start, 30000, "closure")
    heavy = heatmap(chosen, start, 42000, "closure")
    assert any(a["risk"][7] == 3 and b["risk"][7] == 4 for a, b in zip(light, heavy))
    assert all(len(c["risk"]) == 49 and None not in c["risk"] for c in heavy)


def test_real_wire_fixtures_through_plan_and_resample():
    fixtures = Path(__file__).parent / "fixtures"
    weather = json.loads((fixtures / "openmeteo_chicago.json").read_text())
    road = json.loads((fixtures / "osrm_chicago.json").read_text())
    departure = datetime.fromtimestamp(weather["hourly"]["time"][14], UTC)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return departure - timedelta(minutes=15)

    def weather_batch(url, params, *args, **kwargs):
        return [weather for _ in params["latitude"].split(",")]

    osrm.cache_clear()
    caches["weather"].clear()
    c = Client()
    payload = {
        "origin": {"lat": 41.88, "lon": -87.63},
        "destination": {"lat": 41.883, "lon": -87.638},
        "departureLocal": departure.astimezone(ZoneInfo("America/Chicago")).strftime(
            "%Y-%m-%dT%H:%M"
        ),
        "load": 42000,
    }
    with (
        patch("trip.views.datetime", Clock),
        patch("trip.services.osrm.time.sleep"),
        patch(
            "trip.services.osrm.fetch",
            side_effect=lambda url, params, *a: (
                road if params["alternatives"] == 3 else {"code": "NoRoute"}
            ),
        ) as routing,
        patch("trip.services.openmeteo.fetch", side_effect=weather_batch) as meteo,
    ):

        def plan(data):
            response = c.post("/api/plan/", data, content_type="application/json")
            assert response.status_code == 200, response.content
            return response.json()

        first = plan(payload)
        p = first["routes"][0]["points"][0]
        assert first["spacing"] == 10 and first["zone"] == "America/Chicago"
        assert (
            p["eta"].endswith("T14:00:00Z")
            and p["weather"]["wind"] == weather["hourly"]["wind_speed_10m"][14]
        )
        assert first["recommended"] is not None
        routing.reset_mock()
        meteo.reset_mock()
        second = plan({**payload, "routeSet": first["routeSet"], "spacing": 50})
        assert second["spacing"] == 50
        routing.assert_not_called()
        meteo.assert_not_called()
    osrm.cache_clear()
    caches["weather"].clear()


@pytest.mark.parametrize("cargo", [0, -1, 50001, True])
def test_rejects_invalid_cargo(cargo):
    r = Client().post(
        "/api/plan/",
        {"load": cargo, "demo": True, "leaveInOneHour": True},
        content_type="application/json",
    )
    assert r.status_code == 400
