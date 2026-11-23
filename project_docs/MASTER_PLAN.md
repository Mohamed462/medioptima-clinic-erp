# Master Plan: AI-Based Medical Appointment Optimization Platform

## Mission Statement
Deliver an end-to-end, runnable, graduation-ready application that integrates core medical appointment management with three intelligent AI/optimization features:
1. **AI-Based No-Show Prediction** (Scikit-Learn 3-model benchmark selecting `HistGradientBoostingClassifier` with real evaluations).
2. **Deterministic Waiting-Time Estimation** (Explainable queuing theory model).
3. **Appointment Slot Optimization & Reallocation** (Constraint-based recommendation and cancellation backfill).

---

## Architecture & Technology Stack
- **Language**: Python 3.11+
- **Frontend / UI**: Streamlit (clean modular tabs, custom CSS styling, responsive layout)
- **Database**: SQLite (embedded, ACID-compliant, zero external configuration)
- **Machine Learning**: Scikit-Learn, Joblib, NumPy, Pandas (trained on 110k Kaggle medical appointments)
- **Visualization**: Plotly Interactive Charts
- **Dependency & Env Management**: `uv` virtual environment

---

## Phase Roadmap
- [x] **Phase 1: Inspection & Selection**: Cloned and inspected reference repositories, verified licenses, selected CC0 dataset and native reproducible pipeline.
- [x] **Phase 2: Project Setup & Database Engine**: Setup project directories, virtualenv, SQLite database schema with foreign keys & blocked intervals, seed realistic demonstration data.
- [x] **Phase 3: Core Clinic Management Modules**:
  - Module 1: Dashboard with live metrics & 5 Plotly charts
  - Module 2: Patient CRUD & CSV export
  - Module 3: Doctor CRUD, break windows, & blocked periods
  - Module 4: Appointment Management (Create/Edit/Cancel) with strict conflict/double-booking validation
- [x] **Phase 4: Intelligent AI & Optimization Modules**:
  - Module 5: AI No-Show Prediction (3-model benchmark, counterfactual factor attribution, ROC/PR evaluation, Risk Audit)
  - Module 6: Explainable Waiting-Time Estimator & clinic comparison
  - Module 7: Slot Optimization & Recommendation Engine
  - Module 8: Cancellation & Waiting List Smart Backfill
- [x] **Phase 5: UI & Polish**: Custom CSS, clinical theme config, unified navigation, clean cards and badges.
- [x] **Phase 6: Automated Testing & Verification**: 17 Pytest unit tests + 6 deep integration tests + Chrome DevTools live QA.
- [x] **Phase 7: Final Delivery & Documentation**: README.md, run script, live demo script, slide outline, test reports.
