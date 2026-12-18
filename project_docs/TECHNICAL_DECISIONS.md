# MediOptima technical decisions

This document describes the supported implementation in the current repository. The retired Streamlit prototype and its original decisions are historical context only.

## EDR-01: Next.js frontend and Starlette API

- **Decision:** Use the Next.js App Router frontend in `frontend/` with the Starlette API in `server.py`. The Next.js rewrite proxies `/api/*` to the API origin.
- **Reason:** This is the runnable bilingual application path in the current launcher and frontend package. `app.py`, `templates/`, `static/`, and embedded Streamlit renderers remain legacy prototype code and are not launched by the supported setup.
- **Constraint:** Python domain modules are shared with some legacy presentation functions; do not mistake those functions for shipped pages.

## EDR-02: SQLite for local, single-clinic demonstration

- **Decision:** Keep SQLite as the only implemented persistence adapter for local/synthetic demonstration and a single clinic workspace.
- **Reason:** It is self-contained and used by current repository functions and tests.
- **Constraint:** The schema has no clinic identifier; there is no PostgreSQL adapter, migration, tested restore workflow, or multi-tenant boundary. Do not use this configuration for real patient data or independent clinics.

## EDR-03: Advisory no-show model and source of truth

- **Decision:** Keep the checked-in `HistGradientBoostingClassifier` artifact and expose its probability as decision support for staff. Do not retrain or promote a replacement in this campaign.
- **Evaluation:** `models/model_metadata.json` is the metric source of truth. It records an 80/20 patient-grouped holdout over 110,527 public historical visits, 88,308 train rows, 22,219 test rows, zero patient overlap, and a 0.50 classification threshold. Metrics: ROC-AUC 0.7236, PR-AUC 0.3511, precision 0.3053, recall 0.8146, balanced accuracy 0.6706, and Brier score 0.2136.
- **Constraint:** The data are historical outpatient visits from Brazil, not local clinic records. The split is not temporal; local calibration, transferability, clinical utility, and subgroup parity have not been established. The score must not diagnose, deny or change care, reschedule, or trigger outreach automatically.

## EDR-04: Scheduling and wait-time methods

- **Decision:** Generate feasible appointment slots by enforcing doctor working days/hours, breaks, blocked intervals, and conflicts. Rank valid slots with explicit preference and schedule-fit scores.
- **Decision:** Estimate waiting time with a transparent queue calculation using patients ahead, slot duration, current delay, and a schedule buffer. It is a deterministic estimate, not a trained prediction model.
- **Constraint:** Clinics must validate shifts, holidays, durations, and operational assumptions before relying on these estimates.

## EDR-05: Authentication and local demo behavior

- **Decision:** Use Starlette signed-cookie sessions, role checks on API routes, same-origin mutation checks, and a demo mode for seeded synthetic data. Production mode requires a configured session secret and allowed-origin list and sets secure cookies.
- **Constraint:** Login rate limiting is in-memory and process-local. Production still needs shared controls, operational monitoring, recovery procedures, and a deployment review.

## EDR-06: Messages and billing are records, not integrations

- **Decision:** Keep SMS endpoints disabled without a delivery provider. WhatsApp support is an editable composer that opens an external WhatsApp review/send flow.
- **Decision:** Invoices and payment entries are local ledger records. No external payment processing, bank reconciliation, insurance claim, or payout workflow is implemented.
- **Constraint:** UI and documentation must not label an external message or payment as delivered/charged unless a connected provider supplies that evidence.
