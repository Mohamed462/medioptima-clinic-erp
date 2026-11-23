# MediOptima AI

MediOptima is a bilingual Arabic/English clinic operations workspace for clinic staff and patients. It combines appointment management, patient and physician directories, a waiting list, schedule optimization, waiting-time estimates, and an advisory no-show risk indicator.

The no-show model is a decision-support prototype trained on 110,527 public historical visits from Brazil. It is evaluated with a patient-grouped 80/20 holdout so visits from one patient do not appear in both sets; the current split has zero patient overlap. On that holdout ROC-AUC is 0.7236, recall is 81.46%, precision is 30.53%, and Brier score is 0.2136 at a 0.50 classification threshold. These results do not establish performance for another clinic or population. The indicator is not a diagnosis and must not trigger automatic scheduling decisions. No SMS provider is connected; SMS actions are disabled. See the [model card](project_docs/MODEL_CARD.md) for subgroup diagnostics, provenance, and limitations.

## Run locally

Requirements: Python 3.11+, Node.js 20+ (npm included), and internet access on first launch.

The launcher creates an isolated `.venv`, installs the pinned Python dependencies and synchronizes Node dependencies when first needed or after a lockfile change, starts the API and web app, checks that both answer successfully, and opens the web app in a browser. It keeps running until you press Ctrl+C.

**Linux/macOS:** run `./run.sh` from the project folder (or `python3 setup_and_run.py`).
**Windows:** double-click `run.bat` (or run `py -3 setup_and_run.py`).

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

Local SQLite is currently the supported persistence layer for clinic operations and billing. Non-core ERP areas such as inventory, payroll, procurement, and insurance claims are not implemented as transactional modules yet. Billing payment entries are ledger records only; no card processor or bank transfer is connected. Move to a managed database and add backup/restore controls before multi-device or public operation. A public multi-service cloud deployment is **not ready** until the database layer is migrated to managed PostgreSQL or deployed with explicitly persistent storage and backups. The repository does not yet include cloud credentials or a production database migration. The local launcher opens a pre-populated synthetic clinic workspace so workflows can be reviewed without role selection at startup. Production disables that local access path and requires an authenticated user session.

## Verify

```sh
.venv/bin/python -m pytest -q tests
cd frontend && npm run lint && npm run build
```

For model retraining, use `python ml/train.py`. Training overwrites the model artifact and metadata, so do it only when the dataset and validation process are intentionally being updated.
