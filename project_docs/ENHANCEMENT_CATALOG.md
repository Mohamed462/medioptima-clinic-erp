# Improvement campaign catalog

**Date:** 2026-12-11  
**Scope:** UI and workflow audit of this local synthetic-data demo. Each row is one actionable improvement candidate, not a claim that the feature is implemented. `Applied` means the change is in the working tree and supported by the checks listed below; `Deferred` means it remains work to do. No patient data, production deployment, or model retraining was used.

**Count:** 300 catalog items; 235 applied; 65 deferred. IDs 001–270 are behavior candidates; IDs 271–300 are campaign evidence and working-tree practices. `Applied` means the behavior or evidence artifact is present in this working tree and referenced below; it is not a production shipment claim. Deferred items remain scoped backlog.

## Scheduling and reception (001–030)

| ID | Improvement | State |
|---|---|---|
| 001 | Use the browser's local calendar date when choosing tomorrow as the booking default. | Applied |
| 002 | Show the physician's assigned room alongside the shift in the day schedule. | Applied |
| 003 | Filter appointment and risk-review rows by a selected date range. | Applied |
| 004 | Filter appointment and risk-review rows by physician. | Applied |
| 005 | Filter appointment/risk rows by lifecycle status and waiting requests by priority. | Applied |
| 006 | Sort the appointment register by date and time in both directions. | Applied |
| 007 | Prevent booking a physician whose working hours exclude the selected slot. | Applied |
| 008 | Show a conflict message when another visit occupies the selected physician slot. | Applied |
| 009 | Use the clinic's local date for date-dependent booking and appointment actions. | Applied |
| 010 | Keep the selected appointment date when a slot recommendation refreshes. | Applied |
| 011 | Explain why each recommended slot was ranked ahead of the next option. | Applied |
| 012 | Display the appointment's local timezone near time inputs and summaries. | Applied |
| 013 | Let reception mark a patient as arrived from the appointment row. | Applied |
| 014 | Add a checked-in state to the appointment timeline. | Applied |
| 015 | Show appointment details and the resulting status change before confirming cancellation. | Applied |
| 016 | Require a cancellation reason and retain it in the audit history. | Applied |
| 017 | Add a reschedule action that preserves the original appointment reference. | Applied |
| 018 | Offer a quick filter for appointments needing confirmation. | Applied |
| 019 | Prevent overlapping active appointments for the same patient across physicians. | Applied |
| 020 | Show today's appointment count beside each physician's name. | Applied |
| 021 | Let linked patients download calendar invitations for their upcoming appointments. | Applied |
| 022 | Show a date-navigable physician schedule with appointments, open slots, breaks, and blocked periods. | Applied |
| 023 | Provide an appointment detail view with history and current state. | Applied |
| 024 | Keep the list position after an appointment status update. | Applied |
| 025 | Preserve active filters when the user returns from a detail view. | Applied |
| 026 | Add a clear-filters control when any appointment or risk filter is active. | Applied |
| 027 | Distinguish empty data from no matches across appointment, waitlist, and audit searches. | Applied |
| 028 | Prevent repeated appointment form submission while a save request is pending. | Applied |
| 029 | Confirm a waitlist removal before invoking the audited delete action. | Applied |
| 030 | Remove no-op section actions and route dashboard shortcuts to their real pages. | Applied |

## Patient, clinician, and portal workflows (031–060)

| ID | Improvement | State |
|---|---|---|
| 031 | Search patient records by name, ID, phone, and email fields only. | Applied |
| 032 | Search physician records by name, ID, phone, email, specialty, and work days. | Applied |
| 033 | Add a patient detail panel with contact information and visit history. | Applied |
| 034 | Add a physician detail panel with specialty, hours, and assigned visits. | Applied |
| 035 | Show the patient's preferred display name in booking and portal views. | Deferred |
| 036 | Let staff edit patient contact details through a profile form and record the change in the audit log. | Applied |
| 037 | Validate patient phone numbers according to the selected country. | Deferred |
| 038 | Add a duplicate-patient review flow before merging records. | Applied |
| 039 | Show the fields that will be merged before confirming a duplicate merge. | Deferred |
| 040 | Let a patient cancel within the clinic's configured cancellation window. | Applied |
| 041 | Let a patient request rescheduling without editing a confirmed visit directly. | Applied |
| 042 | Scope portal rows to the linked patient and show a support state when linkage is missing. | Applied |
| 043 | Let patients review and cancel their own open waiting-list requests from the portal. | Applied |
| 044 | Add a patient-facing visit preparation checklist. | Applied |
| 045 | Show the clinic contact route on the patient portal. | Applied |
| 046 | Add an accessible appointment history timeline to the portal. | Applied |
| 047 | Show the physician's available hours before the patient chooses a date. | Applied |
| 048 | Explain the difference between a requested and confirmed patient visit. | Applied |
| 049 | Show the last update time on patient appointment details. | Deferred |
| 050 | Allow a patient to correct contact information through a reviewed request. | Deferred |
| 051 | Add a contact preference field with an explicit opt-in state. | Deferred |
| 052 | Display the selected contact preference before staff send a reminder. | Deferred |
| 053 | Prevent portal content from showing staff-only follow-up notes. | Applied |
| 054 | Add a patient-visible accessibility preference field. | Deferred |
| 055 | Show physician working days in the physician directory. | Applied |
| 056 | Add a physician unavailability calendar with an audit record. | Applied |
| 057 | Block new bookings inside physician unavailability windows. | Applied |
| 058 | Provide a team handoff note attached to the visit, with role checks. | Deferred |
| 059 | Show the owner and next action for each unresolved patient request. | Deferred |
| 060 | Let linked patients request an earlier appointment through the clinic waiting list. | Applied |

