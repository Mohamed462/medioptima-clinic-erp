# MediOptima local demonstration script

## Before the presentation

Reference captures: [Arabic desktop, 1280×900](demo-screenshots/desktop-ar-rtl.png) and [Arabic mobile, 390×844](demo-screenshots/mobile-ar-rtl.png), captured in Chrome 154 on 2026-12-11. They show the synthetic workspace and are illustrative; they do not replace a device/accessibility review.

- Start the supported application with `./run.sh` (or `python3 setup_and_run.py`).
- Use the local synthetic demo workspace only. Do not enter real patient data.
- The default local workspace starts with synthetic clinic records. Verify both services are running at the URLs printed by the launcher.
- Explain that local SQLite is single-clinic demo storage, and that the no-show model is advisory and based on public historical visits from Brazil.

## Five-minute flow

### 1. Overview (45 seconds)

Show the clinic summary, appointments for today, patient and physician counts, invoice summary, and upcoming advisory risk items. Point out that alerts ask staff to review and do not change care or schedules.

### 2. Appointment workflow (60 seconds)

Open Appointments and review the synthetic schedule. Show the appointment creation form and available fields. If demonstrating validation, use a seeded physician/time that visibly conflicts with an existing appointment; describe the API rejection and do not claim every race condition has been browser-tested.

### 3. Patient and physician records (45 seconds)

Open a profile from its directory and show linked visit history. Explain that record access is checked on the API, and patient/physician accounts are scoped to their linked identity or track.

### 4. Waiting and optimization (60 seconds)

Show the current queue estimate and slot suggestions. Explain the deterministic wait calculation and the hard availability checks (working hours, breaks, blocked time, active bookings). The values depend on clinic configuration.

### 5. Advisory no-show indicator (60 seconds)

Open the risk review and show the threshold and supporting factors for a synthetic appointment. Describe the grouped holdout metrics from `MODEL_CARD.md`; emphasize that they do not measure local performance and the score cannot trigger automatic decisions or outreach.

### 6. Billing and integrations (30 seconds)

Show invoice details only if useful. State that payment entries are ledger records, not charges or transfers. SMS delivery is disabled. WhatsApp prepares editable text and opens an external review/send step; the platform does not send the message.

## Closing statement

MediOptima currently supports a local synthetic-data demo. Production use requires tenant isolation, managed persistence and migrations, verified backup/restore, shared operational controls, security/accessibility review, and local model validation. Inventory, procurement, payroll, and insurance claims are not implemented modules.
