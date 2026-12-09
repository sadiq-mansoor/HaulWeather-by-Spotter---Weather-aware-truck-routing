import os
import threading
import time
from functools import lru_cache

from .http import ProviderError, fetch, finite_number

OSRM = os.getenv("OSRM_URL", "https://router.project-osrm.org").rstrip("/")
route_lock = threading.Lock()
last_route_call = 0.0
ROUTE_LOCK_TIMEOUT = 30


def valid_route(route):
    """Reject malformed geometry before it can reach ETA and risk calculations."""
    if not isinstance(route, dict):
        return False
    if any(
        not finite_number(route.get(key)) or route[key] <= 0 for key in ("distance", "duration")
    ):
        return False
    geometry = route.get("geometry")
    if not isinstance(geometry, dict) or geometry.get("type") != "LineString":
        return False
    points = geometry.get("coordinates")
    return (
        isinstance(points, list)
        and len(points) >= 2
        and all(
            isinstance(point, (list, tuple))
            and len(point) == 2
            and all(finite_number(value) for value in point)
            and -180 <= point[0] <= 180
            and -85 <= point[1] <= 85
            for point in points
        )
    )


@lru_cache(maxsize=80)
def osrm(points, options):
    global last_route_call
    url = OSRM + "/route/v1/" + os.getenv("OSRM_PROFILE", "driving") + "/"
    path = ";".join(f"{x[0]:.5f},{x[1]:.5f}" for x in points)
    acquired = route_lock.acquire(timeout=ROUTE_LOCK_TIMEOUT)
    if not acquired:
        raise ProviderError("Routing is busy. Wait a moment and try again.")
    try:
        time.sleep(max(0, 1.05 - (time.monotonic() - last_route_call)))
        last_route_call = time.monotonic()
        data = fetch(
            url + path,
            {
                "alternatives": options,
                "overview": "full",
                "geometries": "geojson",
                "annotations": "distance,duration",
            },
            "Routing",
        )
    finally:
        route_lock.release()
    if isinstance(data, dict) and data.get("code") == "NoRoute":
        return {"routes": []}
    if (
        not isinstance(data, dict)
        or data.get("code") != "Ok"
        or not isinstance(data.get("routes"), list)
    ):
        raise ProviderError("Routing returned an invalid response. Please try again.")
    if not all(valid_route(route) for route in data["routes"]):
        raise ProviderError("Routing returned incomplete road data. Please try another trip.")
    waypoints = data.get("waypoints", [])
    if not isinstance(waypoints, list) or any(
        not isinstance(point, dict)
        or not finite_number(point.get("distance", 0))
        or point.get("distance", 0) < 0
        for point in waypoints
    ):
        raise ProviderError("Routing returned invalid endpoint data. Please try again.")
    return data