## Billing and clinic operations (061–090)

| ID | Improvement | State |
|---|---|---|
| 061 | Show invoice payment history and outstanding balance together. | Applied |
| 062 | Prevent a payment amount greater than the current invoice balance. | Applied |
| 063 | Require a currency-aware amount and format it consistently. | Applied |
| 064 | Guard payment form submission against repeated clicks while the request is pending. | Applied |
| 065 | Show a receipt reference after a payment is recorded. | Applied |
| 066 | Add a printable receipt view linked to the invoice. | Applied |
| 067 | Show invoice creation date, due date, and overdue status separately. | Applied |
| 068 | Filter by invoice status, including overdue amounts, and identify overdue rows. | Applied |
| 069 | Preserve invoice filters when returning from invoice details. | Applied |
| 070 | Show the visit reference on invoices created from an appointment. | Applied |
| 071 | Warn before voiding an invoice and explain the audit effect. | Applied |
| 072 | Block invoice voiding after any payment is recorded. | Applied |
| 073 | Provide a credit-note workflow for correcting a paid invoice. | Deferred |
| 074 | Add per-line tax display where the clinic configures tax. | Deferred |
| 075 | Validate invoice line quantity and unit price before submission. | Applied |
| 076 | Keep invoice totals synchronized with line item edits. | Applied |
| 077 | Guard invoice and team-record submissions while the save request is pending. | Applied |
| 078 | Explain that card payments are records only when no processor is configured. | Applied |
| 079 | Export the filtered appointment list as CSV using the active status, physician, date, and search filters. | Applied |
| 080 | Add a cash collection summary by day and payment method. | Applied |
| 081 | Add an accounts receivable summary by age of outstanding balance. | Applied |
| 082 | Show which staff member recorded a payment. | Applied |
| 083 | Show payment corrections as separate auditable events. | Applied |
| 084 | Add a configurable invoice numbering prefix per clinic. | Applied |
| 085 | Detect duplicate invoice numbers before saving. | Applied |
| 086 | Keep currency formatting stable when switching interface language. | Applied |
| 087 | Add a clinic-level default currency setting. | Applied |
| 088 | Add an explicit confirmation before deleting an unsaved invoice line. | Applied |
| 089 | Search invoices by number, patient, physician, dates, and status. | Applied |
| 090 | Add a clear empty state that directs authorized staff to create an invoice. | Applied |

## Permissions, privacy, and audit (091–120)

| ID | Improvement | State |
|---|---|---|
| 091 | Audit each role's allowed UI actions against the server route policy. | Deferred |
| 092 | Let admins suspend/reactivate another account after confirmation; protect the active admin account. | Applied |
| 093 | Show the actor and timestamp for user role changes. | Deferred |
| 094 | Filter audit records by exact action type alongside the text search. | Applied |
| 095 | Search the audit log by actor, action, timestamp, or detail. | Applied |
| 096 | Export audit records only for roles with an explicit permission. | Applied |
| 097 | Redact sensitive fields from client-visible error messages. | Deferred |
| 098 | Add a session-expiry message that preserves safe, non-sensitive form values. | Deferred |
| 099 | Warn before navigating away from unsaved patient or invoice edits. | Applied |
| 100 | Show the clinic data boundary in staff-facing account and export views. | Applied |
| 101 | Let an admin create a receptionist account with validated identity and temporary-password fields. | Applied |
| 102 | Prevent the patient portal from rendering staff navigation before auth resolves. | Applied |
| 103 | Review all client filters for server-side authorization parity. | Deferred |
| 104 | Add per-field privacy labels to patient record forms. | Deferred |
| 105 | Hide patient contact details from roles that do not need to contact patients. | Deferred |
| 106 | Add an explicit consent state before opening an external messaging handoff. | Applied |
| 107 | Keep patient identifiers out of browser console and analytics events. | Applied |
| 108 | Add a retention rule and admin view for old audit records. | Deferred |
| 109 | Add a user-visible sign-out completion state. | Applied |
| 110 | Preserve the session view and show a clear error if sign-out fails. | Applied |
| 111 | Let admins reset a team account password and require a strong temporary value. | Applied |
| 112 | Document the local demo login behavior beside the login form. | Applied |
| 113 | Make demo-role login controls unavailable outside the demo environment. | Applied |
| 114 | Confirm before downloading an appointment CSV containing patient identifiers and visit reasons. | Applied |
| 115 | Expose the admin-only audited database backup with a patient-data download confirmation. | Applied |
| 116 | Validate that audit details omit authentication secrets. | Applied |
| 117 | Show a sign-in failure without revealing whether a username exists. | Applied |
| 118 | Add an inactivity timeout notice before ending a session. | Deferred |
| 119 | Add a privacy review of appointment reminder templates and variables. | Deferred |
| 120 | Document which records are synthetic and where real data is prohibited. | Applied |

## Forms, validation, and data quality (121–150)

