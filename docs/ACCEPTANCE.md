# Requirements and acceptance

This matrix follows the supplied Full Stack Developer brief. “Implemented” describes code; “verified” requires observed test evidence. External deliverables are tracked separately. Do not interpret this document as a claim of 100% submission completion.

## Functional requirements

| Requirement | Implementation / acceptance evidence | Qualification |
| --- | --- | --- |
| React + Django | React components, Django views, same-origin production build | No database needed |
| Origin, destination, departure, load | Labeled inputs, city confirmation, local-time explanation, server validation | City/postcode coverage depends on geocoder |
| Three routing options | Alternatives request plus bounded detour search; three deterministic example routes | Three distinct live routes cannot be guaranteed for all locations or outages |
| 10 / 25 / 50 mile checkpoints | Origin, regularly spaced checkpoints, destination | Maximum 510 combined points |
| Weather at arrival | Segment-time interpolation; hourly forecast alignment | Missing annotations use a labeled distance fallback |
| Exact risk/load rules | Boundary tests for wind/rain/snow and strict load inequalities | Exactly 1.00 rain and 3.0 snow stay Severe |
| Recommendation order | Severe miles, High miles, distance-weighted average, time | No Travel and incomplete routes excluded |
| Routes and checkpoints on map | Selectable geometry, risk markers, ETA/weather popups, route summary popups | General driving profile, not verified truck routing |
| Route summaries | Distance, drive time, arrival, risk miles, highest and average risk | Drive time excludes traffic and breaks |
| Corridor heatmap | Non-overlapping corridor cells with discrete load-adjusted risk | Not a continuous radar/forecast raster |
| 0–48 hour slider | 49 frames from now (or replay now); local redraw | Does not change checkpoint ETA risk or ranking |
| Clarity and performance | Separate form/map/results; route explanation; empty/loading/error states | Desktop/mobile browser verification required |
| Code quality | Separated components and modules, format/lint checks, regression tests | See verification record below |
| Documentation and walkthrough | Quick start, architecture, this matrix, SDLC, recording script | Recording itself is a separate deliverable |

## Verification record

See `VERIFICATION.md` for the dated results of backend, browser, accessibility, build, and live-provider checks. Automated accessibility checks cover a subset of WCAG; they are not a certification or substitute for assistive-technology testing. Browser tests emulate mobile Chromium rather than proving behavior on every physical phone/browser.

## Submission deliverables

| Deliverable | Status |
| --- | --- |
| Public GitHub repository | Existing public repository at `github.com/sadiq-mansoor/Spotter-HaulWeather---Weather-aware-truck-routing`; current workspace changes still need to be pushed |
| Hosted application | Full-stack Vercel serverless deployment is prepared; no live URL has been verified |
| 5–10 minute Loom walkthrough | Eight-minute recording guide and screenshots are prepared; no Loom recording or share link has been verified |

Add hosted and Loom URLs only after publishing and verifying them. The repository link alone does not include the current unpushed changes.

## Release check

1. Run backend tests, lint/format checks, production build, and desktop/mobile browser tests.
2. Inspect the landing page, example result, selected checkpoints, heatmap, and narrow layout.
3. Run one live comparison and record route count, coverage, and provider errors honestly.
4. Verify the pushed commit and GitHub Actions status.
5. Verify the deployed health endpoint, production assets, CSRF-protected example POST, and one live trip.
6. Record 5–10 minutes, then open the Loom link using the intended sharing permissions.
