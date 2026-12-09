# HaulWeather

Compare the weather a loaded truck would encounter on each route at its estimated arrival times.

[![Checks](https://github.com/sadiq-mansoor/Spotter-HaulWeather---Weather-aware-truck-routing/actions/workflows/checks.yml/badge.svg)](https://github.com/sadiq-mansoor/Spotter-HaulWeather---Weather-aware-truck-routing/actions/workflows/checks.yml)

**Live application** · [spotter-haul-weather-weather-aware-two.vercel.app](https://spotter-haul-weather-weather-aware-two.vercel.app/)

**Reproducible storm replay** · [Open the storm replay](https://spotter-haul-weather-weather-aware-two.vercel.app/?scenario=storm) · [Local setup](#run-locally) · [Eight-minute walkthrough](WALKTHROUGH.md)

Deploy the full app to Vercel as a Django serverless function with React assets served by its CDN. Follow the [Vercel deployment guide](docs/VERCEL_DEPLOYMENT.md).

![HaulWeather route planner showing the Front Range storm replay, route map, and weather exposure](docs/screenshots/desktop.png)

## Run locally

With Docker, run these two commands from the repository root, then open [the planner](http://127.0.0.1:8000/). The generated service key below is for local development. Deployment uses its own stable secret.

```sh
docker build -t haulweather .
docker run --rm -p 8000:8000 -e DJANGO_DEBUG=1 haulweather
```

With Python 3.11+ and Node 22.12+, install `requirements-dev.txt` in a virtual environment, run `npm --prefix frontend ci` and `npm --prefix frontend run build`, then start `python manage.py runserver` with `DJANGO_DEBUG=1` set in your shell. The app reads process environment variables. [Example configuration](.env.example)

## Decisions and assumptions

| Spec says | Ambiguity | My choice | Why | How to change |
| --- | --- | --- | --- | --- |
| Wind 25–34, 35–44, 45–54 | Fractional mph | Low below 25, Moderate [25,35), High [35,45), Severe [45,55), No Travel at 55+. Classify unrounded readings. | 34.6 mph has exactly one band. | `trip/routing/risk.py`, `BANDS` |
| Rain over 1.00 and snow over 3.0 | Which band owns an endpoint? | Rain 0.10/0.25/0.50 and snow 0.5/1/2 start higher bands. Exactly 1.00 rain and 3.0 snow stay Severe. | “Over” is strict. | Same band table |
| Rain and snow per hour, wind in mph | API defaults and precipitation totals | Request mph, inches and UTC. Validate both wind units, all three accumulation units and Unix time. Sum liquid rain and showers using decimal addition. Score snowfall separately. | Total precipitation includes snow’s water equivalent. Wind and snowfall were verified against the [saved response](tests/fixtures/openmeteo_chicago.json). | `trip/services/openmeteo.py` |
| Load and wind | Cargo or gross? Gusts or sustained? | Cargo above 0 and up to 50,000 lb. Sustained 35–<45 mph upgrades to Severe above 40,000 lb. Sustained 45–<55 mph upgrades to No Travel above 30,000 lb. Gusts appear in details. | The limits apply to payload in this implementation. A cargo input cap cannot establish vehicle legality. | `inputs.py`, `LOAD_RULES` |
| Departure date and time | Which zone? What about DST? | Resolve the origin’s IANA zone from coordinates. Convert the entered wall time to UTC once and display all ETAs in origin time with a zone label. Reject skipped and repeated DST times in the form. | Cross-zone travel keeps one elapsed clock. An API client can disambiguate a repeated hour with an explicit offset. | `inputs.parse_departure` |
| Hourly forecast at ETA | Instantaneous wind vs hourly accumulation | An exact hour uses that hour. At 14:20Z use the 15:00Z row, including its wind snapshot and rain, showers and snowfall totals over the preceding hour. | The sampled accumulation covers the ETA. Hourly wind is an approximation. | `read_weather` |
| Travel time, maximum 65 mph | Provider may exceed the cap | Sum `max(segment seconds, segment miles × 3600 / 65)`. Use the same clock in ranking, cards, checkpoint ETAs and the truck marker. Past departures and arrivals beyond seven days from now are rejected. | All displays describe one trip. | `metric_path`, `planner.evaluate` |
| Check every 10/25/50 miles | Default and final interval | Walk the polyline by haversine edge lengths scaled to the reported route mileage. Include both endpoints. Auto uses 10 below 150 miles, 25 through 500, then 50. Manual spacing reuses the stored routes. | A final short interval keeps the actual destination. | `routing/checkpoints.py`, `planner.py` |
| Miles per level, average risk | Where does a checkpoint’s risk end? | Each endpoint owns half the road distance to its neighbor. For a complete route, average = Σ(level × miles at level) / route miles, from Low = 0 to No Travel = 4. Unknown miles have their own bucket. | One isolated Severe reading at 50-mile spacing accounts for 50 miles on an interior checkpoint. | `routing/ranking.py` |
| Severe miles, High miles, average, drive time | No Travel is absent from the order | Gate on zero No Travel miles and complete coverage. Compare the four criteria in order. Round the average to one decimal for comparison and display. Exact ties preserve provider order. | One fewer Severe mile can beat a four-hour time penalty. Time decides a tie on the first three criteria. | `eligible`, `rank` |
| Recommend a route | All options excluded | Show no recommendation. Identify the fully covered alternative with the fewest No Travel miles, breaking ties with the same four criteria. If all are incomplete, report insufficient coverage. | A comparison can explain exposure even when every evaluated option is blocked. | `explain` |
| Three routes for a truck | Public OSRM supplies driving routes and may return fewer | Request alternatives, then try at most two midpoint waypoints, one on each side, up to 15 miles away. Reject near-duplicates above 85% shared edge mileage relative to the longer route, substantial retracing and excessive detours. | A distinct road option must actually exist. | `planner.get_routes`, `OSRM_URL`, `OSRM_PROFILE` |
| 0–48 hour heatmap | Density, weather or cargo-adjusted risk? | Render each geographic cell once with the legend color and 50% opacity. Sample cell centers within about 40 miles of the routes. Use the driver’s cargo. Frame 0 is now, or the recorded clock in replay. | Overlapping routes have no effect on the cell color. The drive window and truck position give the slider context. | `corridor.py`, `map.jsx` |

Open-Meteo documents sustained wind as an instantaneous field and rain, showers and snowfall as preceding-hour accumulations. [Hourly variable definitions](https://open-meteo.com/en/docs)

## Worked example

Open the **Front Range storm** replay with 42,000 lb and Auto spacing. On Route 2 at mile 20, sustained wind is **38.7 mph**. The base level is High. Cargo exceeds 40,000 lb, so the wind rule raises the final level to **Severe**. With 10-mile neighbors, that checkpoint contributes 10 Severe miles. Route 3 ranks first across the whole trip. The **foothills closure** replay starts in a 46.1 mph wind field. At the same cargo weight, all three routes start at No Travel.

Both replays use the nearest of four archived Open-Meteo forecast locations from April 5–8, 2024 with illustrative route geometry. They have fixed departure times and run offline apart from optional basemap tiles. The separate “Try example trip” uses synthetic weather and the form’s departure. [Recorded forecast](trip/scenarios/front_range.json) · [Historical Forecast API](https://open-meteo.com/en/docs/historical-forecast-api)

## Architecture

```mermaid
flowchart LR
    Form[React trip form] --> Plan[Django /api/plan/]
    Plan --> Road[OSRM road lines and segment times]
    Road --> Points[Checkpoints and UTC ETAs]
    Points --> Weather[Open-Meteo hourly cache]
    Weather --> Rank[Load-adjusted risk and ranking]
    Rank --> Cards[Route cards and map]
    Cards --> Grid[Separate corridor request]
    Grid --> Weather
    Grid --> Slider[49 local slider frames]
```

Stateless trip planning with Django per the brief. There are no database models. Pure classification, geometry and ranking live in `trip/routing/`. The three HTTP clients in `trip/services/` use timeouts and one retry on transient connection failures. DRF validates plan input. Open-Meteo geocoding runs on submission and offers a choice for ambiguous names.

Django’s in-memory caches hold route sets and whole hourly forecasts for 30 minutes. Forecasts are keyed per 0.1° grid coordinate and UTC date. Batches of up to 50 coordinates share a request. Changing spacing samples the stored full-resolution lines. Slider changes reuse the loaded 49 frames. An expired route set returns a prompt to compare again. The Docker service uses one threaded worker so successive requests can read the same cache. [API and deployment](docs/ARCHITECTURE.md)

## Testing

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

| Cases | Exact inputs |
| --- | --- |
| Wind, mph | 24.99, 25, 34.6, 34.99, 35, 44.99, 45, 54.99, 55 |
| Rain, in/hr | 0.099, 0.10, 0.25, 0.50, 1.00, 1.001 and 0.090 rain + 0.010 showers |
| Snow, in/hr | 0.49, 0.5, 1.0, 2.0, 3.0, 3.001 |
| Cargo, lb | 30,000/30,001 at 45 mph, 40,000/40,001 at 35 mph, and pure wind classification at zero cargo and 55 mph |

The alignment tests inject a single storm hour into the real Chicago response. An 08:00 CST departure starts at 14:00Z and reaches mile 65 at 15:00Z. The suite verifies the request parameters, rejects metric and mislabeled units, checks 14:20Z against the 15:00Z row and drives the actual plan endpoint with recorded OSRM and weather payloads. Other tests cover Chicago–Denver, DST transitions, rounded ranking ties, mileage conservation, missing coverage and reuse of routes and forecasts. [Alignment tests](tests/test_weather_alignment.py) · [Routing contract](tests/test_routing_contract.py)

The browser suite runs desktop and mobile Chromium, including accessibility checks, route selection, both recorded replays, a local slider, resampling and CSV export. After building the frontend, run `npx playwright install chromium` then `npm test` from `frontend/` with a development secret or `DJANGO_DEBUG=1`. [GitHub Actions](.github/workflows/checks.yml)

## Known limitations and next steps

The public car profile cannot check truck height, axle weight, restricted roads or low bridges. ETAs exclude traffic, stops and hours-of-service breaks. Hourly grid forecasts have spatial and temporal uncertainty. Missing provider data excludes a route from recommendation. Live results also depend on public API capacity. Replay winds describe historical modeled conditions.

Truck-specific routing and hours-of-service breaks would improve ETA accuracy. Comparing departure times would require rerunning the full route at the shifted ETAs. Looking only at a later heatmap frame cannot establish the exposure of a moving truck.
