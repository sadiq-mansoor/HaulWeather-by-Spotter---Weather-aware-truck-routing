import os
from functools import lru_cache

from .http import ProviderError, fetch, finite_number

GEO = os.getenv("GEOCODING_URL", "https://geocoding-api.open-meteo.com/v1/search")


@lru_cache(maxsize=256)
def geocode(query):
    query = " ".join(query.split()).lower()
    if "," in query:
        values = query.split(",")
        if len(values) == 2:
            try:
                lat, lon = map(float, values)
                if not (-85 <= lat <= 85 and -180 <= lon <= 180):
                    raise ValueError(
                        "Coordinates must be within ±85° latitude and ±180° longitude."
                    )
                return [{"label": f"{lat:g}, {lon:g}", "lat": lat, "lon": lon}]
            except ValueError as exc:
                if "Coordinates" in str(exc):
                    raise
    city, _, region = query.partition(",")
    data = fetch(GEO, {"name": city.strip(), "count": 12, "language": "en"}, "Geocoding")
    if not isinstance(data, dict) or not isinstance(data.get("results", []), list):
        raise ProviderError("Geocoding returned an invalid response. Please try again.")
    items = [
        item
        for item in data.get("results", [])
        if isinstance(item, dict)
        and finite_number(item.get("latitude"))
        and finite_number(item.get("longitude"))
        and abs(item["latitude"]) <= 85
        and abs(item["longitude"]) <= 180
    ]
    if region.strip():
        names = {"us": "united states", "usa": "united states", "uk": "united kingdom"}
        needle = names.get(region.strip().lower(), region.strip().lower())
        subset = [
            x
            for x in items
            if needle
            in {
                str(x.get(k, "")).lower()
                for k in ("admin1", "admin2", "country", "country_code", "admin1_code")
            }
        ]
        items = subset
    return [
        {
            "label": ", ".join(
                dict.fromkeys(x[k] for k in ("name", "admin1", "country") if x.get(k))
            ),
            "lat": x["latitude"],
            "lon": x["longitude"],
        }
        for x in items
        if abs(x["latitude"]) <= 85
    ][:8]
