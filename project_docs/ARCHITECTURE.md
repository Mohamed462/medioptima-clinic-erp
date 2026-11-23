# System Architecture

## Overview
The **AI-Based Medical Appointment Optimization Platform** is architected as a modular, unified application built on Python, Streamlit, and SQLite.

```
AI-Based Medical Appointment Optimization Platform/
│
├── app.py                      # Main Streamlit orchestration & sidebar navigation
├── requirements.txt            # Locked Python dependencies
├── README.md                   # Comprehensive user and developer guide
├── run.bat                     # Windows execution helper
├── run.sh                      # Linux/macOS execution helper
│
├── database/
│   ├── __init__.py
│   ├── db.py                   # SQLite connection manager, queries, and migrations
│   └── schema.sql              # Relational DDL (patients, doctors, appointments, waiting_list, status_history)
│
├── modules/
│   ├── __init__.py
│   ├── dashboard.py            # KPI cards & interactive Plotly visual analytics
│   ├── patients.py             # Patient CRUD and historical records
│   ├── doctors.py              # Doctor CRUD, working hours, specialties
│   ├── appointments.py         # Appointment booking with conflict prevention
│   ├── no_show_prediction.py   # Machine learning inference & risk explanation
│   ├── waiting_time.py         # Explainable waiting time queuing model
│   └── slot_optimizer.py       # Constraint-based slot ranking & backfill engine
│
├── ml/
│   ├── __init__.py
│   ├── train.py                # Reproducible ML training pipeline (Stratified K-Fold, Evaluation)
│   └── evaluate.py             # Validation script generating metrics and confusion matrix
│
├── models/
│   ├── noshow_model.joblib     # Serialized Scikit-Learn Pipeline
│   └── model_metadata.json     # Hyperparameters, test metrics (ROC-AUC, F1, Recall), feature weights
│
├── data/
│   ├── medical_appointments_dataset.csv  # 110k Kaggle appointments dataset (CC0)
│   └── sample_seed.json        # Initial clinic demonstration seed data
│
├── assets/
│   └── styles.css              # Custom healthcare design system CSS
│
├── tests/
│   ├── __init__.py
│   ├── test_database.py        # Database schema, CRUD, and transaction tests
│   ├── test_appointments.py    # Double-booking and boundary conflict tests
│   ├── test_prediction.py      # ML pipeline inference and edge case tests
│   └── test_optimizer.py       # Slot generator and waiting-time solver tests
│
└── project_docs/
    ├── MASTER_PLAN.md
    ├── ARCHITECTURE.md
    ├── TASK_BOARD.md
    ├── RESEARCH_AND_SOURCES.md
    ├── TECHNICAL_DECISIONS.md
    ├── TEST_REPORT.md
    ├── PROGRESS_LOG.md
    └── KNOWN_ISSUES.md
```

## Relational Data Model (SQLite)

```mermaid
erDiagram
    PATIENTS ||--o{ APPOINTMENTS : has
    DOCTORS ||--o{ APPOINTMENTS : attends
    DOCTORS ||--o{ DOCTOR_BLOCKED_SLOTS : blocks
    APPOINTMENTS ||--o{ APPOINTMENT_STATUS_HISTORY : logs
    PATIENTS ||--o{ WAITING_LIST : requests
    DOCTORS ||--o{ WAITING_LIST : targets

    PATIENTS {
        int id PK
        string first_name
        string last_name
        string gender
        int age
        string phone
        string email
        int scholarship
        int hypertension
        int diabetes
        int alcoholism
        int disability
        timestamp created_at
    }

    DOCTORS {
        int id PK
        string name
        string specialization
        string working_days
        string start_time
        string end_time
        string break_start
        string break_end
        int slot_duration_minutes
        int current_delay_minutes
        string phone
        string email
    }

    DOCTOR_BLOCKED_SLOTS {
        int id PK
        int doctor_id FK
        date blocked_date
        time start_time
        time end_time
        string reason
        timestamp created_at
    }

    APPOINTMENTS {
        int id PK
        int patient_id FK
        int doctor_id FK
        date appointment_date
        time appointment_time
        int duration_minutes
        string status
        float predicted_noshow_prob
        string risk_category
        int sms_sent
        string notes
        timestamp created_at
    }

    WAITING_LIST {
        int id PK
        int patient_id FK
        int doctor_id FK
        date preferred_date
        string preferred_time_of_day
        int priority
        string status
        timestamp requested_at
    }

    APPOINTMENT_STATUS_HISTORY {
        int id PK
        int appointment_id FK
        string old_status
        string new_status
        timestamp changed_at
        string reason
    }
```
