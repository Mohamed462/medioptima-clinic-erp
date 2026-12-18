## Windows and test-fixture continuation — 2026-12-11

- Item 293 now has 20 isolated synthetic cases spanning five account roles and four data/loading states. The total is 235 applied / 65 deferred.
- Local verification: 82 pytest passed (one existing Starlette/httpx deprecation warning), Ruff, PowerShell parsing, frontend type-check, Next.js production build, and `git diff --check` passed. A Windows runner smoke and quality job is configured, with hosted Windows runtime evidence pending.

## Keyboard focus evidence — 2026-12-11

- Implemented items 207 and 209 with focused browser evidence: the visible 24-step Tab path proceeds from skip navigation through page actions and the appointment table; 22 additional Tab presses remain within the booking dialog, and Escape restores focus to its trigger.
- An emulated 200%-equivalent viewport retained the main actions without horizontal overflow, but actual browser zoom was not controllable through the browser tool, so item 201 remains deferred.
- Campaign count: 234 applied, 66 deferred.

## Accessibility smoke check — 2026-12-11

- Implemented catalog item 292: ran a Chrome DevTools Lighthouse accessibility snapshot on the signed-in synthetic workspace. Chrome 154, Arabic RTL, 1280×900: 100 score, 33 passed, no failures. The scope is this dashboard view; keyboard order, zoom, screen-reader, and additional route evidence remain open.
- Campaign count after items 207/209: 234 applied, 66 deferred.

## Contrast audit — 2026-12-11

- Implemented catalog item 198 after Lighthouse found low-contrast muted labels, table headings, and status colors. Darkened the affected foreground colors in the existing palette. Chrome 154 recheck at 1280×900 scored 100 for accessibility with 33 passed and no failures; measured affected text contrasts were at least 5.05:1. Full keyboard/screen-reader/zoom audit remains open.
- Campaign count: 231 applied, 69 deferred.

## Demo screenshots — 2026-12-11

- Implemented catalog item 284: saved loaded synthetic-demo screenshots in Arabic RTL at 1280×900 and 390×844. The mobile document width matched the viewport; the six appointment rows loaded before capture. Linked both images from the demo script and recorded their limits in the test report.
- Campaign count after item 198: 231 applied, 69 deferred.

## Mixed-direction appointment names — 2026-12-11

- Implemented catalog item 157: appointment patient names now use `dir="auto"`, isolating Arabic/Latin runs from the surrounding page direction.
- Manual Chrome 154 check at 1280×900 used a synthetic name in the disposable demo database. English LTR and Arabic RTL both rendered the full name; in RTL the computed direction was `rtl`/`isolate`, and scroll width equaled the 105 px name box. No real patient data was used.
- Campaign count after item 157: 229 applied, 71 deferred.

# Project progress

## Invoice number collision handling — 2026-12-11

- Implemented catalog item 085: generated invoice-number collisions are detected before finalizing the invoice, roll back the in-progress transaction, and return `409 DUPLICATE_INVOICE_NUMBER` from the API.
- Added database and API regression tests. Broader finance decisions on numbering scope, legacy cleanup, tax, and credit-note behavior remain open.
- Campaign count: 228 applied, 72 deferred. Full validation: `.venv/bin/pytest -q` — 62 passed in 44.42s (one Starlette/httpx deprecation warning); `.venv/bin/ruff check server.py database tests` passed; `cd frontend && npm run lint` passed; `cd frontend && npm run build` passed (45.2 kB page, 148 kB first load); catalog/disposition ID audit, Chrome 154 layout measurements at 320/375/768/1280 px, desktop Arabic/English navigation across all admin routes and patient portal, 320 px mobile menu/table checks, logical CSS layout verified at 320/768/1280 px in RTL/LTR, frontend lint/build, and `git diff --check` passed. Browser console reported a form id/name issue; screenshots could not be saved through the browser tool. The 21st UI check emitted informational hardcoded-color suggestions, unrelated to this logical-property-only change.

## Demo role sign-in — 2026-12-11

- Implemented catalog items 112–113: the login screen explains synthetic demo access and offers admin, physician, reception, and patient role choices only when the server enables local demo mode. The server already rejects demo-login requests when demo mode is disabled; production-mode tests now check all four personas.
- Manual verification: local demo displayed all four roles, and choosing reception opened the receptionist workspace. With `MEDIOPTIMA_DEMO_MODE=0` and production configuration, bootstrap returned `local_workspace_enabled=false` and the UI showed no demo-role choices.
- Campaign count: 223 applied, 77 deferred. Python tests: 60 passed (one Starlette deprecation warning); Ruff, TypeScript, optimized build (45.2 kB page / 148 kB first load), and `git diff --check` passed.


## Page-load cancellation — 2026-12-11

- Implemented catalog item 213: navigation between routes aborts the prior page-load request batch; unmount aborts pending work; an explicitly cancelled GET is not retried.
- Validation: `cd frontend && npm run lint` passed (`tsc --noEmit`); `cd frontend && npm run build` passed (44.8 kB page, 148 kB first load). A deliberate slow-network browser cancellation check is still open.
- Campaign count: 221 applied, 79 deferred.


## Active goal continuation — 2026-12-11

- Implemented catalog items 013–014: reception staff can check in today's scheduled or confirmed appointment; the check-in time and staff actor are stored separately from appointment status and shown in localized history. Duplicate check-in is rejected and patient access is denied.
- Validation: `.venv/bin/pytest -q` — 60 passed (one Starlette/httpx deprecation warning); `.venv/bin/ruff check server.py database tests` passed; `cd frontend && npm run lint` passed; `cd frontend && npm run build` passed (44.7 kB page, 147 kB first load). `git diff --check` passed. The focused Arabic desktop check-in scenario also passed in a disposable synthetic demo. Full desktop walkthrough, mobile, keyboard, screen-reader, and broader browser checks remain open.
- Campaign count at that check-in slice: 220 applied, 80 deferred. No real patient data or external service was used.


