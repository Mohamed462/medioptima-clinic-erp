# Test and quality report

**Verification date:** 2026-12-11
**Scope:** Local source checkout; synthetic test database; no patient data
**Status:** Local checks passed. This is not a production, security certification, accessibility conformance, or clinical validation report.

## Automated checks

| Command | Result | Limit |
| --- | --- | --- |
| `.venv/bin/pytest -q` | **82 passed** in 29.59s; one Starlette deprecation warning because `starlette.testclient` currently uses `httpx` (2026-12-11). | Exercises Python domain and API paths; does not test deployment or multi-process behavior. |
| `cd frontend && npm run lint` | **Passed** (`tsc --noEmit`, 2026-12-11). | Type checking only; there is no configured frontend unit-test or browser-test runner. |
| `cd frontend && npm run build` | **Passed** on Next.js 15.5.29; static `/` route generated (45.2 kB page, 148 kB first load, 2026-12-11). | Build success does not validate every interactive flow or production hosting configuration. |
| `.venv/bin/ruff check server.py database tests` | **Passed** (2026-12-11). | Python lint only; does not check other project paths. |
| `git diff --check` | **Passed** (2026-12-11). | Whitespace/conflict-marker check only. |
| `bash -n run_demo_isolated.sh` | **Passed** (2026-12-11). | Shell syntax only; launcher was not run interactively. |
| `pwsh` parser on `scripts/smoke_windows.ps1` | **Passed** (2026-12-11). | Syntax validation on Linux is not a Windows runtime test. |
| Windows CI (`run.bat` smoke + Python/Ruff + npm lint/build) | **Configured; pending hosted run**. | Windows execution is not claimed until the workflow runs on a Windows runner. |

The repository has no evidence for the old report's 17-test total, seven Streamlit `AppTest` renders, or its dated Chrome QA claims as current checks. `app.py` and the Streamlit renderers are legacy prototype code and are not the supported launch path.

## Manual browser smoke check

A desktop browser inspection was completed earlier in this campaign using the Starlette API backed by a temporary synthetic SQLite database at `/tmp/medioptima-campaign-worker.db`. It confirmed the Arabic workspace and basic table/navigation semantics. The appointment, rescheduling, profile-validation, and billing additions from 2026-12-11 were not manually rechecked in a browser. No mobile viewport or screen-reader verification is claimed.

Additional manual check on 2026-12-11: the disposable demo launcher started the Next.js + Starlette app with a temporary synthetic database. In the Arabic desktop appointment list, reception check-in for today's synthetic appointment (Sophia Taylor) showed the success notice, left lifecycle status as `scheduled`, and added a localized `وصل` event to appointment history. This remains a focused single-workflow check; it does not complete the full desktop Arabic/English walkthrough or verify mobile workflows, keyboard-only, screen-reader, console, or cross-browser behavior.

Login control check on 2026-12-11: in local demo mode, all four synthetic role choices appeared after sign-out and selecting Reception opened the receptionist workspace. In a production-configured local run with `MEDIOPTIMA_DEMO_MODE=0`, the API reported `local_workspace_enabled=false` and the rendered login page contained no demo-role buttons. The API test also denied admin, physician, receptionist, and patient demo-login attempts in production mode. These checks do not constitute deployment certification.

Logical layout check on 2026-12-11: after replacing sidebar positioning/content offsets/nav alignment and table header alignment with logical properties, Chrome 154 showed the sidebar at the LTR left edge (0–258 px) and RTL right edge (1007–1265 px at a 1280 px viewport), with the content margin following inline-start. At 768 px the RTL rail was 230 px and remained on the right. At 320 px the RTL mobile drawer opened at the right edge (45–320 px), the LTR drawer at the left (0–275 px), and neither widened the document beyond 320 px. Computed navigation and table header alignment resolved to `start`; LTR numeric cells preserve `end`. Frontend lint/build passed. The 21st check reported informational hardcoded-color token suggestions across the existing stylesheet; no color changes were part of this slice.

