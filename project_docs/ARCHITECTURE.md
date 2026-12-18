# MediOptima architecture

## Supported application path

The supported web application is a Next.js App Router frontend, a Starlette ASGI API, and a local SQLite database. `setup_and_run.py` starts the two services; the frontend is served on port 3000 and the API on port 8000 by default. Next.js forwards same-origin `/api/*` requests to `MEDIOPTIMA_API_ORIGIN`.

```mermaid
flowchart LR
    Browser[Browser: Arabic RTL or English LTR]
    Web[Next.js frontend\nfrontend/app]
    API[Starlette API\nserver.py]
    DB[(SQLite\nsingle clinic/demo)]
    Domain[Python domain modules\nscheduling, wait time, prediction]
    Model[Saved no-show model\nmodels + metadata]
    Browser --> Web
    Web -->|same-origin /api/* proxy| API
    API --> DB
    API --> Domain
    Domain --> Model
    Domain --> DB
```

## Repository responsibilities

- `frontend/app/`: bilingual application UI, responsive styles, forms, and browser-side API calls.
- `frontend/next.config.ts`: forwards `/api/*` to the configured Starlette origin.
- `server.py`: Starlette routes, session authentication, role checks, input handling, JSON responses, and demo startup.
- `database/db.py`, `database/billing.py`, `database/schema.sql`: SQLite access, clinic records, appointment check-in events, invoices, and payment ledger entries. Check-in is recorded separately from appointment completion/status.
- `modules/`: scheduling, waiting-time, and model logic used by the API. Several modules still contain unused Streamlit view functions; `app.py`, `templates/`, `static/`, and those view functions are a legacy prototype, not the supported frontend.
- `models/`, `ml/`, and `data/`: checked-in model artifact/metadata, training script, and public historical training data.

## Route-level role summary

The API is the authorization boundary; `ROLE_ROUTES` controls navigation visibility only. Every mutation and sensitive read must still pass its route handler's server-side role and record-ownership checks. This summary describes the current implementation, not an independent security certification. `admin` has all workspace routes. `doctor` has dashboard, appointments, patients (linked scope), prediction, waiting, and clinic workspace. `receptionist` has dashboard, appointments, patients, doctors, waiting, optimizer, clinic workspace, and billing. `patient` has the patient portal only. Signup is disabled by default; account administration, audit export, clinic settings, and database backup are admin-only. Invoice creation and payment entry are admin/receptionist; payment reversal and invoice void are admin-only. Patient/physician data and appointment endpoints apply additional ownership/scope checks.

For the authoritative endpoint-to-handler mapping, see the `routes` list and `_require_roles` calls in `server.py`; these must be re-audited whenever a route or permission changes. Run `.venv/bin/python -m pytest -q tests/test_server_api.py tests/test_auth.py` for the current automated authorization coverage.

## State, identity, and access

SQLite is the supported persistence option for a local synthetic demo and a single-clinic workspace. The schema has no clinic/tenant key. It is not an isolated multi-clinic data store, and no PostgreSQL adapter or migration exists.

Starlette sessions are signed cookies with a seven-day lifetime and `SameSite=Lax`; production sets `Secure` cookies and requires `MEDIOPTIMA_SESSION_SECRET` and `MEDIOPTIMA_ALLOWED_ORIGINS`. API handlers check role permissions server-side, and patient/physician handlers additionally scope records to linked identities. Cross-origin mutations are rejected when the configured origin list is present. Login rate limits are held in process memory and do not coordinate across workers.

Demo mode seeds synthetic clinic records and permits local workspace entry. The web UI labels this as a demo and warns against entering real patient data. Disable demo mode and signup for production; those switches do not by themselves provide tenant isolation, backup/recovery, or production operations.

## Product behavior boundaries

- The no-show model is an advisory score based on public historical Brazilian outpatient data. It must not make diagnosis, access, scheduling, or outreach decisions automatically. Evaluation evidence and limitations are in [MODEL_CARD.md](MODEL_CARD.md).
- Appointment reminders are not delivered by the application. The WhatsApp composer prepares editable text and opens WhatsApp for a staff member to review; no message provider, consent tracking, or delivery receipt is integrated. SMS delivery endpoints are disabled.
- Billing stores invoices and manually recorded payments in a ledger. It does not charge a card, transfer funds, reconcile a bank, process insurance, or calculate payroll.
- Inventory, procurement, payroll, and insurance claims are not implemented modules.
- Backups are SQLite file downloads from the local admin route, not a scheduled, encrypted, verified backup and restore service.

## Local verification

```sh
.venv/bin/python -m pytest -q tests
cd frontend && npm run lint && npm run build
```

These checks validate local code paths and compilation only. They do not establish clinical validity, multi-tenant isolation, or production readiness.

`./run_demo_isolated.sh` is a Linux/macOS convenience entry point that sets `MEDIOPTIMA_DB_PATH` to a new temporary directory for the session and removes that directory when the launcher exits. `./run.sh` retains the configured local database behavior. On Windows, `run.bat` starts the same Python setup/launcher, and `scripts/smoke_windows.ps1` exercises it with a temporary synthetic database for CI or local checks.
