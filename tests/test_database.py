"""
Unit Tests for Database Access Layer & CRUD Operations
"""

import os
import tempfile
from pathlib import Path

import pytest

from database.billing import create_invoice
from database.db import (
    create_blocked_slot,
    create_doctor,
    create_patient,
    create_waiting_entry,
    delete_blocked_slot,
    delete_patient,
    delete_waiting_entry,
    get_blocked_slots,
    get_db_connection,
    get_doctor_by_id,
    get_doctors,
    get_patient_by_id,
    get_patients,
    get_waiting_list,
    init_db,
    reset_demo_data,
    seed_sample_data_if_empty,
    update_patient,
    update_waiting_status,
)


@pytest.fixture
def temp_db():
    """Provides a fresh isolated temporary SQLite database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    init_db(db_path)
    yield db_path

    if db_path.exists():
        os.unlink(db_path)


def test_invoice_number_collision_is_reported_without_partial_invoice(temp_db):
    seed_sample_data_if_empty(temp_db)
    patient = get_patients(db_path=temp_db)[0]
    doctor = get_doctors(db_path=temp_db)[0]
    with get_db_connection(temp_db) as conn:
        conn.execute(
            """INSERT INTO invoices
               (id, invoice_number, patient_id, doctor_id, issue_date, currency)
               VALUES (1, ?, ?, ?, '2099-01-10', 'EGP')""",
            ("TEST-20990110-00002", patient["id"], doctor["id"]),
        )

    with pytest.raises(ValueError, match="Invoice number already exists"):
        create_invoice(
            patient_id=patient["id"],
            doctor_id=doctor["id"],
            appointment_id=None,
            items=[{"description": "Synthetic visit", "quantity": 1, "unit_price": "10.00"}],
            issue_date="2099-01-10",
            currency="EGP",
            invoice_prefix="TEST",
            db_path=temp_db,
        )

    with get_db_connection(temp_db) as conn:
        rows = conn.execute("SELECT id, invoice_number FROM invoices").fetchall()
    assert [(row["id"], row["invoice_number"]) for row in rows] == [
        (1, "TEST-20990110-00002")
    ]


def test_init_db_and_seeding(temp_db):
    """Verifies that database initializes tables and seeds sample data properly."""
    assert seed_sample_data_if_empty(temp_db) is True
    assert seed_sample_data_if_empty(temp_db) is False

    patients = get_patients(db_path=temp_db)
    doctors = get_doctors(db_path=temp_db)
    waiting = get_waiting_list(db_path=temp_db)
    blocked = get_blocked_slots(db_path=temp_db)

    assert len(patients) >= 10
    assert len(doctors) >= 4
    assert len(waiting) >= 1
    assert len(blocked) >= 1

    # Reset demo data should cleanly repopulate without duplicating
    assert reset_demo_data(temp_db) is True
    assert len(get_patients(db_path=temp_db)) == len(patients)


def test_patient_crud(temp_db):
    """Verifies patient creation, retrieval, updating, and deletion."""
    pat_data = {
        "first_name": "Test",
        "last_name": "User",
        "gender": "F",
        "age": 30,
        "phone": "+1-555-9999",
        "email": "test.user@clinic.test",
        "scholarship": 1,
        "hypertension": 0,
        "diabetes": 0,
        "alcoholism": 0,
        "disability": 0,
        "sms_reminder": 1,
        "notes": "Test patient notes",
    }
    pid = create_patient(pat_data, db_path=temp_db)
    assert pid > 0

    p = get_patient_by_id(pid, db_path=temp_db)
    assert p is not None
    assert p["first_name"] == "Test"
    assert p["last_name"] == "User"
    assert p["age"] == 30
    assert p["scholarship"] == 1

    pat_data["age"] = 31
    pat_data["notes"] = "Updated note"
    assert update_patient(pid, pat_data, db_path=temp_db) is True

    p_updated = get_patient_by_id(pid, db_path=temp_db)
    assert p_updated["age"] == 31
    assert p_updated["notes"] == "Updated note"

    search_res = get_patients(search_term="User", db_path=temp_db)
    assert len(search_res) == 1
    assert search_res[0]["id"] == pid

    assert delete_patient(pid, db_path=temp_db) is True
    assert get_patient_by_id(pid, db_path=temp_db) is None


def test_doctor_and_blocked_slots_crud(temp_db):
    """Verifies doctor creation with break window and blocked slot CRUD."""
    doc_data = {
        "name": "Dr. House",
        "specialization": "Diagnostic Medicine",
        "phone": "+1-555-4321",
        "email": "g.house@hospital.org",
        "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
        "start_time": "09:00",
        "end_time": "17:00",
        "break_start": "12:30",
        "break_end": "13:30",
        "slot_duration_minutes": 45,
        "current_delay_minutes": 0,
        "room_number": "402",
    }
    did = create_doctor(doc_data, db_path=temp_db)
    assert did > 0

    d = get_doctor_by_id(did, db_path=temp_db)
    assert d is not None
    assert d["name"] == "Dr. House"
    assert d["break_start"] == "12:30"
    assert d["break_end"] == "13:30"

    # Reject invalid interval (end <= start)
    bad_bid, bad_err = create_blocked_slot(
        {
            "doctor_id": did,
            "blocked_date": "2026-12-01",
            "start_time": "15:00",
            "end_time": "14:00",
            "reason": "Invalid",
        },
        db_path=temp_db,
    )
    assert bad_bid is None
    assert bad_err is not None

    bid, err = create_blocked_slot(
        {
            "doctor_id": did,
            "blocked_date": "2026-12-01",
            "start_time": "14:00",
            "end_time": "15:30",
            "reason": "Grand Rounds",
        },
        db_path=temp_db,
    )
    assert err is None
    assert bid > 0

    blocks = get_blocked_slots(doctor_id=did, db_path=temp_db)
    assert len(blocks) == 1
    assert blocks[0]["reason"] == "Grand Rounds"

    assert delete_blocked_slot(bid, db_path=temp_db) is True
    assert get_blocked_slots(doctor_id=did, db_path=temp_db) == []


def test_waiting_list_crud(temp_db):
    """Verifies adding, updating, and deleting waiting list items."""
    pid = create_patient(
        {
            "first_name": "Waiting",
            "last_name": "Patient",
            "gender": "M",
            "age": 25,
            "phone": "+1-555-8888",
        },
        db_path=temp_db,
    )

    wid = create_waiting_entry(
        {
            "patient_id": pid,
            "preferred_time_of_day": "morning",
            "priority": "urgent",
            "notes": "Urgent request",
        },
        db_path=temp_db,
    )

    assert wid > 0
    w_list = get_waiting_list(status="waiting", db_path=temp_db)
    assert any(item["id"] == wid for item in w_list)

    assert update_waiting_status(wid, "matched", db_path=temp_db) is True
    w_active = get_waiting_list(status="waiting", db_path=temp_db)
    assert not any(item["id"] == wid for item in w_active)

    assert delete_waiting_entry(wid, db_path=temp_db) is True
    assert not any(
        item["id"] == wid for item in get_waiting_list(status="All", db_path=temp_db)
    )
