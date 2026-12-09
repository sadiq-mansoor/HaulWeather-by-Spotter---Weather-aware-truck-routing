import math
import time
from datetime import UTC, datetime

from .corridor import recorded_forecasts, synthetic_weather
from .providers import ProviderError, forecasts, osrm, read_weather
from .routing.checkpoints import (
    HOUR,
    MAX_POINTS,
    MILE,
    checkpoints,
    locate,
    meters,
    metric_path,
    route_sections,
)
from .routing.ranking import explain, summarize
from .routing.risk import classify, level, reason


def signature(route):
    geom = route["geometry"]["coordinates"]
    segments = {}
    for a, b in zip(geom, geom[1:]):
        a, b = tuple(round(x, 4) for x in a), tuple(round(x, 4) for x in b)
        if a != b:
            edge = tuple(sorted((a, b)))
            segments[edge] = meters(a, b)
    return segments


def get_routes(origin, destination):
    detour_deadline = time.monotonic() + 45
    data = osrm((origin, destination), 3)
    candidates = data.get("routes", [])
    if not candidates:
        raise ValueError("No road route found for these locations.")
    for waypoint in data.get("waypoints", []):
        if waypoint.get("distance", 0) > 15000:
            raise ValueError(
                "An endpoint is too far from a routable road. Pick a nearby town or road coordinate."
            )
    chosen, sigs = [], []
    base = candidates[0]
    max_distance = 1.85 * base["distance"]

    def add(route, detour=False):
        if route["distance"] > max_distance or route["distance"] <= 0:
            return
        sig = signature(route)
        total = sum(sig.values())
        if not total:
            return
        for other in sigs:
            common = sum(sig[x] for x in sig.keys() & other.keys())
            if common / max(total, sum(other.values())) > 0.85:
                return
        geom = route["geometry"]["coordinates"]
        if detour:
            # Reject turn-around detours that simply retrace the same road.
            keys = [tuple(sorted((tuple(a), tuple(b)))) for a, b in zip(geom, geom[1:]) if a != b]
            if len(set(keys)) < 0.93 * len(keys):
                return
        sigs.append(sig)
        chosen.append((route, detour))

    for candidate in candidates:
        add(candidate)
    a, ds, ts, _ = metric_path(base)
    for side in (1, -1):
        if len(chosen) >= 3 or time.monotonic() >= detour_deadline:
            break
        center, _ = locate(a, ds, ts, ds[-1] * 0.5)
        prev, _ = locate(a, ds, ts, ds[-1] * 0.38)
        next_, _ = locate(a, ds, ts, ds[-1] * 0.62)
        cos = max(0.1, math.cos(math.radians(center[1])))
        dx = ((next_[0] - prev[0] + 180) % 360 - 180) * cos
        dy = next_[1] - prev[1]
        length = math.hypot(dx, dy)
        if length < 1e-7:
            continue
        delta = min(15 * MILE, ds[-1] * 0.15) / 111195 * side
        via = (
            (center[0] - dy / length * delta / cos + 180) % 360 - 180,
            center[1] + dx / length * delta,
        )
        if abs(via[1]) > 85 or meters(via, origin) < 800 or meters(via, destination) < 800:
            continue
        try:
            extra = osrm((origin, via, destination), "false")
            wp = extra.get("waypoints", [])
            if len(wp) == 3 and wp[1].get("distance", 0) <= max(1000, abs(delta) * 55000):
                for candidate in extra.get("routes", [])[:1]:
                    add(candidate, True)
        except ProviderError:
            break
    return chosen[:3]