Responsive and bilingual route check on 2026-12-11: Chrome 154 on Linux, using the disposable synthetic launcher, checked the workspace at 320, 375, 768, and 1280 CSS px. `document.documentElement.scrollWidth` matched the viewport at each width. At 320/375 px the appointment table used a local horizontal scroll container (294/349 px client width against 802 px table content); a 100 px RTL scroll offset was accepted at 320 px without widening the page. The mobile drawer opened at 320 px; choosing Appointments navigated and closed it. All ten admin navigation routes (clinic workspace, overview, appointments, patients, physicians, no-show risk, waiting list, schedule optimization, governance/audit, billing) and the patient portal were visited in both English and Arabic. Page headings and `lang`/`dir` values matched; the sidebar was on the right in RTL and left in LTR; language switching kept the current workspace or portal. The console showed the React DevTools info message and a browser issue reporting up to 60 form fields without `id` or `name` during the route traversal; inspected billing inputs had visible labels/ARIA names. No JavaScript exception appeared while navigating. The browser tool rejected its direct file-path option; later screenshot bytes were saved into the workspace through the local capture workflow (item 284). This did not cover every form workflow, 200% zoom, keyboard-only workflow, contrast measurement, screen-reader review, or mobile interaction at every width.

The API returned successful workspace responses during the browser pass. The browser used for this pass did not expose a viewport override, so mobile layout was reviewed in responsive CSS but not verified at a rendered handset width. The RTL rail-placement defect found in the earlier desktop Arabic view was corrected and rechecked: Arabic places the rail on the right; English places it on the left. Keyboard-only and screen-reader passes remain outstanding. Added a skip link, visible keyboard-focus styling, reduced-motion rules, and larger coarse-pointer navigation targets. Search/refresh controls have accessible names; live result counts announce updates; invoice and profile dialogs reference visible headings. This is not a complete accessibility audit. The expanded patient, physician, billing, refresh-status, and request-correlation workflows in the latest worker pass were not manually rechecked in a browser.

See [ENHANCEMENT_CATALOG.md](ENHANCEMENT_CATALOG.md) for the 300-item improvement backlog. It currently marks 235 items applied and 65 deferred; see the catalog for per-item evidence and the distinction between behavior work and campaign evidence. Cataloging an item does not count it as implementation. The open items have owners, prerequisites, milestones, and acceptance evidence in [DEFERRED_DISPOSITION.md](DEFERRED_DISPOSITION.md).

## Model evidence

The model results below are copied from `models/model_metadata.json` and summarized in [MODEL_CARD.md](MODEL_CARD.md). They describe one patient-grouped, non-temporal holdout of public historical Brazilian outpatient data, not local clinic performance.

| Metric | Test result |
| --- | ---: |
| Rows (train / test) | 88,308 / 22,219 |
| Patient overlap | 0 |
| ROC-AUC | 0.7236 |
| PR-AUC | 0.3511 |
| Precision / recall at 0.50 | 0.3053 / 0.8146 |
| Balanced accuracy at 0.50 | 0.6706 |
| Brier score | 0.2136 |

The test rate is not evidence of temporal generalization, local calibration, clinical benefit, or fairness. The indicator must remain advisory and reviewed by staff.

## Outstanding checks

- Verify rendered mobile widths, keyboard navigation, modal focus handling, and screen-reader labels.
- Add a maintained browser automation suite for staff/patient workflows and role boundaries.
- Complete the manual scenarios in [BROWSER_SMOKE_CHECKLIST.md](BROWSER_SMOKE_CHECKLIST.md), capture desktop/mobile screenshots, and record browser/version, viewport, and outcomes.
- Run security, backup/restore, deployment, and rollback reviews against the intended hosting environment.
- Reconcile the auxiliary exploratory model comparison in `project_docs/MODEL_BENCHMARK_RESEARCH.md` against artifact metadata before using its values in presentations. Do not retrain or select a model from these campaign checks.