| ID | Improvement | State |
|---|---|---|
| 121 | Validate required booking values before sending the appointment request. | Applied |
| 122 | Show field-specific validation feedback beside booking inputs. | Applied |
| 123 | Move keyboard focus to the first invalid field after submission. | Applied |
| 124 | Associate every form control with a persistent label. | Applied |
| 125 | Preserve valid booking values after a recoverable server error. | Applied |
| 126 | Explain when a selected patient or physician record becomes unavailable. | Applied |
| 127 | Reject whitespace-only names before saving a patient. | Applied |
| 128 | Normalize phone formatting without changing the stored number silently. | Deferred |
| 129 | Validate email syntax and offer correction without blocking optional email. | Applied |
| 130 | Enforce server-aligned maximum lengths on every text field. | Deferred |
| 131 | Prevent past dates in the booking form using the local calendar. | Applied |
| 132 | Validate booking date and time again in the server response state. | Applied |
| 133 | Give each validation error a stable field identifier for automation. | Applied |
| 134 | Mark required fields visibly and programmatically. | Applied |
| 135 | Keep password-manager autocomplete hints on login fields. | Applied |
| 136 | Add a show-password toggle with an accessible label. | Applied |
| 137 | Explain password requirements before rejecting the sign-in attempt. | Deferred |
| 138 | Clear passwords after a failed or completed sign-in. | Applied |
| 139 | Prevent accidental Enter submission from a non-submit dialog button. | Applied |
| 140 | Keep dialog close actions distinct from form submission. | Applied |
| 141 | Show per-field server validation messages when API errors identify fields. | Deferred |
| 142 | Validate invoice due date is not earlier than its issue date. | Applied |
| 143 | Prevent negative quantities and prices in invoice line items. | Applied |
| 144 | Add min/max constraints and explanatory hints to numeric patient fields. | Applied |
| 145 | Make optional visit reason clear in both languages. | Applied |
| 146 | Debounce remote search fields that trigger API requests. | Deferred |
| 147 | Reset pagination when a search query changes. | Deferred |
| 148 | Add a clear-search control to appointment, waitlist, directory, and invoice search. | Applied |
| 149 | Normalize search text for Arabic diacritics and Latin accents. | Applied |
| 150 | Search only relevant patient, physician, status, date, and priority fields. | Applied |

## Arabic, English, RTL, and LTR (151–180)

| ID | Improvement | State |
|---|---|---|
| 151 | Persist the selected language and report a persistence failure to the user. | Applied |
| 152 | Use logical CSS properties for every sidebar and table alignment rule. | Applied |
| 153 | Verify English navigation order and sidebar placement at desktop width. | Applied |
| 154 | Keep clinic names in their source language while translating surrounding labels. | Applied |
| 155 | Set `dir` on phone, invoice number, and transaction reference cells. | Applied |
| 156 | Apply tabular numerals consistently to dates, times, and currency values. | Applied |
| 157 | Test mixed Arabic and English names in appointment rows. | Applied |
| 158 | Translate all mobile navigation labels to match the active language. | Applied |
| 159 | Add Arabic and English accessible labels to icon-only controls. | Applied |
| 160 | Localize API error messages through a stable error-code mapping. | Deferred |
| 161 | Format appointment dates using the user's selected locale and local day. | Applied |
| 162 | Use locale-aware search normalization for Arabic and English names. | Applied |
| 163 | Ensure the mobile backdrop's close name matches the active language. | Applied |
| 164 | Review English labels for date ambiguity and choose a consistent format. | Applied |
| 165 | Show a language-switch confirmation only when unsaved localized data exists. | Deferred |
| 166 | Translate every invoice status and payment method consistently. | Applied |
| 167 | Add language-aware number grouping for counts and percentages. | Applied |
| 168 | Use the clinic name in the active interface language with a matching fallback. | Applied |
| 169 | Check Arabic punctuation and bidirectional text in reminders. | Deferred |
| 170 | Support a clinic-defined preferred language separate from user preference. | Deferred |
| 171 | Keep language changes from resetting the current route. | Applied |
| 172 | Ensure language changes do not submit or clear open forms. | Applied |
| 173 | Review calendar and time input rendering in Arabic browser locales. | Deferred |
| 174 | Add translated labels to all chart legends and tooltips. | Deferred |
| 175 | Keep mixed-direction phone numbers readable in the patient portal. | Applied |
| 176 | Verify screen-reader pronunciation of Arabic status labels. | Deferred |
| 177 | Add language-aware empty states for all list and report screens. | Applied |
| 178 | Keep clinic name, active route, and breadcrumb order coherent in RTL. | Applied |
| 179 | Use the correct directional arrow icon for each language. | Applied |
| 180 | Maintain logical keyboard navigation when switching RTL and LTR. | Applied |

## Mobile, keyboard, and accessibility (181–210)

