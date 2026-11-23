# Test & Quality Assurance Report

**Execution Date**: 2026-11-12
**Environment**: Python 3.11.16 on Linux x86_64
**Test Framework**: Pytest 9.2.0 + Deep Integration Suite (`deep_integration_test.py`) + Live Chrome DevTools QA
**Linter & Formatter**: Ruff 0.17.4

---

## 1. Automated Test Suite Results (`pytest -v tests/`)

| Test Module | Test Case | Target Capability | Result |
| :--- | :--- | :--- | :---: |
| `tests/test_appointments.py` | `test_successful_booking` | Standard conflict-free appointment booking | **PASS** |
| `tests/test_appointments.py` | `test_prevent_double_booking` | Conflict detection rejecting overlapping booking | **PASS** |
| `tests/test_appointments.py` | `test_reject_past_booking_and_past_time_today` | Rejection of past dates & elapsed times on today | **PASS** |
| `tests/test_appointments.py` | `test_reject_outside_working_hours_break_and_blocked` | Rejection outside shift, break hours, and blocked slots | **PASS** |
| `tests/test_appointments.py` | `test_edit_and_reschedule_appointment_validation` | Rescheduling validation, conflict rejection, & audit history | **PASS** |
| `tests/test_appointments.py` | `test_status_update_and_cancellation` | Status lifecycle & slot release upon cancellation | **PASS** |
| `tests/test_database.py` | `test_init_db_and_seeding` | Schema init, migrations, & demo seed refresh | **PASS** |
| `tests/test_database.py` | `test_patient_crud` | Patient create, read, search, update, delete | **PASS** |
| `tests/test_database.py` | `test_doctor_and_blocked_slots_crud` | Doctor shift/break profile & `doctor_blocked_slots` CRUD | **PASS** |
| `tests/test_database.py` | `test_waiting_list_crud` | Waiting list entry creation, status updates, & deletion | **PASS** |
| `tests/test_optimizer.py` | `test_get_candidate_slots_for_day_and_blocked_exclusion` | Shift, custom break, & blocked interval slot exclusion | **PASS** |
| `tests/test_optimizer.py` | `test_slot_ranking_prefers_exact_preference_and_time` | Multi-criteria scoring (0–100 pts) incl. `preferred_time` | **PASS** |
| `tests/test_optimizer.py` | `test_waiting_time_calculation` | Duration-weighted queuing delay & shift boundary check | **PASS** |
| `tests/test_optimizer.py` | `test_backfill_matcher_and_open_cancelled_filter` | Waiting list prioritization & duplicate-backfill prevention | **PASS** |
| `tests/test_prediction.py` | `test_model_and_metadata_exist` | Joblib model, 3-model benchmark & ROC/PR metadata check | **PASS** |
| `tests/test_prediction.py` | `test_predict_noshow_low_risk_profile` | Probability bounds [0,1] & Low risk classification | **PASS** |
| `tests/test_prediction.py` | `test_predict_noshow_high_risk_profile` | Probability elevation & counterfactual driver attribution | **PASS** |

**Summary**: **17 Passed, 0 Failed** in 2.34s (+ **6/6** `tests/deep_integration_test.py` checks passed + **7/7** Streamlit `AppTest` page renders + live Chrome DevTools QA with 0 JS errors).

---

## 2. Machine Learning Pipeline Benchmark & Evaluation

Evaluated against held-out stratified 20% test partition (22,106 appointments) from the Kaggle dataset:

| Model | ROC-AUC | PR-AUC | Recall | Balanced Acc | F1-Score | Selected |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `LogisticRegression (Balanced)` | `0.6672` | `0.3020` | `57.08%` | `63.14%` | `0.4095` | — |
| `RandomForestClassifier` | `0.7325` | `0.3625` | `83.36%` | `67.69%` | `0.4470` | — |
| **`HistGradientBoostingClassifier`** | **`0.7326`** | **`0.3613`** | **`83.78%`** | **`67.73%`** | **`0.4471`** | **Winner** |

Confusion Matrix (`HistGradientBoostingClassifier`): `TN = 9,117` | `FP = 8,525` | `FN = 724` | `TP = 3,740` (`Precision = 30.49%`, +51% lift over 20.19% baseline).

---

## 3. Code Quality & Standards

- **Ruff Lint Check**: `All checks passed!` (0 errors)
- **Ruff Format**: Formatted according to PEP 8 standards.
- **SQL Injection Prevention**: All database queries use parameterized SQL tuples (`?`).
- **Data Integrity**: Enforced SQLite foreign keys (`PRAGMA foreign_keys = ON;`) and WAL journal mode.
