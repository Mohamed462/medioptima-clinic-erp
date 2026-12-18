# Research and Sources Evaluation

This document details the inspection, license verification, technical analysis, and reuse decisions for all evaluated reference repositories in accordance with the project guidelines.

---

## 1. Candidate Repositories Audit Summary

| Repository | Primary Technology | License Detected | Assets / Models Found | Reuse Decision | Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **LikithaDudala/medical-appointment-noshow-predictor** | Streamlit, XGBoost | None (`No LICENSE`) | Kaggle CSV (110k rows), pickle artifacts (`model.pkl`, `model_rf.pkl`) | **Reference Only** (Dataset reused) | No explicit open-source license. Custom pickle files have binary dependency issues across Python/sklearn versions. Kaggle dataset is CC0 (Public Domain). |
| **parulsch/medical_appt_no_show** | Streamlit, Scikit-learn, Joblib | None (`No LICENSE`) | Kaggle CSV (110k rows), `rf.joblib`, `xgb.joblib`, `logreg.joblib` | **Reference Only** (Dataset & Metrics schema) | No LICENSE file in repository root. Demonstrated sound preprocessing pipeline and realistic metrics (AUC ~0.72-0.73). Inspired model evaluation architecture. |
| **ameye/no-show-predict** | Python scripts, SHAP | None (`No LICENSE` in root) | Tabuk Saudi hospital research scripts | **Reference Only** | Academic clinical trial simulation scripts for hospital policies. Used for policy and waiting-time conceptual insight. |
| **furkan9akin/Hospital-Appointment-System** | Flask, SQLite | None (`No LICENSE`) | SQLite schema, HTML templates | **Reference Only** | Clean SQLite schema structure with foreign keys, status tracking table, and conflict detection logic. The original prototype used Python; the supported UI is now Next.js + Starlette, with shared scheduling/domain logic in Python. |
| **aisyahnadhirahwork/csp-scheduling-system** | Django, OR-Tools CP-SAT | None in backend (`No LICENSE`) | CSP solver (`solver.py`), load test commands | **Reference Only** | Solid mathematical reference for doctor availability intervals, blocked slots, and soft-constraint penalty scoring. Implemented natively in Python without Django overhead. |
| **kingsleyonoh/Healthcare-Appointment-Slot-Optimizer** | FastAPI, Docker | **GNU AGPL v3.0** | Complex containerized stack | **Excluded (Do NOT reuse code)** | Heavy microservice architecture that violates the simplicity mandate; strict AGPL license imposes restrictive viral terms. |

---

## 2. Dataset Attribution and Legality

- **Dataset Origin**: Medical Appointment No Shows (110,527 appointments from 300,000+ medical visits across Vitória, Espírito Santo, Brazil).
- **Public License**: Creative Commons Public Domain Dedication (CC0: Public Domain / Open Database).
- **Privacy & Anonymization**: All patient IDs are synthetic/pseudonymized hashes (`PatientId`), all appointment IDs are numeric sequences (`AppointmentID`). No Personally Identifiable Information (PII) such as real patient names, social security numbers, or addresses is present.
- **Dataset File**: Stored in `data/medical_appointments_dataset.csv`.

---

## 3. Architecture & Technical Decision

The repository has since moved from the original Streamlit prototype to a Next.js App Router frontend with a Starlette API. See `ARCHITECTURE.md` for the current supported application path. Streamlit-related candidate history below is research context only.

In accordance with Section 4 of the project brief:
1. Since neither candidate 1 nor candidate 2 provides an explicit permissible open-source license, we **do not copy proprietary or unlicensed code**.
2. Instead, we use the public domain Kaggle dataset to build a **clean, transparent, and reproducible scikit-learn training pipeline** adhering to `ml-best-practices`.
3. The model is saved as a clean version-locked `joblib` artifact (`models/noshow_model.joblib`), along with `models/model_metadata.json` documenting exact hyperparameters, feature importances, and evaluated test-set metrics.