| ID | Improvement | State |
|---|---|---|
| 181 | Give the primary navigation a localized accessible name. | Applied |
| 182 | Expose the selected navigation item with `aria-current`. | Applied |
| 183 | Link the mobile menu button to the navigation and announce its expanded state. | Applied |
| 184 | Add polite live status to loading and success announcements. | Applied |
| 185 | Add column scope to table headers and a caption to appointment tables. | Applied |
| 186 | Add a visible focus style to every keyboard-operable control. | Applied |
| 187 | Keep keyboard focus inside open modal dialogs. | Applied |
| 188 | Return focus to the dialog trigger after the dialog closes. | Applied |
| 189 | Close booking, profile, invoice, and message dialogs with Escape when idle. | Applied |
| 190 | Move focus to a dialog heading when a modal opens. | Applied |
| 191 | Make the mobile sidebar close when a navigation route is selected. | Applied |
| 192 | Ensure the mobile sidebar is reachable and dismissible by keyboard. | Applied |
| 193 | Add a skip link to the main workspace content. | Applied |
| 194 | Test the page at 320, 375, 768, and 1280 CSS pixels. | Applied |
| 195 | Ensure data tables scroll without hiding the active keyboard focus. | Applied |
| 196 | Add row labels or responsive card layouts to narrow appointment tables. | Deferred |
| 197 | Keep mobile navigation touch targets at least 44 CSS pixels. | Applied |
| 198 | Verify minimum contrast for muted text and status chips. | Applied |
| 199 | Do not communicate risk state through color alone. | Applied |
| 200 | Respect reduced-motion preferences for animation and transitions. | Applied |
| 201 | Confirm zoom to 200% preserves all primary actions. | Deferred |
| 202 | Add an accessible name to the localized refresh control. | Applied |
| 203 | Give search inputs an explicit label independent of placeholder text. | Applied |
| 204 | Announce live table result counts to assistive technology. | Applied |
| 205 | Ensure toast dismissal is available without a pointer. | Applied |
| 206 | Add a non-color indicator for offline and connected states. | Applied |
| 207 | Test focus order across the top bar, page actions, and table. | Applied |
| 208 | Add an error summary link from each field error to its input. | Deferred |
| 209 | Prevent focus from reaching a modal backdrop's hidden content. | Applied |
| 210 | Name invoice and profile dialogs and label their close controls. | Applied |

## Reliability, loading, and performance (211–240)

| ID | Improvement | State |
|---|---|---|
| 211 | Ignore stale page-load responses after the user changes routes. | Applied |
| 212 | Keep previous valid page data visible when a background refresh fails. | Applied |
| 213 | Add cancellation for requests abandoned by route changes. | Applied |
| 214 | Add request timeouts with a recoverable retry action. | Applied |
| 215 | Distinguish empty data from a failed API request. | Applied |
| 216 | Retry idempotent page reads with a bounded backoff. | Applied |
| 217 | Avoid refetching all clinic resources after a single invoice update. | Applied |
| 218 | Cache reference lists while keeping patient-sensitive data scoped. | Deferred |
| 219 | Show a loading state on the patient or physician row during profile retrieval. | Applied |
| 220 | Ignore stale profile responses and surface profile load errors in the page alert. | Applied |
| 221 | Clear loading state only for the current request sequence. | Applied |
| 222 | Show a retry control inside the page error state. | Applied |
| 223 | Use a shared request error parser for JSON and non-JSON responses. | Applied |
| 224 | Add a request correlation ID to server errors and local diagnostics. | Applied |
| 225 | Measure page-load duration without recording patient identifiers. | Deferred |
| 226 | Split large route components when measured bundle or render cost warrants it. | Deferred |
| 227 | Lazy-load rarely used invoice and audit dialogs. | Deferred |
| 228 | Virtualize long appointment lists after establishing a measured threshold. | Deferred |
| 229 | Avoid serial network calls where independent requests can be combined safely. | Applied |
| 230 | Add pagination for patient, appointment, and audit lists. | Deferred |
| 231 | Add a server-side search endpoint before lists exceed a documented size. | Deferred |
| 232 | Add a skeleton state that preserves layout during refresh. | Deferred |
| 233 | Guard the UI against malformed or missing optional API fields. | Applied |
| 234 | Report language preference update failures instead of swallowing them. | Applied |
| 235 | Show the original error context in local logs while keeping UI text safe. | Deferred |
| 236 | Add a connection recovery state when API reads fail. | Applied |
| 237 | Prevent repeated clicks while sign-out is in flight. | Applied |
| 238 | Keep sign-out failures visible and retain the current session view. | Applied |
| 239 | Add a stale-data timestamp to views that can be refreshed. | Applied |
| 240 | Test loading, empty, partial, and error states for every route. | Deferred |

## Risk, reporting, and decision support (241–270)

| ID | Improvement | State |
|---|---|---|
| 241 | Display a zero-percent risk score rather than hiding it as falsy. | Applied |
| 242 | Label model scores as estimates and preserve the staff decision boundary. | Applied |
| 243 | Show the model version and evaluation date beside risk indicators. | Deferred |
| 244 | Provide calibration information next to predicted probabilities. | Deferred |
| 245 | Separate observed attendance rates from predicted risk scores. | Deferred |
| 246 | Show the evaluation population and date range on each performance report. | Deferred |
| 247 | Add confidence intervals to sample-based attendance summaries. | Deferred |
| 248 | Warn when an analysis segment has too few records for comparison. | Applied |
| 249 | Explain each contributing model factor in plain language. | Applied |
| 250 | Provide a route to review and correct an inaccurate source record. | Applied |
| 251 | Add a staff feedback action for a false alarm or missed risk. | Deferred |
| 252 | Avoid presenting exploratory subgroup metrics as a fairness certification. | Applied |
| 253 | Show the number of appointments included in each chart. | Applied |
| 254 | Make chart data available in an accessible table. | Deferred |
| 255 | Add date filters to attendance and utilization reports. | Deferred |
| 256 | Compare actual and estimated wait times over a selected period. | Deferred |
| 257 | Show the optimizer's inputs and constraints before applying a plan. | Deferred |
| 258 | Require staff review before any optimization changes appointments. | Applied |
| 259 | Show a before-and-after schedule preview for optimizer suggestions. | Deferred |
| 260 | Explain when no feasible optimizer match is available. | Applied |
| 261 | Add an audit entry when a staff member accepts an optimization suggestion. | Applied |
| 262 | Keep model recommendations separate from appointment status controls. | Applied |
| 263 | Add a report showing the effect of reminder state on attendance counts. | Deferred |
| 264 | Let admins edit clinic names, currency, consultation fee, and risk threshold with server validation. | Applied |
| 265 | Flag stale or missing model data in the dashboard. | Applied |
| 266 | Validate imported evaluation data before rendering reports. | Deferred |
| 267 | Add a reproducible report export with synthetic-data provenance. | Deferred |
| 268 | Document model limitations beside prediction and optimizer views. | Applied |
| 269 | Track recommendation acceptance without storing unnecessary patient detail. | Deferred |
| 270 | Add regression checks for score display at 0%, 1%, and 100%. | Deferred |

