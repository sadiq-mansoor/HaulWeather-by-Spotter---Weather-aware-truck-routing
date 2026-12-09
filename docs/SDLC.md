# Development lifecycle

This is a lightweight lifecycle appropriate to an assessment project. It records concrete work and release gates without claiming operational maturity that has not been demonstrated.

| Phase | Work and evidence | Exit condition |
| --- | --- | --- |
| Requirements | User brief mapped in `ACCEPTANCE.md`; evaluation weight favors correctness and map UX | Every requirement has a behavior, test, or explicit qualification |
| Analysis | Resolve overlapping thresholds, three-route feasibility, time zones, provider failures, and truck-profile limitations | Decisions are consistent between code, interface, and documentation |
| Design | Same-origin React/Django app; provider adapter, planner, risk module, separate UI components | Request/data flow and failure behavior documented in `ARCHITECTURE.md` |
| Implementation | Route/detour selection, ETA sampling, weather units, risk mileage, ranking, map, preloaded heatmap | No synthetic weather enters live comparisons; no missing data appears safe |
| Verification | Django tests, Playwright desktop/mobile flows, axe checks, formatting, build, dependency audit, live smoke test | Required local checks pass; remaining integration uncertainty is recorded |
| Release | GitHub source, CI, Docker build, Vercel serverless build, secret/host configuration | Remote commit verified; hosting becomes live and passes smoke checks |
| Presentation | Eight-minute `WALKTHROUGH.md`, demo data clearly labeled, limitations explained | Actual Loom recording and sharing permissions verified |
| Maintenance | Repeat tests after rule/provider changes; review quotas and dependency advisories | Future changes include relevant regression coverage and release checks |

## Decisions that protect correctness

- **Three distinct options:** ask for alternatives, then try valid detours. Never clone a route to satisfy a count. Explain shortfalls.
- **Boundary overlap:** assign shared rain/snow boundaries to the higher risk band; honor strict `>1.00` rain and `>3.0` snow No Travel rules.
- **Risk versus time:** follow the stated lexicographic order. Time breaks a weather-score tie; it does not outweigh severe exposure.
- **Unknown data:** preserve known results, show unknown coverage, and exclude incomplete routes.
- **Two clocks:** arrival-time forecasts decide route risk. The slider examines one forecast instant across the whole corridor.
- **Prototype scope:** a weather comparison does not establish legal truck access, real-time traffic, or safe driving conditions.

## Maintenance runbook

For a routing or forecast failure, inspect the service response and quotas first. Keep user-facing errors concise and preserve partial coverage; do not substitute the example dataset into a live request. If a provider changes units/schema, add a regression fixture before adapting the parser.

For a deployment failure, identify whether build, startup, or health checks failed. Deploy the corrected commit, wait for the terminal live status, and rerun the example and live smoke tests. Rollback only to a known verified commit; this app has no database migration state to reverse.

Before expanding beyond assessment traffic, address public-API usage limits, shared throttling, observability, caching expiry, privacy retention, and truck-specific routing. These are future production tasks, not completed phases hidden behind a “production-ready” label.
