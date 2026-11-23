"""
Unit Tests for Appointment Scheduling, Validation, and Double-Booking Prevention
"""

import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from database.db import (
    create_appointment,
    create_blocked_slot,
    create_doctor,
    create_patient,
    get_appointment_by_id,
    get_appointment_history,
    init_db,
    update_appointment,
    update_appointment_status,
)


@pytest.fixture
def clinic_setup():
    """Sets up a test database with a doctor and two patients."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    init_db(db_path)

    doc_id = create_doctor(
        {
            "name": "Dr. Watson",
            "specialization": "General Practice",
            "phone": "+1-555-0010",
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
            "start_time": "09:00",
            "end_time": "17:00",
            "break_start": "12:30",
            "break_end": "13:30",
            "slot_duration_minutes": 30,
        },
        db_path=db_path,
    )

    p1_id = create_patient(
        {
            "first_name": "Sherlock",
            "last_name": "Holmes",
            "gender": "M",
            "age": 40,
            "phone": "+1-555-0020",
        },
        db_path=db_path,
    )

    p2_id = create_patient(
        {
            "first_name": "John",
            "last_name": "Watson",
            "gender": "M",
            "age": 42,
            "phone": "+1-555-0030",
        },
        db_path=db_path,
    )

    yield {"db": db_path, "doc_id": doc_id, "p1": p1_id, "p2": p2_id}

    if db_path.exists():
        os.unlink(db_path)


def get_next_weekday(days_ahead=2):
    """Returns a future date guaranteed to be Monday-Friday."""
    d = date.today() + timedelta(days=days_ahead)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def test_successful_booking(clinic_setup):
    """Verifies standard valid appointment booking."""
    db = clinic_setup["db"]
    future_date = get_next_weekday(3)

    appt_data = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "10:00",
        "end_time": "10:30",
        "duration_minutes": 30,
        "status": "scheduled",
    }
    appt_id, err = create_appointment(appt_data, db_path=db)
    assert err is None
    assert appt_id is not None

    appt = get_appointment_by_id(appt_id, db_path=db)
    assert appt["patient_id"] == clinic_setup["p1"]
    assert appt["doctor_id"] == clinic_setup["doc_id"]
    assert appt["status"] == "scheduled"


def test_prevent_double_booking(clinic_setup):
    """Verifies that an overlapping booking for the same doctor is rejected."""
    db = clinic_setup["db"]
    future_date = get_next_weekday(3)

    appt1 = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "10:00",
        "end_time": "10:30",
        "duration_minutes": 30,
    }
    appt1_id, err1 = create_appointment(appt1, db_path=db)
    assert err1 is None
    assert appt1_id is not None

    appt2 = {
        "patient_id": clinic_setup["p2"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "10:15",
        "end_time": "10:45",
        "duration_minutes": 30,
    }
    appt2_id, err2 = create_appointment(appt2, db_path=db)
    assert appt2_id is None
    assert err2 is not None
    assert "Conflict with active appointment" in err2


def test_reject_past_booking_and_past_time_today(clinic_setup):
    """Verifies that past dates and elapsed times on today's date are rejected."""
    db = clinic_setup["db"]
    past_date = (date.today() - timedelta(days=5)).strftime("%Y-%m-%d")

    appt = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": past_date,
        "appointment_time": "11:00",
        "duration_minutes": 30,
    }
    appt_id, err = create_appointment(appt, db_path=db)
    assert appt_id is None
    assert "Cannot schedule appointments in the past" in err

    # Test elapsed time today if after 00:05
    now = datetime.now()
    if now.hour >= 1:
        past_time_today = (now - timedelta(minutes=30)).strftime("%H:%M")
        appt_today_past = {
            "patient_id": clinic_setup["p1"],
            "doctor_id": clinic_setup["doc_id"],
            "appointment_date": now.strftime("%Y-%m-%d"),
            "appointment_time": past_time_today,
            "duration_minutes": 30,
        }
        tid, terr = create_appointment(appt_today_past, db_path=db)
        assert tid is None
        assert "already passed" in terr