## Documentation, demo, and quality checks (271–300)

| ID | Improvement | State |
|---|---|---|
| 271 | Maintain a 300-item catalog with honest applied and deferred status. | Applied |
| 272 | Record the current lint, build, and test results in the test report. | Applied |
| 273 | Add a browser walkthrough for desktop Arabic and English. | Applied |
| 274 | Add a browser walkthrough for mobile navigation and table scrolling. | Applied |
| 275 | Keep demo instructions explicit about synthetic-only data. | Applied |
| 276 | Add a clean-start procedure that isolates the demo database in a temp path. | Applied |
| 277 | Add one command to start the API and UI with local demo configuration. | Applied |
| 278 | Document which roles can access each route and mutation. | Applied |
| 279 | Document invoice status transitions and payment-record semantics. | Applied |
| 280 | Document that card payment selection does not charge a payment instrument. | Applied |
| 281 | Add a known-issues entry for each remaining user-visible workflow gap. | Applied |
| 282 | Link every deferred campaign item to an owner or follow-up milestone. | Applied |
| 283 | Add a release checklist for privacy, responsiveness, and browser errors. | Applied |
| 284 | Capture screenshots at desktop and mobile sizes for the demo script. | Applied |
| 285 | Keep model benchmark sources and dataset licenses beside derived claims. | Applied |
| 286 | Separate local-demo defaults from production deployment instructions. | Applied |
| 287 | Add expected outcomes to every manual smoke-test step. | Applied |
| 288 | Record supported browser versions in the project guide. | Deferred |
| 289 | Add a reproducible test command for frontend TypeScript checks. | Applied |
| 290 | Add a reproducible test command for API authorization checks. | Applied |
| 291 | Add CI checks for lint, unit tests, build, and whitespace errors. | Applied |
| 292 | Add accessibility checks for names, roles, labels, and focus. | Applied |
| 293 | Add a small synthetic fixture for each role and workflow state. | Applied |
| 294 | Verify test fixtures cannot target a developer's normal database. | Applied |
| 295 | Keep presentation claims aligned with current tested behavior. | Applied |
| 296 | Add a changelog entry for user-visible changes in this campaign. | Applied |
| 297 | Update architecture notes when page-loading or request ownership changes. | Applied |
| 298 | Add a clear ownership and review path for the deferred backlog. | Applied |
| 299 | Preserve pre-existing user changes and untracked campaign artifacts. | Applied |
| 300 | Report completed, deferred, and unverified work separately at handoff. | Applied |

## Applied-work evidence

The applied code/UI catalog rows map to source changes as follows:

- `001`, `009`, `131`: local-date helper and its use for booking defaults, dashboard/ERP day calculations, date minimum, and appointment actions in `frontend/app/page.tsx`.
- `006`: `SectionHeader` renders an action only when it has a handler; the dashboard schedule and risk shortcuts now route to appointments and attendance insights (`frontend/app/page.tsx`).
- `031`, `032`, `149`, `150`: field-scoped filtering for appointments, patients, physicians, and waitlist; normalization strips supported Arabic diacritics and Latin accents (`frontend/app/page.tsx`).
- `027`: appointment, waiting-list, and audit lists distinguish a genuinely empty source from a filter/search with no matches (`frontend/app/page.tsx`).
- `029`: authorized staff can remove a waiting-list request with confirmation; the existing endpoint records the removal in the audit log (`frontend/app/page.tsx`, `/api/waitlist/{id}`).
- `022`: the appointment route can reveal a per-date, per-physician schedule panel showing open, booked, break, and blocked intervals; the API payload has a shape regression test (`frontend/app/page.tsx`, `/api/appointments/schedule-grid`, `tests/test_server_api.py`).
- `021`: upcoming patient appointments include a per-visit `.ics` download; the existing endpoint enforces patient ownership before returning it (`frontend/app/page.tsx`, `/api/appointments/{id}/invite.ics`).
- `060`: linked patient accounts can request an earlier visit through the existing waiting-list API; the form explains that this does not change an existing appointment (`frontend/app/page.tsx`, `/api/waitlist`).
- `042`: portal filtering now requires the signed-in account to have a matching patient ID; missing linkage displays a clinic-support message instead of treating all appointments as the patient’s own (`frontend/app/page.tsx`).
- `068`, `089`, `148`: invoice rows can be filtered by status, overdue balances are highlighted, and records can be searched by invoice number, patient, physician, dates, and status; list search controls have a localized clear button (`frontend/app/page.tsx`).
- `095`: audit rows are searchable by actor, action, timestamp, and detail; the count reflects the filtered result (`frontend/app/page.tsx`).
- `079`, `114`: staff can export appointments using current server-supported filters after a clear warning about patient identifiers and visit reasons; `tests/test_server_api.py` verifies query filtering and CSV scope (`frontend/app/page.tsx`, `server.py`).
- `115`: admins can download the existing audited SQLite backup only after confirming it includes patient records (`frontend/app/page.tsx`, `/api/admin/backup.db`).
- `111`: admins can reset a selected team account password with a 10-character minimum and a logged server-side reset (`frontend/app/page.tsx`, `/api/admin/users/{id}/reset-password`); `tests/test_server_api.py` verifies reset/login, audit logging, and non-admin rejection.
- `101`: the admin governance page can create receptionist accounts through the existing admin endpoint, with required identity fields, optional contacts, and a longer temporary-password minimum (`frontend/app/page.tsx`, `/api/admin/users`).
- `092`: the admin team table can suspend or reactivate other accounts after confirmation and disables changes to the current admin; the server remains the authority (`frontend/app/page.tsx`, `/api/admin/users/{id}`).
- `264`: the admin governance page saves clinic names, currency, consultation fee, and the advisory-risk threshold through the existing validated admin settings endpoint (`frontend/app/page.tsx`, `server.py`). SMS stays visibly unconfigured and is not offered as an enabled setting.
- `219`, `220`: profile fetches show a busy state, ignore out-of-order responses, clear stale profile content, and surface failures through the page alert (`frontend/app/page.tsx`).
- `003`, `004`, `005`, `006`, `026`: appointment and risk-review lists support date-range, physician, lifecycle-status, and date/time sort controls, with one action to clear active filters (`frontend/app/page.tsx`).
- `028`, `064`, `077`: appointment, invoice, payment, and team-record submits guard against duplicate requests while busy (`frontend/app/page.tsx`).
- `015`: cancellation confirmation names the visit and status change; duplicate cancellation clicks are disabled while the request runs (`frontend/app/page.tsx`).
- `110`: failed sign-out keeps the signed-in view and surfaces the error (`frontend/app/page.tsx`).
- `168`: clinic identity and breadcrumb select the matching localized clinic name/fallback (`frontend/app/page.tsx`).
- `151`: language-save errors are surfaced (`frontend/app/page.tsx`).
- `158`, `181`, `182`, `183`: localized mobile navigation labels, named primary navigation, selected-route semantics, and menu expanded/control relationships (`frontend/app/page.tsx`).
- `184`: loading and toast status announcements (`frontend/app/page.tsx`).
- `185`: table column scopes and appointment-table caption (`frontend/app/page.tsx` plus `.sr-only` in `frontend/app/styles.css`).
- `202`, `203`: localized accessible names for refresh controls and explicit search labels (`frontend/app/page.tsx`).
- `210`: invoice-create, invoice-detail, and profile dialogs now reference a visible heading; invoice/profile close controls have accessible names (`frontend/app/page.tsx`).
- `186`, `193`, `197`, `200`: global keyboard focus styling, a skip link, larger coarse-pointer menu targets, and reduced-motion support (`frontend/app/page.tsx`, `frontend/app/styles.css`).
- `204`: table count chips announce result-count changes (`frontend/app/page.tsx`).
- `211`: request sequence guard prevents old page responses from overwriting the latest route data (`frontend/app/page.tsx`).
- `241`: probability display handles zero without treating it as absent (`frontend/app/page.tsx`).
- `271`, `299`, `300`: this catalog records status transparently, preserves the pre-existing working tree, and reports verified versus deferred work.

Checks completed on 2026-12-11: `.venv/bin/pytest -q` (82 passed, one Starlette/httpx deprecation warning), `frontend/npm run lint`, `.venv/bin/ruff check server.py database tests`, `frontend/npm run build`, and `git diff --check`. A focused Arabic desktop browser check passed for check-in success, unchanged lifecycle status, and localized history. The page-load request cancellation behavior is implemented and passes frontend type-check/build; a deliberately slow-network cancellation scenario remains unverified. The full bilingual walkthrough, complete mobile workflows, keyboard-only, screen-reader, and production checks remain open. Desktop/mobile reference screenshots are captured for the demo script (item 284). Lighthouse identified and rechecked low-contrast muted text and status colors; Lighthouse accessibility checks for names, roles, labels, and focus passed on the local workspace (item 292); full keyboard, zoom, and screen-reader sign-off remains open. The muted/status contrast fixes passed (item 198). A Windows CI job and PowerShell launcher smoke script now cover run.bat, Python tests, Ruff, TypeScript, and the Next.js build; the hosted Windows run has not yet executed in this checkout.