## Worker continuation — 2026-12-11

- Continued the 300-item campaign from 122 applied to 146 applied (143 behavior improvements and 3 campaign evidence/working-tree practices); 154 remain deferred. This is 24 newly completed catalog items, not 75.
- Added own-appointment reschedule requests backed by an appointment-linked waitlist row, duplicate-open-request enforcement at the database, and patient-facing privacy redaction for waitlist health flags.
- Added staff rescheduling with conflict checks and stable appointment IDs; status-history access is ownership-scoped, with staff-only reasons withheld from the patient view.
- Added field-scoped patient/physician validation, patient duplicate review before profile creation, a quick pending-confirmation filter, accessible dialog focus trapping/restoration, and retry/timeout handling for safe GET requests while retaining the last valid view on refresh failure.
- Added configurable self-cancellation window, generated receipt references, audited payment reversal with original ledger entries preserved, configurable invoice prefixes, and daily collection totals by method/currency.
- Final checks: `.venv/bin/pytest -q` — 59 passed, 1 Starlette/httpx deprecation warning; `frontend/npm run lint` passed; `.venv/bin/ruff check server.py database tests` passed; `frontend/npm run build` passed. Latest additions were not manually browser-tested; mobile, keyboard-only, screen-reader, production security, and deployment checks remain open.

## Current campaign — 2026-12-10

- Added a 300-item improvement catalog with 122 applied rows and 178 deferred. The applied count includes 119 code/UI behavior changes plus 3 campaign evidence/working-tree practices; the catalog is not presented as 300 completed features.
- Updated the supported frontend: local-date handling; stale request guards; Arabic diacritic and Latin accent search normalization over relevant fields; functional dashboard section links; sign-out and language persistence errors; accessible navigation, search, loading/toast status, table captions/header scopes, and named dialogs; zero-valued risk scores now render.
- Expanded patient, physician, appointment, and billing workflows with profile edits, schedule blocks, same-patient overlap prevention, cancellation audit reasons, patient history/privacy filtering, clinic contact support, invoice aging and due dates, password visibility handling, and bilingual payment labels.
- Added patient waitlist self-service in the portal: linked patients can review their open requests and cancel one after confirmation. The page uses existing patient-scoped list/delete endpoints.
- Final checks for this worker pass: `.venv/bin/python -m pytest -q tests` — 53 passed, one Starlette/httpx deprecation warning; frontend lint and optimized build passed; `git diff --check` passed. The earlier temporary browser review confirmed the Arabic desktop workspace with navigation and table semantics; it did not cover this expanded UI batch. Mobile viewport and keyboard-only reviews remain unverified.

- Confirmed the supported product path is Next.js App Router + Starlette + SQLite; clarified that `app.py`, `templates/`, `static/`, and embedded Streamlit renderers are legacy prototype code.
- Reconciled architecture, technical decisions, readiness risks, and QA reporting with the checked-in source, current test commands, and saved model metadata.
- Corrected desktop direction handling: Arabic RTL sidebar now sits on the right and English LTR sidebar on the left. Added an always-visible synthetic-demo warning in both languages.
- Python/API/domain suite: `.venv/bin/python -m pytest -q tests` — 45 passed, one Starlette/httpx deprecation warning.
- Frontend `npm run lint` and `npm run build` passed after the direction and copy changes.
- Manual browser smoke check loaded seeded synthetic clinic records, the clinic overview, today schedule, advisory risk alert, and language toggle in both Arabic and English. A handset viewport override was unavailable; mobile behavior is not claimed as visually verified.
- Production readiness remains blocked by the missing tenant boundary, managed persistence and tested recovery, shared rate limiting/monitoring, deployment/rollback controls, and local clinical validation. No patient data was used and no retraining was performed.

## Historical prototype record

Earlier project milestones implemented a Streamlit prototype, SQLite schema, scheduling logic, and a no-show model. Those entries are not evidence that the old UI is currently supported or that the old stratified-split test report is current. The active model evidence is the patient-grouped evaluation in `models/model_metadata.json` and [MODEL_CARD.md](MODEL_CARD.md); see [TEST_REPORT.md](TEST_REPORT.md) for the current test run.


## Worker continuation — 2026-12-11 (campaign completion)

- Continued from 122 to 197 applied catalog items, completing 75 additional catalog items; 103 candidates remain deferred. Every applied item has a source or check reference in `ENHANCEMENT_CATALOG.md`.
- Added optimizer ranking explanations, localized breadcrumb direction, visible required-field markers, keyboard-focusable table scrollers, dismissible success notices, offline state, localized count grouping, and a last-refresh timestamp. Sign-out now guards repeated attempts, announces progress and success, and retains the current session on failure.
- Added validated request correlation IDs echoed in response headers and attached to client HTTP error objects. Added a warning for small model-comparison groups and retained a fairness limitation note.
- Checks: `.venv/bin/pytest -q` — 59 passed (46.77s, one Starlette/httpx deprecation warning); `.venv/bin/ruff check server.py database tests` passed; `frontend/npm run build` passed (44.5 kB page, 147 kB first load); `frontend/npm run lint` passed after running separately from the build; `git diff --check` passed before this log update and will be rerun.
- Latest changes were not manually browser-tested. No patient data, deployment, merge, or model retraining. Existing untracked assets remain untouched.
