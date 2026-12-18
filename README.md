# MediOptima AI

MediOptima is a bilingual Arabic/English clinic operations workspace for clinic staff and patients. It combines appointment management, patient and physician directories, a waiting list, schedule optimization, waiting-time estimates, and an advisory no-show risk indicator.

The no-show model is a decision-support prototype trained on 110,527 public historical visits from Brazil. It is evaluated with a patient-grouped 80/20 holdout so visits from one patient do not appear in both sets; the saved split has zero patient overlap. At a 0.50 threshold, the holdout metrics are ROC-AUC 0.7236, PR-AUC 0.3511, precision 0.3053, recall 0.8146, balanced accuracy 0.6706, and Brier score 0.2136. These results do not establish performance for another clinic or population. The indicator is not a diagnosis and must not trigger automatic scheduling decisions. SMS delivery is disabled; WhatsApp is an editable handoff for staff to review in WhatsApp and does not send automatically. See the [model card](project_docs/MODEL_CARD.md) for subgroup diagnostics, provenance, and limitations.

## Run locally

Requirements: Python 3.11+, Node.js 20+ (npm included), and internet access on first launch.

The launcher creates an isolated `.venv`, installs the pinned Python dependencies and synchronizes Node dependencies when first needed or after a lockfile change, starts the API and web app, checks that both answer successfully, and opens the web app in a browser. It keeps running until you press Ctrl+C.

**Linux/macOS:** run `./run.sh` from the project folder (or `python3 setup_and_run.py`).
**Windows:** double-click `run.bat` (or run `py -3 setup_and_run.py`).
For a disposable, clean synthetic database on Linux/macOS, run `./run_demo_isolated.sh`; it creates a temporary SQLite database and removes it when the launcher exits. This does not change or delete `data/clinic.db`.

The web app is at `http://127.0.0.1:3000`; the API is at `http://127.0.0.1:8000`. The local launcher enables a pre-populated synthetic clinic workspace. Do not enter real patient data into this local environment. Ports can be changed with `WEB_PORT` and `API_PORT` environment variables.

The API reports health at `/healthz`. The Next.js app proxies `/api/*` to the Python service using `MEDIOPTIMA_API_ORIGIN` (defaults to `http://127.0.0.1:8000`).

## Main features

- Role-based workspace for clinic administrators, physicians, reception staff, and patients.
- Appointment creation with schedule-conflict and availability validation.
- Patient and physician directories, appointment history, queue and waiting-list views.
- Slot recommendations and cancelled-slot backfill through the existing Python scheduling engine.
- No-show risk audit and prediction, presented with experimental-use and local-validation disclosures.
- Model-test evidence, patient-group split provenance, subgroup error diagnostics, and per-appointment associated factors.
- Arabic RTL and English LTR layouts, responsive navigation, and patient self-service booking.
- A connected clinic operations hub with live appointment, patient, physician, and invoice summaries. Patient and physician profiles open from their directories and show linked appointment history. Billing issues numbered invoices with multiple line items, discounts, tax, due dates, appointment linkage, partial payments, balances, and an audit trail.
- The local workspace displays a synthetic-data warning. Do not enter real patient data in this demo configuration.

## Project layout

- `frontend/`: Next.js App Router, TypeScript, responsive bilingual workspace.
- `server.py`: Starlette API, authentication, authorization, and application startup.
- `database/`: SQLite schema and repository functions for local/demo use.
- `modules/`: Scheduling, waiting-time, and prediction logic (legacy Streamlit presentation code is not used by the web app).
- `models/` and `ml/`: Model artifact, metadata, and reproducible training pipeline.
- `project_docs/MODEL_CARD.md`: Generated model provenance, grouped evaluation, subgroup diagnostics, and intended-use safeguards.
- `project_docs/PRODUCT_AUDIT.md`: Evidence-based gap assessment and deployment constraints.

## Configuration

Copy `.env.example` as a reference and configure environment variables in the shell or hosting service. Production requires a session secret of at least 32 characters and an explicit `MEDIOPTIMA_ALLOWED_ORIGINS` list. Set `PRODUCTION=1`, `MEDIOPTIMA_DEMO_MODE=0`, and `MEDIOPTIMA_ALLOW_SIGNUP=0` outside a disposable demo environment. `MEDIOPTIMA_DB_PATH` selects the SQLite file; `MEDIOPTIMA_API_ORIGIN` selects the API target for Next.js.

Local SQLite is the only implemented persistence layer. The schema has no clinic/tenant key, so the application must remain a single-clinic demo. Non-core ERP areas such as inventory, payroll, procurement, and insurance claims are not implemented as transactional modules. Billing payment entries are ledger records only; selecting a payment method does not charge a card, move funds, or reconcile a bank. SMS is disabled; WhatsApp opens an editable external message for staff review and send. The admin backup route downloads the SQLite file; it is not a scheduled or restore-tested backup service. A public or multi-clinic deployment is **not ready** until tenant isolation, managed persistence, verified backup/restore, shared rate limiting/monitoring, and deployment/rollback controls are in place. The local launcher opens a pre-populated synthetic clinic workspace. Production disables local workspace entry and requires authenticated sessions, but this alone does not make the system ready for real patient data.

## Verify

```sh
.venv/bin/python -m pytest -q tests
.venv/bin/ruff check server.py database tests
cd frontend && npm run lint && npm run build
cd .. && git diff --check
```

`npm run lint` runs the TypeScript compiler with `--noEmit`; it is not an ESLint or browser test. API role checks are included in the Python suite and can be run directly with `.venv/bin/python -m pytest -q tests/test_server_api.py tests/test_auth.py`.

On Windows PowerShell, use `.venv\Scripts\python.exe -m pytest -q tests`, `.venv\Scripts\ruff.exe check server.py database tests`, then `cd frontend; npm run lint; npm run build`. `scripts/smoke_windows.ps1` starts `run.bat` with a disposable synthetic database, checks both HTTP services, and shuts down the launcher process tree. Windows CI runs this smoke check and the Python/frontend checks.

For model retraining, use `python ml/train.py`. Training overwrites the model artifact and metadata, so do it only when the dataset and validation process are intentionally being updated.