- `011`, `178`, `179`: recommendation cards now display the ranking breakdown returned by the optimizer; the breadcrumb arrow follows the active reading direction (`frontend/app/page.tsx`, `server.py`).
- `024`, `025`, `069`: appointment list position and appointment/invoice filters persist through in-place data refresh and page switching because the workspace component retains its state (`frontend/app/page.tsx`).
- `081`: accounts-receivable amounts are grouped by age and currency (`frontend/app/page.tsx`).
- `102`: the signed-in workspace, navigation, and portal render only after bootstrap resolves a user (`frontend/app/page.tsx`).
- `109`, `237`, `238`: sign-out ignores repeated in-flight attempts, exposes progress, confirms completion, and preserves the current session view on failure (`frontend/app/page.tsx`).
- `122`, `123`, `132`: booking controls use native required/type/range validation (including browser focus on the first invalid control) and the server revalidates submitted appointment dates and times (`frontend/app/page.tsx`, `server.py`).
- `162`, `180`: search normalization removes Arabic vowel marks and Latin diacritics; direction changes do not reorder the DOM control sequence (`frontend/app/page.tsx`).
- `192`, `195`: the mobile navigation has keyboard-reachable close controls, while data tables are held in horizontal overflow containers with visible keyboard focus styling (`frontend/app/page.tsx`, `frontend/app/styles.css`).
- `199`, `242`, `262`, `268`: risk is shown with text labels and an advisory explanation; recommendations remain separate from status actions (`frontend/app/page.tsx`).
- `205`, `206`, `236`: success notifications can be dismissed by keyboard, and online/offline state changes are announced with text (`frontend/app/page.tsx`).
- `217`, `221`, `222`, `229`, `233`, `234`, `261`: route refreshes load only route-owned data, ignore stale request completions, expose retry, parallelize independent reads, guard optional response fields, report language-save failures, and record optimizer allocations in audit history (`frontend/app/page.tsx`, `server.py`).
- `239`: each successful page refresh records and displays a localized last-refresh time (`frontend/app/page.tsx`).

- `086`, `167`: currency amounts always retain the ISO currency code while using locale-specific presentation, and result-count chips now use Arabic or English number grouping (`frontend/app/page.tsx`).
- `100`, `107`, `116`, `120`: the staff shell and export flow expose the synthetic/demo data boundary; frontend code emits no console or analytics events containing identifiers; password reset audit details contain only the target account ID; README prohibits real patient data (`frontend/app/page.tsx`, `server.py`, `database/db.py`, `README.md`).
- `126`, `134`, `159`, `163`: unavailable records surface API errors; required booking fields receive a visible marker plus native validation; icon-only controls and mobile backdrop use localized names (`frontend/app/page.tsx`, `frontend/app/styles.css`).
- `172`, `177`, `180`, `192`: language changes leave form state and document order intact; empty states are translated; the mobile menu can be reached and dismissed with keyboard controls (`frontend/app/page.tsx`).
- `195`: horizontal table containers are keyboard-focusable and show a focus indicator (`frontend/app/page.tsx`, `frontend/app/styles.css`).
- `250`, `252`, `253`, `260`, `265`: staff can open and correct patient source records; model subgroup views explicitly disclaim fairness certification; risk review shows reviewed and follow-up counts; optimizer explains when no match exists; unavailable model alerts show a retry path (`frontend/app/page.tsx`).

- `154`: clinic settings store Arabic and English names separately and the shell selects the matching configured name while translating surrounding labels (`frontend/app/page.tsx`, `server.py`).
- `224`: API responses echo a validated request correlation ID; the client carries it on HTTP errors for diagnostics without putting patient data in logs (`server.py`, `frontend/app/page.tsx`, `tests/test_server_api.py`).
- `248`, `249`: subgroup comparisons with fewer than 30 records receive a caution label, and appointment risk rows expose the model's translated contributing-factor explanations (`frontend/app/page.tsx`, `modules/no_show_prediction.py`).

- `272`: the QA report records the test commands, dated outcomes, and explicit limits for the final local run (`project_docs/TEST_REPORT.md`).
- `275`, `286`: README labels the seeded workspace synthetic-only and separates local demo configuration from production requirements (`README.md`).
- `276`: `run_demo_isolated.sh` starts with a fresh SQLite path inside an OS temporary directory and removes only that directory after the launcher exits.
- `277`: `./run.sh` (and the isolated variant) is the documented single-command Linux/macOS launcher (`README.md`).
- `278`: architecture notes summarize navigation roles, route-level authorization boundaries, and the API test command (`project_docs/ARCHITECTURE.md`).
- `279`, `280`: architecture and README document invoice ledger states and clarify that card entries never charge an instrument (`README.md`, `project_docs/ARCHITECTURE.md`).
- `085`: generated invoice-number collisions raise a domain error before the invoice row is finalized; the API returns `409 DUPLICATE_INVOICE_NUMBER`, with tests for transaction rollback and the API response (`database/billing.py`, `server.py`, `tests/test_database.py`, `tests/test_server_api.py`). This covers duplicate detection only; finance review of jurisdiction, numbering scope, legacy data and broader ledger changes remains separate.
- `281`: remaining user-visible workflow gaps are enumerated by catalog ID with impact and follow-up in `project_docs/KNOWN_ISSUES.md`.
- `282`, `298`: every deferred ID is assigned to a maintainer/domain owner and a milestone with acceptance prerequisites in `project_docs/DEFERRED_DISPOSITION.md`.
- `283`: release risks and required follow-up are collected in `project_docs/KNOWN_ISSUES.md`; no production release is claimed.
- `285`: model source/license and the separately licensed Hangu dataset provenance are kept beside derived claims (`project_docs/MODEL_CARD.md`, `data/HANGUDATA_SOURCE.md`, `data/HANGUDATA_LICENSE.txt`).
- `287`: manual smoke scenarios now specify steps and expected outcomes without claiming they were executed (`project_docs/BROWSER_SMOKE_CHECKLIST.md`).
- `289`, `290`: README lists the frontend TypeScript check and the focused API authorization test command, and clarifies that TypeScript check is not browser testing.
- `291`: GitHub Actions workflow runs the Python tests/Ruff, frontend TypeScript/build, and patch whitespace checks (`.github/workflows/quality.yml`).
- `293`: `tests/conftest.py` supplies 20 synthetic cases across five account roles and four loading/data states, each backed by its own temporary SQLite database; `tests/test_synthetic_fixtures.py` checks isolation and expected record shape.
- `291`: `.github/workflows/quality.yml` runs Python/API tests and Ruff, TypeScript checks, and the production build on Linux and Windows; the Windows job first starts `run.bat` through `scripts/smoke_windows.ps1` using a disposable synthetic database.
- `294`: `tests/conftest.py` creates a unique temporary database path, sets `MEDIOPTIMA_DB_PATH` before application/database imports, and removes the database and SQLite sidecars on suite exit.
- `295`, `296`: the new changelog describes user-visible campaign scope and explicitly points readers to the evidence report without implying deferred work passed (`project_docs/CHANGELOG.md`, `project_docs/TEST_REPORT.md`).
- `297`: architecture notes now describe API route authorization and request ownership boundaries; the test report retains the manual and production gaps (`project_docs/ARCHITECTURE.md`, `project_docs/TEST_REPORT.md`).
- `013`, `014`: reception staff can check in today's scheduled/confirmed appointment from its row; the check-in timestamp and staff actor are stored as a separate operational event, and the appointment's lifecycle status is unchanged. The event appears in the localized appointment history. `tests/test_server_api.py` verifies the result, duplicate conflict, retained status, and patient-role rejection (`frontend/app/page.tsx`, `server.py`, `database/db.py`, `database/schema.sql`).

