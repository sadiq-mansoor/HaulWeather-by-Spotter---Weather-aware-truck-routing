# Verification record

Verified locally on 6 December 2026 (Asia/Karachi).

| Check | Observed result |
| --- | --- |
| Django unit/regression/API suite | 40 tests passed |
| Desktop and mobile browser suite | 12 tests passed |
| Automated accessibility | No axe WCAG A/AA violations in checked initial/result states; mobile table keyboard access verified |
| Production frontend build | Passed; JavaScript approximately 114 kB gzip and CSS approximately 12 kB gzip |
| Django system check | No issues |
| Ruff lint and formatting | Passed |
| Prettier formatting | Passed |
| Python dependency consistency | `pip check` passed |
| JavaScript dependency audit | 0 reported vulnerabilities |
| Example HTTP smoke test | 3 routes, Route 2 preferred, 0 missing forecast miles |
| Live HTTP smoke test | Denver to Cheyenne: 3 routes, Route 1 preferred, 0 missing forecast miles |
| Desktop/mobile screenshots | Captured from the running app; example data visibly labeled |
| Local Docker execution | Not run: Docker executable unavailable; container build/smoke job included in CI |

The live run is point-in-time evidence, not an availability guarantee. An earlier run returned one route and missing weather during provider failures. The app reported those limitations instead of inventing alternatives or treating missing data as safe. A later verified run returned three distinct routes with complete coverage.

Browser automation checks use real Django and synthetic example data; selected failure responses and map tiles are intercepted so those tests are repeatable without upstream services. The documentation screenshots use actual online basemap requests. They are not evidence that simulated example routes follow real roads.

Locally tested with Python 3.11.9, Node.js 24.9.0, and Chromium; CI targets Python 3.12 and Node.js 24. The test runner uses mobile viewport/device emulation. This is not a physical-device test or accessibility certification.

GitHub CI, hosted deployment, and Loom completion must be recorded after their external results are verified. No hosted application or Loom recording is claimed by these local checks.