def iso(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat().replace("+00:00", "Z")


def evaluate(
    chosen, departure, load, spacing, forecast_loader=None, demo=False, now=None, scenario=None
):
    now = now or datetime.now(UTC)
    start = departure.timestamp()
    heat_start = now.timestamp()
    if start + 0.001 < heat_start:
        raise ValueError("Choose a departure in the future.")
    if not chosen:
        raise ValueError("No distinct road route found.")
    if spacing is None:
        miles = chosen[0][0]["distance"] / MILE
        spacing = 10 if miles < 150 else 25 if miles <= 500 else 50
    collected = []
    for i, (route, detour) in enumerate(chosen, 1):
        if route["distance"] / MILE / spacing + 2 > MAX_POINTS:
            raise ValueError(
                "This trip is too long for that spacing. Choose a wider spacing or shorter trip."
            )
        points, precise = checkpoints(route, spacing)
        collected.append((i, route, detour, points, precise))
    if sum(len(x[3]) for x in collected) > MAX_POINTS:
        raise ValueError("Too many checkpoints. Use a wider spacing or split the trip.")
    latest = max(start + row[3][-1]["elapsed"] for row in collected)
    if latest > heat_start + 7 * 86400:
        raise ValueError("Every route must arrive within seven days of now.")
    places = [(p["lat"], p["lon"]) for row in collected for p in row[3]]
    loader = forecast_loader or (recorded_forecasts if scenario else forecasts)
    synthetic = demo and not scenario
    weather = {} if synthetic else loader(places, 9)
    output = []
    for i, route, detour, points, precise in collected:
        seconds = points[-1]["elapsed"]
        for p in points:
            t = start + p.pop("elapsed")
            record = weather.get((p["lat"], p["lon"]))
            if record and math.ceil(t / HOUR) * HOUR > max(record[0]):
                raise ValueError(
                    "Arrival exceeds the available forecast range. Choose an earlier departure."
                )
            data = (
                synthetic_weather(p["lat"], p["lon"], (t - heat_start) / HOUR)
                if synthetic
                else read_weather(record, t)
            )
            p["weather"] = data
            p["base"] = classify(data["wind"], data["rain"], data["snow"]) if data else None
            p["risk"] = level(**data, load=load) if data else None
            p["why"] = reason(data["wind"], data["rain"], data["snow"], load) if data else None
            p["eta"] = iso(t)
        sections = route_sections(route, points)
        output.append(
            {
                "id": i,
                "detour": detour,
                "sections": sections,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [pt for s in sections for pt in s["coords"]],
                },
                "mile": route["distance"] / MILE,
                "seconds": seconds,
                "eta": iso(start + seconds),
                "preciseEta": precise,
                "points": points,
                "summary": summarize(points),
            }
        )
    winner, least = explain(output)
    return {
        "routes": output,
        "recommended": winner,
        "leastBad": least,
        "heatStart": iso(heat_start),
        "departure": iso(start),
        "spacing": spacing,
        "load": load,
        "demo": demo,
        "scenario": scenario,
        "coverageNote": "Some arrival-time forecasts are unavailable."
        if any(r["summary"]["unknownMiles"] for r in output)
        else None,
    }


def demo_routes(scenario=None):
    lines = [
        [
            (-104.99, 39.74),
            (-104.68, 39.87),
            (-104.42, 40.13),
            (-104.43, 40.43),
            (-104.81, 41.14),
        ],
        [
            (-104.99, 39.74),
            (-105.18, 39.95),
            (-105.27, 40.18),
            (-105.08, 40.55),
            (-104.81, 41.14),
        ],
        [
            (-104.99, 39.74),
            (-104.55, 39.73),
            (-103.95, 40.10),
            (-104.15, 40.76),
            (-104.81, 41.14),
        ],
    ]
    if scenario == "closure":
        for line in lines:
            line[0] = (-105.27, 40.18)
    result = []
    for idx, line in enumerate(lines):
        distances = [meters(a, b) * 1.08 for a, b in zip(line, line[1:])]
        durations = [d / (24 - idx) for d in distances]
        result.append(
            (
                {
                    "geometry": {"type": "LineString", "coordinates": line},
                    "distance": sum(distances),
                    "duration": sum(durations),
                    "legs": [{"annotation": {"distance": distances, "duration": durations}}],
                },
                idx == 2,
            )
        )
    return result
