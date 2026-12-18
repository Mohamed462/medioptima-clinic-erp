# MediOptima presentation outline

Use current values from `models/model_metadata.json` and [MODEL_CARD.md](MODEL_CARD.md). Present the product as a local synthetic-data demonstration, not a deployed clinic system or clinically validated model.

## Slide 1 — MediOptima

- Bilingual clinic operations workspace.
- Current stack: Next.js frontend, Starlette API, SQLite local persistence, and a scikit-learn advisory model.

## Slide 2 — Operational problem

- Appointment conflicts and cancellations create avoidable scheduling work.
- Queues and uncertain wait estimates complicate patient flow.
- No-show risk can support staff review, but estimates need local validation before operational use.

## Slide 3 — Current product journey

- Maintain patient and physician profiles, schedule appointments, manage waiting requests, review wait estimates, and issue invoices.
- Explain boundaries: one clinic database, synthetic demo records, no connected messaging or payment processor.

## Slide 4 — Application architecture

- Browser → Next.js App Router → same-origin API proxy → Starlette → SQLite and Python domain modules.
- Legacy Streamlit entrypoints and renderers remain in the repository but are not the supported launch path.

## Slide 5 — Model and evaluation

- Model: `HistGradientBoostingClassifier` on 110,527 public historical outpatient records from Brazil.
- Evaluation: patient-grouped 80/20 holdout; 88,308 training rows, 22,219 test rows, zero patient overlap.
- At threshold 0.50: ROC-AUC 0.7236; PR-AUC 0.3511; precision 0.3053; recall 0.8146; balanced accuracy 0.6706; Brier score 0.2136.
- These are historical holdout measurements, not local clinic performance or clinical benefit.

## Slide 6 — Safe interpretation

- Score is advisory and requires staff review.
- No diagnosis, automatic cancellation/rescheduling, access decisions, or automated outreach.
- Mention false-alert burden, subgroup differences, lack of temporal/local validation, and need for governance.
- Feature associations are not causal explanations.

## Slide 7 — Waiting time and schedule optimization

- Wait estimate is deterministic and based on queue, slot duration, current delay, and schedule buffer.
- Slot suggestions enforce working hours, breaks, blocked periods, and active appointment conflicts, then rank valid candidates.
- Explain that clinic operating rules need local configuration.

## Slide 8 — Messaging and billing boundaries

- SMS endpoints are disabled; no delivery provider or receipt is connected.
- WhatsApp creates editable message text and opens the external app for staff review; no message is sent by the platform.
- Invoices and payment entries are local ledger records; no card charge, bank transfer, reconciliation, insurance claims, or payroll is implemented.

## Slide 9 — Verification status

- Python/API/domain tests: 42 passed on 2026-12-10, one Starlette/httpx deprecation warning.
- Frontend TypeScript check and Next.js production build passed on 2026-12-10.
- Desktop browser smoke check covered Arabic RTL and English LTR; mobile rendered QA, keyboard, and screen-reader review remain open.

## Slide 10 — Readiness and questions

- Production blockers: tenant isolation, managed persistence/migrations, tested backups and restore, shared rate limiting/monitoring, deployment and rollback controls, security and accessibility review, and local clinical validation.
- Do not use real patient data in the current demo configuration.
- Source references: `project_docs/ARCHITECTURE.md`, `project_docs/MODEL_CARD.md`, `project_docs/PRODUCT_AUDIT.md`, and `project_docs/TEST_REPORT.md`.
