"""One storm hour exercises the provider boundary, segment clock and classifier together."""

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from trip.planner import MILE, evaluate
from trip.providers import UnitMismatchError, fetch_forecast, read_weather

FIXTURES = Path(__file__).parent / "fixtures"
CHICAGO = ZoneInfo("America/Chicago")


def recorded():
    return json.loads((FIXTURES / "openmeteo_chicago.json").read_text())


def storm():
    payload = recorded()
    block = payload["hourly"]
    # Preserve the real wire shape. Only wind changes for this test.
    block["wind_speed_10m"] = [40.0 if i == 15 else 0.0 for i in range(24)]
    return payload


def test_checkpoint_reads_forecast_at_its_utc_eta():
    payload = storm()
    departure = datetime.fromtimestamp(payload["hourly"]["time"][14], UTC).astimezone(CHICAGO)
    assert departure.hour == 8 and departure.tzname() == "CST"
    route = {
        "geometry": {"type": "LineString", "coordinates": [[-87.63, 41.88], [-88.88, 41.88]]},
        "distance": 65 * MILE,
        "duration": 1800,
        "legs": [{"annotation": {"distance": [65 * MILE], "duration": [1800]}}],
    }
    coords = [(41.88, -87.63), (41.88, -88.88)]
    with patch("trip.services.openmeteo.fetch", return_value=[payload, payload]):
        records = fetch_forecast(coords, 1)
    result = evaluate(
        [(route, False)], departure, 30000, 65, forecast_loader=lambda *_: records, now=departure
    )
    origin, end = result["routes"][0]["points"]
    assert origin["eta"].endswith("T14:00:00Z") and origin["risk"] == 0
    assert end["eta"].endswith("T15:00:00Z") and end["weather"]["wind"] == 40.0
    assert end["risk"] == 2 and result["routes"][0]["seconds"] == 3600


@pytest.mark.parametrize(
    ("field", "unit"),
    [
        ("wind_speed_10m", "km/h"),
        ("wind_gusts_10m", "km/h"),
        ("rain", "mm"),
        ("showers", "mm"),
        ("snowfall", "cm"),
    ],
)
def test_rejects_forecast_not_in_mph_or_inches(field, unit):
    payload = recorded()
    payload["hourly_units"][field] = unit
    with (
        patch("trip.services.openmeteo.fetch", return_value=payload),
        pytest.raises(UnitMismatchError),
    ):
        fetch_forecast([(41.88, -87.63)], 1)


def test_request_asks_for_imperial_units_and_utc():
    with patch("trip.services.openmeteo.fetch", return_value=recorded()) as transport:
        fetch_forecast([(41.88, -87.63)], 1)
    params = transport.call_args.args[1]
    assert (params["wind_speed_unit"], params["precipitation_unit"], params["timezone"]) == (
        "mph",
        "inch",
        "UTC",
    )
    assert set(params["hourly"].split(",")) == set(recorded()["hourly"]) - {"time"}


def test_1420_reads_the_hour_ending_at_1500():
    payload = storm()
    payload["hourly"]["rain"][15] = 0.25
    payload["hourly"]["showers"][15] = 0.5
    coords = (41.88, -87.63)
    with patch("trip.services.openmeteo.fetch", return_value=payload):
        record = fetch_forecast([coords], 1)[coords]
    reading = read_weather(record, payload["hourly"]["time"][14] + 20 * 60)
    assert reading["wind"] == 40 and reading["rain"] == 0.75


def test_malformed_hourly_unit_metadata_is_controlled():
    payload = recorded()
    payload["hourly_units"] = "inch"
    with (
        patch("trip.services.openmeteo.fetch", return_value=payload),
        pytest.raises(UnitMismatchError),
    ):
        fetch_forecast([(41.88, -87.63)], 1)
