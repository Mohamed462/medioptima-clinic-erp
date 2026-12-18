# Changelog

## 2026-12-11 — local synthetic-demo campaign

- Expanded appointment, patient portal, billing, admin, validation, Arabic/English, accessibility semantics, and request recovery workflows; mixed Arabic/Latin appointment names now receive automatic direction isolation (item 157), and desktop/mobile Arabic demo reference screenshots are included (item 284), and the audited muted/status colors meet the measured text contrast threshold (item 198), a focused Lighthouse accessibility check is recorded (item 292), and keyboard order/modal containment checks pass (items 207 and 209). See [ENHANCEMENT_CATALOG.md](ENHANCEMENT_CATALOG.md) for item-level evidence and deferred status.
- Added a disposable Linux/macOS demo launcher that isolates SQLite in a temporary directory, a local quality workflow for API/frontend checks, and a deferred-item disposition map.
- Added UTF-8 console settings and a disposable Windows launcher smoke check to `run.bat`, plus Python/frontend checks to Windows CI; added explicit 20-case isolated synthetic fixtures for item 293.
- Updated the product, architecture, test, and release-risk guides to distinguish verified local behavior from manual, policy-dependent, clinical, and production checks.
- No patient data was used, no model retraining occurred, and no deployment or merge was performed.

The automated check results for the final working tree are recorded in [TEST_REPORT.md](TEST_REPORT.md). The changelog describes the campaign scope; it does not imply that deferred browser, clinical, security, or production checks passed.