def test_reject_outside_working_hours_break_and_blocked(clinic_setup):
    """Verifies rejection outside shift, during break, and during blocked periods."""
    db = clinic_setup["db"]
    future_date = get_next_weekday(3)

    # Outside shift
    appt_early = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "08:00",
        "duration_minutes": 30,
    }
    appt_id, err = create_appointment(appt_early, db_path=db)
    assert appt_id is None
    assert "outside doctor's shift" in err

    # Inside break (12:30 - 13:30)
    appt_break = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "12:45",
        "duration_minutes": 30,
    }
    bid, berr = create_appointment(appt_break, db_path=db)
    assert bid is None
    assert "break period" in berr

    # Blocked unavailable slot (15:00 - 16:00)
    create_blocked_slot(
        {
            "doctor_id": clinic_setup["doc_id"],
            "blocked_date": future_date,
            "start_time": "15:00",
            "end_time": "16:00",
            "reason": "Surgery Board",
        },
        db_path=db,
    )
    appt_blk = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "15:15",
        "duration_minutes": 30,
    }
    bl_id, bl_err = create_appointment(appt_blk, db_path=db)
    assert bl_id is None
    assert "unavailable period" in bl_err


def test_edit_and_reschedule_appointment_validation(clinic_setup):
    """Verifies update_appointment enforces constraints and succeeds on valid reschedule."""
    db = clinic_setup["db"]
    future_date = get_next_weekday(3)

    _a1, _ = create_appointment(
        {
            "patient_id": clinic_setup["p1"],
            "doctor_id": clinic_setup["doc_id"],
            "appointment_date": future_date,
            "appointment_time": "09:30",
            "duration_minutes": 30,
        },
        db_path=db,
    )
    a2, _ = create_appointment(
        {
            "patient_id": clinic_setup["p2"],
            "doctor_id": clinic_setup["doc_id"],
            "appointment_date": future_date,
            "appointment_time": "10:30",
            "duration_minutes": 30,
        },
        db_path=db,
    )

    # Attempt to reschedule a2 into a1's slot -> rejected
    ok_conflict, err_conflict = update_appointment(
        a2,
        {
            "patient_id": clinic_setup["p2"],
            "doctor_id": clinic_setup["doc_id"],
            "appointment_date": future_date,
            "appointment_time": "09:30",
            "duration_minutes": 30,
        },
        db_path=db,
    )
    assert ok_conflict is False
    assert "Conflict" in err_conflict

    # Reschedule a2 to 11:00 -> allowed and logged
    ok_good, err_good = update_appointment(
        a2,
        {
            "patient_id": clinic_setup["p2"],
            "doctor_id": clinic_setup["doc_id"],
            "appointment_date": future_date,
            "appointment_time": "11:00",
            "duration_minutes": 30,
            "status": "confirmed",
        },
        db_path=db,
    )
    assert ok_good is True
    assert err_good is None
    updated = get_appointment_by_id(a2, db_path=db)
    assert updated["appointment_time"] == "11:00"
    assert updated["status"] == "confirmed"
    history = get_appointment_history(appointment_id=a2, db_path=db)
    assert len(history) >= 2


def test_status_update_and_cancellation(clinic_setup):
    """Verifies status changes and that cancelling frees up the time slot."""
    db = clinic_setup["db"]
    future_date = get_next_weekday(4)

    appt = {
        "patient_id": clinic_setup["p1"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "14:00",
        "end_time": "14:30",
        "duration_minutes": 30,
        "status": "scheduled",
    }
    appt_id, err = create_appointment(appt, db_path=db)
    assert err is None

    assert (
        update_appointment_status(
            appt_id, "cancelled", reason="Patient called to cancel", db_path=db
        )
        is True
    )
    cancelled_appt = get_appointment_by_id(appt_id, db_path=db)
    assert cancelled_appt["status"] == "cancelled"

    appt_rebook = {
        "patient_id": clinic_setup["p2"],
        "doctor_id": clinic_setup["doc_id"],
        "appointment_date": future_date,
        "appointment_time": "14:00",
        "end_time": "14:30",
        "duration_minutes": 30,
        "status": "scheduled",
    }
    new_id, err_rebook = create_appointment(appt_rebook, db_path=db)
    assert err_rebook is None
    assert new_id is not None
