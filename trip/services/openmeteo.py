import math
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from .http import ProviderError, fetch, finite_number, request_deadline

WEATHER = os.getenv("WEATHER_URL", "https://api.open-meteo.com/v1/forecast")
WEATHER_CACHE_TTL = 1800
FORECAST_DAYS = 9  # Covers a seven-day arrival horizon and the following hourly boundary.
FORECAST_FIELDS = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall")


class UnitMismatchError(ProviderError):
    """A forecast cannot safely be interpreted using the risk table."""


def parse_forecast(record):
    if not isinstance(record, dict) or not isinstance(record.get("hourly"), dict):
        return None
    block = record["hourly"]
    units = record.get("hourly_units") or {}
    if not isinstance(units, dict):
        raise UnitMismatchError("Weather returned invalid hourly units.")
    for field in FORECAST_FIELDS:
        expected = ("mp/h", "mph") if field.startswith("wind_") else ("inch",)
        if units.get(field) not in expected:
            raise UnitMismatchError(
                f"Weather returned an unexpected unit for {field}. Expected {expected[0]}."
            )
    if units.get("time") != "unixtime" or record.get("utc_offset_seconds") != 0:
        raise UnitMismatchError("Weather must return UTC Unix timestamps.")
    times = block.get("time")
    if (
        not isinstance(times, list)
        or not times
        or not all(finite_number(t) for t in times)
        or len(set(times)) != len(times)
    ):
        return None
    return {t: i for i, t in enumerate(times)}, block, "inch"


def fetch_forecast(coords, days, deadline=None):
    try:
        data = fetch(
            WEATHER,
            {
                "latitude": ",".join(str(lat) for lat, lon in coords),
                "longitude": ",".join(str(lon) for lat, lon in coords),
                "hourly": ",".join(FORECAST_FIELDS),
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "UTC",
                "timeformat": "unixtime",
                "forecast_days": days,
            },
            "Weather",
            deadline=deadline,
        )
    except ProviderError:
        return {}
    records = data if isinstance(data, list) else [data]
    if len(records) != len(coords):
        return {}
    return {coord: parsed for coord, raw in zip(coords, records) if (parsed := parse_forecast(raw))}


def forecasts(points, days):
    from datetime import UTC, datetime

    from django.core.cache import caches

    cache = caches["weather"]
    date = datetime.now(UTC).date().isoformat()
    rounded = {p: (round(p[0], 1) or 0.0, round(p[1], 1) or 0.0) for p in points}
    keys = {coord: f"wx:{date}:{coord[0]}:{coord[1]}" for coord in rounded.values()}
    cached = cache.get_many(keys.values())
    records = {coord: cached[key] for coord, key in keys.items() if key in cached}
    missing = [coord for coord in keys if coord not in records]
    deadline = request_deadline.get()

    def batch(coords):
        return fetch_forecast(coords, max(FORECAST_DAYS, days), deadline)

    chunks = [missing[i : i + 50] for i in range(0, len(missing), 50)]
    with ThreadPoolExecutor(max_workers=2) as executor:
        for found in executor.map(batch, chunks):
            cache.set_many(
                {keys[coord]: record for coord, record in found.items()}, WEATHER_CACHE_TTL
            )
            records.update(found)
    return {p: records[c] for p, c in rounded.items() if c in records}


def read_weather(record, seconds):
    if not record:
        return None
    idx, block, _ = record
    forecast_hour = math.ceil(seconds / 3600) * 3600

    def value(field):
        try:
            reading = block[field][idx[forecast_hour]]
            return reading if finite_number(reading) and reading >= 0 else None
        except (KeyError, IndexError, TypeError):
            return None

    wind, gust, rain, showers, snow = map(value, FORECAST_FIELDS)
    if None in (wind, rain, showers, snow):
        return None
    return {
        "wind": wind,
        "gust": gust,
        "rain": float(Decimal(str(rain)) + Decimal(str(showers))),
        "snow": snow,
    }