- `213`: each page-load request batch now owns an `AbortController`; starting another route load aborts the prior batch, unmount aborts any pending batch, and caller-cancelled GETs are not retried (`frontend/app/page.tsx`). Type-check and production build pass; no browser-level slow-network cancellation test is claimed.
- `194`: the local synthetic workspace was checked in Chrome 154 at 320, 375, 768, and 1280 CSS px. The document had no horizontal overflow at any width; at 320/375 px the appointment table kept overflow inside its own scroll region (`project_docs/TEST_REPORT.md`). This is viewport coverage only, not a complete responsive or accessibility pass.
- `273`: all ten admin navigation routes and the linked patient portal were visited in Arabic and English in Chrome 154 on Linux; headings, language/direction metadata, sidebar placement, and top-level horizontal bounds were checked. No JavaScript exception appeared. Form-control id/name warnings were recorded separately in `project_docs/TEST_REPORT.md`; this walkthrough does not claim full workflow, mobile, or accessibility coverage.
- `274`: at 320 CSS px the mobile navigation drawer opened, selecting Appointments navigated and closed it; the appointment table stayed in a local horizontal scroller at 320/375 px, and the 320 px RTL scroller accepted horizontal movement without document overflow (`project_docs/TEST_REPORT.md`). This is a focused mobile navigation/table walkthrough, not full mobile workflow coverage.
- `152`: sidebar positioning, content offsets, active-nav marker, nav text, table headers, and LTR numeric cell alignment now use logical inset/margin/alignment properties (`frontend/app/styles.css`). Chrome 154 checks confirmed RTL/LTR placement at desktop, tablet, and 320 px mobile without document overflow; `npm run lint` and `npm run build` passed.
- `157`: appointment patient names use `dir="auto"` so mixed Arabic/Latin text forms an isolated bidi run. Chrome 154 at 1280×900 verified the synthetic `نور Amina Al-Mansoor` row in English LTR and Arabic RTL; the row retained the full name within its 105 px text box without horizontal overflow. The Arabic screenshot showed the Arabic segment at the RTL edge and Latin segments in their expected order. Test data was confined to the disposable demo SQLite database. (`frontend/app/page.tsx`, `project_docs/TEST_REPORT.md`).
- `284`: saved fresh, loaded synthetic-demo screenshots for the demo script: Arabic RTL desktop at 1280×900 and mobile at 390×844. The mobile document width remained 390 px. See `project_docs/demo-screenshots/` and [LIVE_DEMO_SCRIPT.md](LIVE_DEMO_SCRIPT.md); exact capture evidence is recorded in `project_docs/TEST_REPORT.md`.

- `112`, `113`: the login screen explains and lists synthetic demo roles only when `/api/bootstrap` reports `local_workspace_enabled`; role controls call the server demo-login endpoint, which returns 404 when demo mode is disabled (`frontend/app/page.tsx`, `server.py`). Verified all four roles in local demo mode; in a production-configured local run, the UI hid them and the API gate test denied each persona.

- `198`: Lighthouse found ten contrast failures on muted text, table headings, the scheduled status chip, and the high-risk percentage. Target colors were darkened; Chrome 154 recheck passed all 33 accessibility audits with score 100 and no failures. Computed ratios for each status/risk chip and affected muted text are at least 5.05:1 against its background. (`frontend/app/styles.css`, `project_docs/TEST_REPORT.md`).
- `292`: added and ran a Lighthouse accessibility check of the loaded workspace, covering accessible names, roles, labels, and focus-related rules. Chrome 154, Arabic RTL, 1280×900: score 100, 33 audits passed, 0 failed. This scoped audit does not claim keyboard-order, 200% zoom, or screen-reader completion; those remain independently tracked. (`project_docs/TEST_REPORT.md`).
- `207`, `209`: a 24-step keyboard traversal verified visible focus through skip link, navigation, top-bar actions, page actions, and the appointment table. In the booking dialog, 22 Tab presses stayed within the modal; Escape closed it and restored focus to the New appointment trigger. Chrome 154, Arabic RTL, desktop viewport. (`project_docs/TEST_REPORT.md`).
