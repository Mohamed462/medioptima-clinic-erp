from __future__ import annotations

import os
from pathlib import Path

from database.db import get_db_connection


def test_role_and_workflow_fixture_is_small_and_isolated(synthetic_role_workflow):
    fixture = synthetic_role_workflow
    db_path = Path(fixture["db_path"]).resolve()
    configured_db = Path(os.environ["MEDIOPTIMA_DB_PATH"]).resolve()

    assert db_path != configured_db
    assert db_path.parent == Path(fixture["temp_dir"]).resolve()
    assert fixture["role"] in {
        "admin",
        "doctor",
        "receptionist",
        "patient-linked",
        "patient-unlinked",
    }
    assert fixture["state"] in {"loading", "empty", "partial", "failure"}

    with get_db_connection(db_path) as conn:
        user = conn.execute(
            "SELECT role, doctor_id, patient_id FROM users WHERE id = ?",
            (fixture["user_id"],),
        ).fetchone()
        appointment = conn.execute(
            "SELECT status FROM appointments WHERE id = ?",
            (fixture["appointment_id"],),
        ).fetchone()
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "patients", "doctors", "appointments")
        }

    assert user["role"] == fixture["account_role"]
    assert user["doctor_id"] == (
        fixture["doctor_id"] if fixture["role"] == "doctor" else None
    )
    assert user["patient_id"] == (
        fixture["patient_id"] if fixture["role"] == "patient-linked" else None
    )
    assert fixture["view_payload"]["phase"] == fixture["state"]
    assert counts == {
        "users": 1,
        "patients": 1,
        "doctors": 1,
        "appointments": int(fixture["state"] == "partial"),
    }
    if fixture["state"] == "partial":
        assert appointment["status"] == "scheduled"
        assert fixture["view_payload"]["appointments"][0]["id"] == fixture["appointment_id"]
    elif fixture["state"] in {"empty", "failure"}:
        assert fixture["view_payload"]["appointments"] in ([], None)
