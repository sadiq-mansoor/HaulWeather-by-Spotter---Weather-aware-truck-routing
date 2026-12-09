"""Sample a ~40 mile corridor and classify each non-overlapping geographic cell."""

import json
import math
from functools import lru_cache
from pathlib import Path

from .providers import forecasts, parse_forecast, read_weather
from .routing.checkpoints import HOUR, MILE, checkpoints, meters
from .routing.risk import level


@lru_cache(maxsize=1)
def recorded_stations():
    raw = json.loads((Path(__file__).parent / "scenarios/front_range.json").read_text())
    return [((r["longitude"], r["latitude"]), parse_forecast(r)) for r in raw]


def recorded_forecasts(points, days):
    return {
        p: min(recorded_stations(), key=lambda s: meters(s[0], (p[1], p[0])))[1] for p in points
    }


def grid(chosen):
    cells = {}
    for route, _ in chosen:
        samples, _ = checkpoints(route, 15)
        for p in samples:
            origin = p["lon"], p["lat"]
            row = math.floor((p["lat"] + 90) * 2)
            for y in range(max(0, row - 2), min(360, row + 3)):
                south = y / 2 - 90
                lat = south + 0.25
                count = max(1, round(720 * math.cos(math.radians(lat))))
                width = 360 / count
                col = math.floor((p["lon"] + 180) / width)
                for raw_x in range(col - 2, col + 3):
                    x = raw_x % count
                    if (y, x) in cells:
                        continue
                    west = x * width - 180
                    lon = west + width / 2
                    if meters(origin, (lon, lat)) <= 40 * MILE:
                        cells[y, x] = ((lat, lon), [[south, west], [south + 0.5, west + width]])
    return list(cells.values())


def synthetic_weather(lat, lon, hours):
    # A stationary west/east wind gradient with a slow moving peak.
    gust_factor = 1.35
    wind = 17 + 43 * max(0, math.cos((lat - 40.45 - hour_shift(hours)) * 2.8)) * min(
        1, abs(lon + 105.27) * 1.9
    )
    return {"wind": wind, "gust": wind * gust_factor, "rain": 0.02, "snow": 0.0}


def hour_shift(hours):
    return 0.08 * math.sin(hours / 6)


def heatmap(chosen, heat_start, load, mode):
    cells = grid(chosen)
    points = [center for center, bounds in cells]
    loader = recorded_forecasts if mode in ("storm", "closure") else forecasts
    records = {} if mode == "example" else loader(points, 3)
    result = []
    for (lat, lon), bounds in cells:
        risks = []
        for h in range(49):
            reading = (
                synthetic_weather(lat, lon, h)
                if mode == "example"
                else read_weather(records.get((lat, lon)), heat_start + h * HOUR)
            )
            risks.append(level(**reading, load=load) if reading else None)
        result.append({"bounds": bounds, "risk": risks})
    return result
