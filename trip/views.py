"""Validated HTTP endpoints for trip planning and application delivery."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from django.conf import settings
from django.core.cache import cache
from django.http import FileResponse, JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from tzfpy import get_tz

from .corridor import heatmap
from .inputs import TripInput, parse_departure
from .planner import demo_routes, evaluate, get_routes
from .providers import ProviderBusyError, ProviderError, geocode, request_budget


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def _read_limited_body(request):
    """Reject oversized bodies before reading them into memory."""
    length = request.headers.get("Content-Length")
    if length is not None:
        try:
            if int(length) > settings.MAX_BODY_BYTES:
                return None
        except ValueError:
            return None
    body = request.body
    if len(body) > settings.MAX_BODY_BYTES:
        return None
    return body


@require_GET
@ensure_csrf_cookie
def index(request):
    index = Path(settings.BASE_DIR) / "frontend" / "dist" / "index.html"
    if not index.exists():
        return error("Build the frontend first: cd frontend && npm ci && npm run build", 503)
    return FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_GET
@ensure_csrf_cookie
def csrf(request):
    return JsonResponse({"status": "ok"})


@require_GET
def places(request):
    q = request.GET.get("q", "").strip()
    if not 2 <= len(q) <= 100:
        return error("Enter a city, postal code or latitude, longitude.")
    try:
        return JsonResponse({"places": geocode(q)})
    except ValueError as exc:
        return error(str(exc))
    except ProviderError as exc:
        return error(str(exc), 502)


def coordinates(value):
    try:
        if isinstance(value["lat"], bool) or isinstance(value["lon"], bool):
            raise ValueError
        lat, lon = float(value["lat"]), float(value["lon"])
    except (TypeError, KeyError, ValueError, OverflowError):
        raise ValueError("Select a result for both origin and destination.") from None
    if not (-85 <= lat <= 85 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates.")
    return (lon, lat)


@require_POST
def plan(request):
    try:
        body = _read_limited_body(request)
        if body is None:
            return error("Request is too large.", 413)
        if request.content_type != "application/json":
            return error("Send JSON data.", 415)
        body = json.loads(body)
        if not isinstance(body, dict):
            return error("Request must be a JSON object.")
        serializer = TripInput(data=body)
        if not serializer.is_valid():
            field, messages = next(iter(serializer.errors.items()))
            return error(f"{field}: {messages[0]}")
        data = serializer.validated_data
        load, spacing = data["load"], data.get("spacing")
        route_id = body.get("routeSet")
        now = datetime.now(UTC)
        with request_budget():
            if route_id is not None:
                stored = (
                    cache.get(f"routes:{route_id}")
                    if isinstance(route_id, str) and len(route_id) == 32
                    else None
                )
                if stored is None:
                    return error("Stored routes expired. Compare the trip again.", 409)
                chosen, zone, demo, scenario = stored
            else:
                scenario = data.get("scenario")
                demo = data["demo"] or bool(scenario)
                if demo:
                    chosen, zone = demo_routes(scenario), "America/Denver"
                else:
                    origin = coordinates(body.get("origin"))
                    destination = coordinates(body.get("destination"))
                    if origin == destination:
                        return error("Origin and destination must differ.")
                    zone = get_tz(*origin)
                    if not zone:
                        return error("Could not determine the origin time zone.")
            if scenario:
                now = datetime(2024, 4, 6, 23, tzinfo=UTC)
                departure = now + timedelta(hours=7 if scenario == "closure" else 1)
            else:
                departure = parse_departure(data, zone, now)
            if not now <= departure <= now + timedelta(days=7):
                return error("Choose a future departure within seven days of now.")
            if route_id is None and not demo:
                chosen = get_routes(origin, destination)
            result = evaluate(
                chosen, departure, load, spacing, demo=demo, now=now, scenario=scenario
            )
            if route_id is None:
                route_id = uuid4().hex
            cache.set(f"routes:{route_id}", (chosen, zone, demo, scenario), timeout=1800)
            heat_id = uuid4().hex
            cache.set(
                f"heat:{heat_id}",
                (route_id, now.timestamp(), load, scenario or ("example" if demo else "live")),
                timeout=1800,
            )
            return JsonResponse(
                {**result, "routeSet": route_id, "heatId": str(UUID(heat_id)), "zone": zone}
            )
    except (json.JSONDecodeError, UnicodeDecodeError):
        return error("Invalid JSON.")
    except ValueError as exc:
        return error(str(exc))
    except ProviderBusyError as exc:
        return error(str(exc), 503)
    except ProviderError as exc:
        return error(str(exc), 502)


@require_GET
def corridor_weather(request, heat_id):
    context = cache.get(f"heat:{heat_id.hex}")
    stored = cache.get(f"routes:{context[0]}") if context else None
    if not stored:
        return error("Stored routes expired. Compare the trip again.", 409)
    try:
        with request_budget():
            return JsonResponse({"cells": heatmap(stored[0], *context[1:])})
    except ProviderError as exc:
        return error(str(exc), 502)