## Mixed-direction appointment name check — 2026-12-11

- Implemented catalog item 157: the patient name in appointment rows now uses automatic direction isolation (`dir="auto"`).
- Manual browser check in Chrome 154 on Linux at 1280×900 used only the disposable synthetic demo database. The test name was `نور Amina Al-Mansoor`, attached to the synthetic Amina appointment; English LTR and Arabic RTL modes both rendered the row. In RTL mode the computed name direction was `rtl`, `unicode-bidi` was `isolate`, and the entire name fit within the 105 px name box (scroll width 105 px). The screenshot visually confirmed the Arabic/Latin ordering at the row. No real patient data was used.

## Mixed-direction appointment names and demo screenshots — 2026-12-11

- Item 157: appointment patient names use `dir="auto"`. Chrome 154 on Linux at 1280×900 rendered synthetic `نور Amina Al-Mansoor` in English LTR and Arabic RTL. In RTL, computed direction was `rtl` with `unicode-bidi: isolate`; the full name fit in its 105 px box without overflow. The data was changed only in the disposable demo SQLite DB, which was removed when the launcher stopped.
- Item 284: saved and refreshed screenshots after the contrast fixes from a freshly loaded Arabic RTL local demo: [desktop, 1280×900](demo-screenshots/desktop-ar-rtl.png) and [mobile, 390×844](demo-screenshots/mobile-ar-rtl.png). The mobile document width matched the 390 px viewport; six synthetic appointment rows had loaded before capture. No real patient data was used. These are reference captures, not a full responsive or accessibility sign-off.

## Contrast and accessibility audit — 2026-12-11

- Implemented catalog item 198. Chrome 154 Lighthouse snapshot audit on the Arabic RTL workspace at 1280×900 initially reported ten low-contrast nodes: breadcrumb, refreshed timestamp, stat labels, table headings, scheduled status, high-risk percentage, and section eyebrows. `frontend/app/styles.css` now uses a darker muted token for these text roles, a darker scheduled status color, and a darker high-risk label color without changing the backgrounds.
- Recheck: Lighthouse accessibility score 100, 33 passed, 0 failed. Browser-computed contrast ratios for the affected visible text were 5.05:1 or higher. The report is scoped to this loaded workspace view; it does not replace keyboard-only, screen-reader, 200% zoom, or full-route verification (item 292 and related items remain deferred).

## Accessible-name, role, label, and focus checks — 2026-12-11

- Implemented catalog item 292 with a repeatable Chrome DevTools Lighthouse accessibility snapshot on the signed-in synthetic workspace route. Chrome 154 on Linux, Arabic RTL, 1280×900: 100 accessibility score, 33 passed, 0 failed. This records automated accessibility checks for the current dashboard view only; it does not establish focus order across all routes, keyboard-only use, screen-reader behavior, or zoom support. Items 201 and 207–209 remain open for those separate checks.

## Keyboard order and modal focus containment — 2026-12-11

- Item 207: in Chrome 154 on Linux, Arabic RTL, 1280×900, 24 Tab presses traversed the visible skip link, sidebar navigation, sign-out, top-bar language control, page actions, refresh, dashboard summary, appointment table scroller, and row action. Every focused item showed a visible 3 px solid focus outline; the sequence followed the page structure.
- Item 209: with the New appointment trigger focused, opening the booking dialog placed focus in its heading. Twenty-two Tab presses remained inside the modal. Escape closed it and returned focus to the New appointment button.
- Item 201 remains deferred. A 640×450 CSS viewport at device scale factor 2 (the effective layout viewport of a 1280×900 display at 200% zoom) kept the document within 640 px and all four primary page actions visible. This was an emulated equivalent viewport, not a direct browser zoom control, so the requested 200% browser-zoom pass is still required.
