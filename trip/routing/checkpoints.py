import math
from bisect import bisect_right
from numbers import Real


def finite_number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


MILE = 1609.344
HOUR = 3600
MAX_POINTS = 510


def meters(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    x = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371000 * 2 * math.asin(min(1, math.sqrt(x)))


def lerp(a, b, f):
    # Interpolate short geometry edges, wrapping longitude across the dateline.
    dx = (b[0] - a[0] + 180) % 360 - 180
    return ((a[0] + f * dx + 180) % 360 - 180, a[1] + f * (b[1] - a[1]))


def metric_path(route):
    coords = route["geometry"]["coordinates"]
    # Timing annotations are optional. Unusable values trigger the documented
    # distance-proportional fallback, rather than failing the whole comparison.
    distances, durations = [], []
    try:
        for leg in route.get("legs", []):
            distances.extend(leg.get("annotation", {}).get("distance", []))
            durations.extend(leg.get("annotation", {}).get("duration", []))
    except (TypeError, AttributeError):
        distances, durations = [], []
    precise = (
        len(distances) == len(durations) == len(coords) - 1
        and all(finite_number(x) and x >= 0 for x in distances + durations)
        and sum(distances) > 0
        and sum(durations) > 0
    )
    geometry_distances = [meters(a, b) for a, b in zip(coords, coords[1:])]
    measured = sum(geometry_distances)
    if measured <= 0 or route["distance"] <= 0 or route["duration"] <= 0:
        raise ValueError("Route has no measurable distance or duration.")
    # Walk the geographic line, calibrated to OSRM's reported road mileage.
    scale = route["distance"] / measured
    if not precise:
        distances = [d * scale for d in geometry_distances]
        durations = [route["duration"] * d / measured for d in geometry_distances]
    edges = [0.0]
    elapsed = [0.0]
    for geometry_d, road_d, seconds in zip(geometry_distances, distances, durations):
        edges.append(edges[-1] + geometry_d * scale)
        elapsed.append(elapsed[-1] + max(seconds, road_d * HOUR / (65 * MILE)))
    edges[-1] = route["distance"]
    return coords, edges, elapsed, precise


def locate(coords, cum, time, d):
    if d <= 0:
        return coords[0], time[0]
    if d >= cum[-1]:
        return coords[-1], time[-1]
    i = max(0, bisect_right(cum, d) - 1)
    f = (d - cum[i]) / (cum[i + 1] - cum[i])
    return lerp(coords[i], coords[i + 1], f), time[i] + f * (time[i + 1] - time[i])


def checkpoints(route, spacing):
    coords, distances, times, precise = metric_path(route)
    targets = [0.0]
    stride = spacing * MILE
    while targets[-1] + stride < distances[-1] - 1e-6:
        targets.append(targets[-1] + stride)
    targets.append(distances[-1])
    result = []
    for d in targets:
        xy, seconds = locate(coords, distances, times, d)
        result.append(
            {
                "lat": round(xy[1], 5),
                "lon": round(xy[0], 5),
                "mile": d / MILE,
                "elapsed": seconds,
            }
        )
    return result, precise


def route_sections(route, points):
    """Keep cuts on the road geometry. Thin intermediate vertices within 50 metres."""
    coords, distances, times, _ = metric_path(route)
    boundaries = (
        [0.0]
        + [(a["mile"] + b["mile"]) * MILE / 2 for a, b in zip(points, points[1:])]
        + [distances[-1]]
    )
    result = []
    for point, start, end in zip(points, boundaries, boundaries[1:]):
        first, start_time = locate(coords, distances, times, start)
        last, end_time = locate(coords, distances, times, end)
        line = [first]
        elapsed = [start_time]
        for i in range(bisect_right(distances, start), bisect_right(distances, end)):
            if distances[i] < end and meters(line[-1], coords[i]) >= 50:
                line.append(coords[i])
                elapsed.append(times[i])
        result.append(
            {"coords": line + [last], "elapsed": elapsed + [end_time], "risk": point["risk"]}
        )
    return result
