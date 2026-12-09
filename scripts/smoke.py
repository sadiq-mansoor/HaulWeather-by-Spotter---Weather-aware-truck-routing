"""Smoke-test a running app. Use --live to include external providers."""

import argparse
from datetime import UTC, datetime, timedelta

import requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    session = requests.Session()
    response = session.get(base + "/api/health/", timeout=20)
    response.raise_for_status()
    assert response.json()["status"] == "ok"
    response = session.get(base + "/", timeout=20)
    response.raise_for_status()
    assert "HaulWeather" in response.text
    session.get(base + "/api/csrf/", timeout=20).raise_for_status()
    response = session.post(
        base + "/api/plan/",
        timeout=110,
        headers={"X-CSRFToken": session.cookies["csrftoken"], "Referer": base + "/"},
        json={
            "demo": not args.live,
            "load": 36000,
            "spacing": 25,
            "departure": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            "origin": {"lat": 39.74, "lon": -104.99},
            "destination": {"lat": 41.14, "lon": -104.81},
        },
    )
    response.raise_for_status()
    result = response.json()
    if not args.live:
        assert len(result["routes"]) == 3 and result["recommended"] == 2
    assert result["heatStart"] < result["departure"]
    response = session.get(base + "/api/heat/" + result["heatId"] + "/", timeout=110)
    response.raise_for_status()
    cells = response.json()["cells"]
    assert cells and all(len(cell["risk"]) == 49 for cell in cells)
    print(
        {
            "mode": "live" if args.live else "example",
            "routes": len(result["routes"]),
            "recommended": result["recommended"],
            "missing_miles": [
                round(route["summary"]["unknownMiles"], 1) for route in result["routes"]
            ],
        }
    )


if __name__ == "__main__":
    main()
