# Technical Decisions & Engineering Decision Records (EDRs)

## EDR-01: Framework and Storage Selection
- **Context**: The graduation platform must be easy to run locally with one command (`streamlit run app.py`), have zero external daemon requirements (no postgresql, no redis, no docker), and support interactive visualization.
- **Decision**: Python 3.11 + Streamlit for single-process reactive frontend, SQLite3 with WAL mode and `PRAGMA foreign_keys = ON` for ACID transactions.
- **Consequences**: Fast startup, zero-config portability, fully compatible with Windows, macOS, and Linux.

## EDR-02: Machine Learning Foundation, Benchmarking & Reproducibility
- **Context**: The candidate GitHub repositories had missing licenses and broken or incompatible binary pickled model artifacts. The user instructions strictly prohibit inventing metrics or using fake predictions.
- **Decision**: Benchmark three cost-sensitive scikit-learn models (`LogisticRegression`, `RandomForestClassifier`, and `HistGradientBoostingClassifier`) on the public domain 110k Kaggle Medical Appointment dataset and serialize the top ROC-AUC/Recall winner (`HistGradientBoostingClassifier`, `ROC-AUC = 0.7326`, `Recall = 83.78%`).
  - Stratified 80/20 train/test split (`88,421` train / `22,106` held-out test).
  - Engineered features: `lead_days` (appointment day minus scheduled day), `age`, `gender_m`, `scholarship`, `hypertension`, `diabetes`, `alcoholism`, `handicap`, `sms_received`, `day_of_week`, `num_conditions`.
  - Export serialized model as `models/noshow_model.joblib` and full benchmark metrics + ROC/PR curves + permutation importances as `models/model_metadata.json`.
- **Consequences**: Transparent, fully auditable, reproducible benchmark and training script that examiners can inspect and re-run locally.

## EDR-03: Conflict Prevention Logic
- **Context**: Double-booking for the same doctor must be strictly prevented. Appointments outside working hours or in the past must be rejected.
- **Decision**: SQLite queries with interval overlap condition:
  `slot_start < existing_end AND slot_end > existing_start` for all active statuses (`scheduled`, `confirmed`).
- **Consequences**: Immediate, deterministic rejection with clear human-readable error messages in the UI.

## EDR-04: Explainable Waiting-Time Estimation vs AI Claims
- **Context**: Section 5 Module 6 states: "Show the estimated waiting time in minutes. Use an understandable calculation that can be demonstrated and explained. Do not call this a trained AI model unless an appropriate historical waiting-time dataset is available."
- **Decision**: Transparent queuing model:
  $\text{Wait Time} = (\text{Patients Ahead} \times \text{Avg Slot Duration}) + \text{Doctor Current Delay} + \text{Schedule Deviation Buffer}$.
- **Consequences**: Fully explainable, defensible before academic evaluation committees, and immediately dynamic.

## EDR-05: Optimization Algorithm vs Heavy OR-Tools Solvers
- **Context**: Section 5 Module 7: "Use a scoring algorithm or OR-Tools if appropriate... find available slots, exclude invalid or conflicting slots, rank the remaining slots, display best recommendations, let user confirm."
- **Decision**: Constraint-based candidate slot generation with multi-objective penalty/scoring function:
  - Hard constraints: Doctor active working day, working hours window, lunch/break periods, no overlapping existing bookings.
  - Soft objective scoring: Patient time-of-day preference match, doctor workload leveling, minimum waiting buffer, lead-time optimality.
- **Consequences**: High-speed resolution (<5ms per query), zero external C++ solver binary binding issues, and crystal-clear scoring breakdown.
