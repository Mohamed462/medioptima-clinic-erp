"""Keep the test suite isolated from the developer's local demo database."""

from __future__ import annotations

import os
import tempfile
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest

_ROLE_WORKFLOW_CASES = [
    (role, state)
    for role in ("admin", "doctor", "receptionist", "patient-linked", "patient-unlinked")
    for state in ("loading", "empty", "partial", "failure")
]


def pytest_configure(config) -> None:
    test_db = Path(tempfile.gettempdir()) / f"medioptima-pytest-{uuid.uuid4().hex}.db"
    os.environ["MEDIOPTIMA_DB_PATH"] = str(test_db)
    config._medioptima_test_db = test_db

    # Import only after setting MEDIOPTIMA_DB_PATH because the app captures it
    # when its database module is imported.
    from database.db import init_db, seed_sample_data_if_empty

    init_db(test_db)
    seed_sample_data_if_empty(test_db)


def pytest_unconfigure(config) -> None:
    test_db = getattr(config, "_medioptima_test_db", None)
    if not test_db:
        return
    for path in (test_db, Path(f"{test_db}-wal"), Path(f"{test_db}-shm")):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


@pytest.fixture(
    params=_ROLE_WORKFLOW_CASES,
    ids=lambda case: f"{case[0]}-{case[1]}",
)
def synthetic_role_workflow(request, tmp_path):
    """Build one small role/status case in a fresh database under pytest's temp root."""
    from database.db import (
        create_appointment,
        create_doctor,
        create_patient,
        create_user,
        get_db_connection,
        init_db,
    )

    actor_role, state = request.param
    account_role = "patient" if actor_role.startswith("patient-") else actor_role
    db_path = tmp_path / f"medioptima-{actor_role}-{state}.sqlite"
    init_db(db_path)
    doctor_id = create_doctor(
        {
            "name": "Dr. Synthetic Example",
            "specialization": "General Practice",
            "phone": "+1-555-0401",
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday,Saturday,Sunday",
            "start_time": "08:00",
            "end_time": "18:00",
            "break_start": "12:00",
            "break_end": "13:00",
        },
        db_path=db_path,
    )
    patient_id = create_patient(
        {
            "first_name": "Synthetic",
            "last_name": "Example",
            "gender": "Other",
            "age": 35,
            "phone": "+1-555-0402",
            "email": "synthetic@example.test",
        },
        db_path=db_path,
    )
    created, error, user_id = create_user(
        username=f"{actor_role}-{state}",
        password="Synthetic-Test-Only-2026!",
        full_name=f"Synthetic {actor_role.title()}",
        role=account_role,
        doctor_id=doctor_id if actor_role == "doctor" else None,
        patient_id=patient_id if actor_role == "patient-linked" else None,
        email=f"{actor_role}-{state}@example.test",
        phone="+1-555-0403",
        db_path=db_path,
    )
    assert created, error

    appointment_id = None
    if state == "partial":
        appointment_id, error = create_appointment(
            {
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "appointment_date": (date.today() + timedelta(days=1)).isoformat(),
                "appointment_time": "10:00",
                "duration_minutes": 30,
                "status": "scheduled",
                "notes": "Synthetic partial-data workflow fixture.",
            },
            db_path=db_path,
        )
        assert appointment_id is not None, error

    # These serializable view payloads let route tests exercise each common
    # response state without relying on real services or patient information.
    view_payloads = {
        "loading": {"phase": "loading", "appointments": None, "error": None},
        "empty": {"phase": "empty", "appointments": [], "error": None},
        "partial": {
            "phase": "partial",
            "appointments": [{"id": appointment_id, "patient_name": "Synthetic Example"}],
            "error": "Synthetic supplementary data unavailable.",
        },
        "failure": {
            "phase": "failure",
            "appointments": None,
            "error": "Synthetic fixture failure.",
        },
    }

    # Every case must use its own temp DB, never the suite DB or a developer demo DB.
    configured_db = Path(os.environ["MEDIOPTIMA_DB_PATH"]).resolve()
    assert db_path.resolve() != configured_db
    with get_db_connection(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "patients", "doctors", "appointments")
        }
    assert counts == {
        "users": 1,
        "patients": 1,
        "doctors": 1,
        "appointments": int(state == "partial"),
    }

    return {
        "role": actor_role,
        "account_role": account_role,
        "state": state,
        "view_payload": view_payloads[state],
        "db_path": db_path,
        "temp_dir": tmp_path,
        "user_id": user_id,
        "doctor_id": doctor_id,
        "patient_id": patient_id,
        "appointment_id": appointment_id,
    }
