# Architecture and API

Django runs as a Vercel Python serverless function. The Vercel build script builds the React application, Django collects those assets, and Vercel serves them from its CDN. The frontend and API share one origin, so CSRF cookies and headers work without a proxy or a second service.

There are no database models. Django's in-memory cache stores short-lived route sets and forecasts per function instance. Serverless instances do not share that cache; a cold start or another instance may expire a handle, and users can submit a fresh comparison. Persistent route handles across instances would require an external cache, which is not included in this stateless assessment build. Docker remains available for local development.

| Endpoint | Behavior |
| --- | --- |
| `GET /api/health/` | Process health |
| `GET /api/csrf/` | Set CSRF cookie for API submissions |
| `GET /api/places/?q=Springfield` | Return candidate locations on submit. Coordinates bypass external geocoding. |
| `POST /api/plan/` | Validate the cargo, departure and spacing. Return scored routes and a handle for corridor weather. |
| `GET /api/heat/{heatId}/` | Return non-overlapping cell bounds and 49 integer or null risk values per cell. |

Example plan body for the recorded storm:

```json
{"scenario":"storm","load":42000,"spacing":10}
```

For live weather, omit the scenario and supply `origin` and `destination` objects with `lat` and `lon`. Use either `departureLocal` as an origin-local ISO wall time, `departure` as an offset-bearing timestamp, or `leaveInOneHour: true`. Send `spacing: null` for Auto. POSTs require JSON and the CSRF header.

The result includes `zone`, `routeSet`, `heatId`, `departure`, `heatStart`, `recommended` and `leastBad`. Each route contains its adjusted duration, ETA, distance, risk-colored road sections, checkpoint forecasts, risk miles and ranking reason. Raw and one-decimal ranking averages are separate fields. A resample sends the returned `routeSet`, original departure and cargo, and the new spacing. Route and corridor handles expire after 30 minutes. Unknown dates, units or coordinates never default to calm weather.

A 400 explains an invalid trip, 409 an expired handle, 413 an oversized POST, 415 a wrong media type and 502 a provider error such as unexpected forecast units. A failed weather batch leaves its points unknown, while available batches retain their data. Failed and missing responses are retried on later comparisons. Transient connection failures get one retry within the request budget.

See the [decisions and formulas](../README.md) for the 65 mph segment clock, forecast-hour selection, geographic sampling and ranking.
