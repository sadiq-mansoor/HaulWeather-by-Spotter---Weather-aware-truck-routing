# HaulWeather · eight-minute recording guide

Use a 42,000 lb cargo load and Auto spacing. Both recorded scenarios use the April 2024 Front Range forecast. Keep the planner, the backend source and a terminal open.

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:30 | Open the trip form and choose **Replay Front Range storm**, or open `/?scenario=storm`. | “This planner compares what the truck will encounter when it reaches each part of its route. In this replay Route 3 wins because it has 29.2 fewer Severe miles than the next eligible route.” |
| 0:30–1:35 | Select Route 2. Open the mile-20 checkpoint or its table. | Read the timestamp with its Mountain zone label. At 38.7 mph the base risk is High. A 42,000 lb payload crosses the strict 40,000 lb rule and raises it to Severe. Show the separate gust reading. |
| 1:35–2:30 | Change spacing to 25 miles. Inspect the updated mile totals. Slide to +1h and +2h with a selected route. | The road geometry is reused. Each checkpoint owns the road to the halfway marks. Rectangles use the cargo-adjusted risk at each cell center and the truck follows the selected route’s elapsed clock. The slider starts at replay now. |
| 2:30–3:30 | Switch back to Auto, then choose **Replay foothills closure**. | At origin the wind is 46.1 mph. All three options cross the 30,000 lb rule and have No Travel mileage. The app withholds a recommendation and gives a separate comparison of the blocked options. |
| 3:30–4:25 | Open `trip/routing/risk.py` and `trip/services/openmeteo.py`. | Trace the two inclusive upper limits and the unit check. Show the saved Chicago JSON. The provider actually labels mph as `mp/h` and snowfall as `inch`. Adding rain and showers must preserve the 0.10-inch boundary. |
| 4:25–5:10 | Open `routing/ranking.py` under `trip/`. | Point out eligibility, then Severe miles, High miles, one-decimal weighted average, and adjusted drive time. Explain why a longer route can win. |
| 5:10–6:00 | Run `python -m pytest tests/test_weather_alignment.py -q`, then `python -m pytest -q`. | “At 08:00 Chicago in winter the origin reads 14:00Z. A 65-mile segment takes at least an hour, so the destination must read the only storm, at 15:00Z. The test checks the number that actually reaches the classifier.” |
| 6:00–7:30 | Show the README decisions table. | Cover four choices: cargo vs gross, No Travel eligibility, nearest-checkpoint mileage, and origin-local departure with UTC matching. Use the 14:20Z example to explain preceding-hour precipitation. |
| 7:30–8:00 | Return to the comparison map. | Explain car-profile restrictions, forecast uncertainty and excluded rest breaks. Truck-aware routing and hours-of-service timing would change both the road choice and when it encounters weather. |
