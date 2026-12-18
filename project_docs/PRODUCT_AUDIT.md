# MediOptima product readiness audit

This audit is grounded in the checked-in source and local sample artifacts. It describes implementation readiness, not clinical certification or legal compliance.

## High priority

| Finding | Evidence | Product impact | Recommended next step |
| --- | --- | --- | --- |
| Resolved: supported frontend path and legacy prototype labeling | `frontend/app/` is the supported Next.js interface and `server.py` is the Starlette API. `app.py`, `templates/`, `static/`, and Streamlit renderers in `modules/` remain legacy prototype code. The former `MASTER_PLAN.md` is deleted in the current working tree. | Developers could not tell which application was supported; installs could fail depending on the import path. | Keep Next.js + Starlette as the supported path; do not extend the legacy prototype while it remains unused. |
| SQLite-only storage blocks a standard managed cloud deployment | `database/db.py` uses `sqlite3`, SQLite PRAGMAs, and `database/schema.sql`; there is no `DATABASE_URL` or PostgreSQL adapter. | Local SQLite files are not durable on ephemeral hosting filesystems and are not suitable for multiple replicas. | Migrate repository functions and schema to managed PostgreSQL before a multi-service public deployment, or use a single-instance persistent volume for a strictly disposable demo. |
| Demo users and bootstrap seed data are unsafe outside an isolated demo | `database/db.py` defines predictable demo credentials and `server.py` seeds demo records at startup when demo mode is enabled. | A public demo database is shared and mutable; users can see or alter synthetic records. | Keep demo mode explicitly scoped to disposable synthetic data; disable it for any real clinic deployment and provide a reset path and retention policy. |
| Model transferability and alert burden are unproven | `models/model_metadata.json` records a patient-grouped holdout on 110,527 Brazilian historical outpatient visits: ROC-AUC 0.7236, PR-AUC 0.3511, precision 0.3053, recall 0.8146, balanced accuracy 0.6706, Brier score 0.2136, and zero patient overlap between train and test. The subgroup diagnostics show different recall and false-positive rates by age band. | High false-positive rates and subgroup differences can create unnecessary outreach and uneven alert burden; population and workflow drift remain untested. | Keep the score advisory, run temporal and local validation, review calibration and subgroup errors on permitted data, and agree alert thresholds against staff capacity before clinical use. |
| Previous SMS endpoints represented database updates as delivered messages | `/api/ai/send-sms/*` and `/api/dashboard/bulk-sms` changed `sms_sent` without a configured SMS vendor. | Staff could believe a reminder was delivered when no message was sent; future predictions could consume incorrect reminder state. | The current API handlers return `501` without a configured provider; the UI offers WhatsApp text preparation and a user-controlled external handoff, not automated delivery. |
| Session and demo security need environment-specific controls | `server.py` stores a local session secret if unset, keeps 7-day signed sessions, and has an in-memory IP rate limiter. | Multi-worker rate limits do not coordinate; a shared public demo needs explicit origin and secret configuration. | Require secret and allowed origins in production, use HTTPS-only cookies, and move rate limiting/session controls to shared infrastructure before scaling. |

## Medium priority

- **No true message delivery, appointment reminders, or patient verification:** self-signup is controlled by `MEDIOPTIMA_ALLOW_SIGNUP` and defaults off. Add verified contact workflows only when a delivery provider is selected.
- **No tenant boundary:** the database has no clinic/tenant key, so it must remain a single-clinic demo. Do not reuse it for multiple independent clinics.
- **Audit trail quality:** the app records audit events, but audit storage, export controls, retention, and tamper resistance need review for real operations.
- **Clinical data minimization:** patient tables include demographics and health-related fields. Keep the public environment synthetic and minimize the fields collected for any future pilot.
- **No evidence of production operations:** backups, restore drills, monitoring, error reporting, release rollback, and database migration automation are not configured.
- **Scheduling and waiting-time assumptions need clinic configuration:** current wait estimates use deterministic buffers and slot rules. Validate operating hours, holidays, durations, and service policies with a clinic before using them operationally.

## Improvements implemented in this product pass

- Replaced the browser-only ERP module catalogue with a connected clinic operations hub backed by clinic APIs. Added persistent patient and physician profile views, invoice creation with line items, appointment linkage, discounts, tax, due dates, payments, balance calculation, void restrictions, and audit events. Billing is available to administrators and reception; physicians do not receive invoice access. Payment records do not connect to an external payment processor. Inventory, procurement, payroll, insurance claims, and the other proposed ERP domains remain future work and should not be represented as active modules.
- The supported Next.js + TypeScript bilingual staff and patient interface includes booking workflows, responsive navigation, and a same-origin `/api/*` proxy. This campaign fixed the desktop RTL/LTR sidebar placement and added visible synthetic-demo/no-real-patient-data copy.
- Made backend runtime imports tolerate Streamlit being absent; the ASGI application no longer needs Streamlit installed.
- Added `/healthz`, production requirements for session secret and allowed origins, same-origin mutation checks, and environment-gated demo login/seed behavior.
- Disabled patient self-registration by default and ensured demo roles are only shown when demo mode is enabled.
- Disabled SMS delivery endpoints until a real provider exists.
- Added `.env.example`, new run scripts, and aligned the README with the current application.
- Closed fail-open behavior for unlinked patient/physician accounts; scoped physician schedule, patient records, history, wait queues, and upcoming-risk audits to their linked clinic track.
- Restricted patients to their own appointment and waiting-list records, including ownership checks before removing a waiting-list entry.
- Corrected legacy synthetic accounts that were created before clinic profiles existed; only matching seeded accounts with the expected role and seed email are repaired.
- Changed model evaluation to a patient-grouped holdout, added Brier and age/gender subgroup diagnostics, recorded model/data SHA-256 fingerprints, and generated `project_docs/MODEL_CARD.md`.
- Added model-test evidence and associated factors to the staff risk-review page; the screen makes the public-data limits and false-alert burden explicit.
- Changed the unconfigured reminder assumption to “not sent” by default, validated model thresholds and fees, and blocked enabling SMS until a delivery provider exists.

## Remaining before a public cloud link

1. Add and test PostgreSQL support, including schema migration and a safe import of synthetic seed data.
2. Configure a managed database, host secrets, allowed frontend origin, and a production-only synthetic demo dataset.
3. Add hosted end-to-end UI tests for Arabic/English, patient/staff access, booking, and role isolation.
4. Complete rendered mobile viewport, keyboard navigation, and screen-reader checks; this campaign only verified desktop Arabic and English in a live browser.
5. Verify backups, restore, error monitoring, and a release rollback procedure.

Until these items are complete, this repository supports local demo operation; it is not ready for real patient data or a durable public cloud deployment.
