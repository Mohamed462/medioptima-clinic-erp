"""
Unit Tests for Slot Optimizer, Waiting-Time Estimator, and Backfill Matcher
"""

import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

from database.db import (
    create_appointment,
    create_blocked_slot,
    create_doctor,
    create_patient,
    create_waiting_entry,
    get_doctor_by_id,
    init_db,
    update_appointment_status,
)
from modules.slot_optimizer import (
    find_backfill_candidates_for_slot,
    get_candidate_slots_for_day,
    get_open_cancelled_slots,
    rank_slots,
)
from modules.waiting_time import calculate_waiting_time


@pytest.fixture
def opt_setup():
    """Sets up a clinic environment for optimization testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    init_db(db_path)

    doc_id = create_doctor(
        {
            "name": "Dr. Gregory",
            "specialization": "Neurology",
            "phone": "+1-555-7777",
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
            "start_time": "09:00",
            "end_time": "12:00",  # 3 hour shift = 6 slots of 30 mins
            "break_start": "12:30",
            "break_end": "13:30",
            "slot_duration_minutes": 30,
            "current_delay_minutes": 15,
        },
        db_path=db_path,
    )

    p1_id = create_patient(
        {
            "first_name": "Alice",
            "last_name": "Smith",
            "gender": "F",
            "age": 35,
            "phone": "+1-555-1234",
        },
        db_path=db_path,
    )

    p2_id = create_patient(
        {
            "first_name": "Bob",
            "last_name": "Jones",
            "gender": "M",
            "age": 48,
            "phone": "+1-555-5678",
        },
        db_path=db_path,
    )

    yield {"db": db_path, "doc_id": doc_id, "p1": p1_id, "p2": p2_id}

    if db_path.exists():
        os.unlink(db_path)


def get_target_weekday(days_ahead=2):
    d = date.today() + timedelta(days=days_ahead)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def test_get_candidate_slots_for_day_and_blocked_exclusion(opt_setup):
    """Doctor working 09:00 - 12:00 has 6 slots; adding a blocked window excludes overlapping slots."""
    db = opt_setup["db"]
    doc = get_doctor_by_id(opt_setup["doc_id"], db_path=db)
    target_d = get_target_weekday(3)

    slots = get_candidate_slots_for_day(doc, target_d, db_path=db)
    assert len(slots) == 6
    assert slots[0]["start_time"] == "09:00"
    assert slots[-1]["end_time"] == "12:00"

    # Block 10:00 - 11:00 -> removes 10:00 and 10:30 slots
    create_blocked_slot(
        {
            "doctor_id": doc["id"],
            "blocked_date": target_d.strftime("%Y-%m-%d"),
            "start_time": "10:00",
            "end_time": "11:00",
            "reason": "Department Meeting",
        },
        db_path=db,
    )
    slots_after = get_candidate_slots_for_day(doc, target_d, db_path=db)
    start_times = [s["start_time"] for s in slots_after]
    assert len(slots_after) == 4
    assert "10:00" not in start_times
    assert "10:30" not in start_times


def test_slot_ranking_prefers_exact_preference_and_time():
    """Ranker should score exact date, morning match, and target HH:MM highest."""
    target_d = date.today() + timedelta(days=2)
    candidate_slots = [
        {
            "date": target_d.strftime("%Y-%m-%d"),
            "day_name": target_d.strftime("%A"),
            "start_time": "09:30",
            "end_time": "10:00",
            "duration_minutes": "30",
        },
        {
            "date": target_d.strftime("%Y-%m-%d"),
            "day_name": target_d.strftime("%A"),
            "start_time": "11:00",
            "end_time": "11:30",
            "duration_minutes": "30",
        },
        {
            "date": (target_d + timedelta(days=3)).strftime("%Y-%m-%d"),
            "day_name": "Friday",
            "start_time": "14:00",
            "end_time": "14:30",
            "duration_minutes": "30",
        },
    ]

    ranked = rank_slots(
        candidate_slots,
        preferred_date=target_d,
        preferred_time_of_day="morning",
        preferred_time="11:00",
    )
    assert len(ranked) == 3
    assert ranked[0]["start_time"] == "11:00"
    assert ranked[0]["score"] > ranked[2]["score"]


def test_waiting_time_calculation(opt_setup):
    """Waiting time formula adds doctor delay + duration-weighted queue slippage."""
    db = opt_setup["db"]
    doc_id = opt_setup["doc_id"]
    target_d_str = get_target_weekday(2).strftime("%Y-%m-%d")

    create_appointment(
        {
            "patient_id": opt_setup["p1"],
            "doctor_id": doc_id,
            "appointment_date": target_d_str,
            "appointment_time": "09:00",
            "end_time": "09:30",
            "duration_minutes": 30,
            "status": "scheduled",
        },
        db_path=db,
    )

    wait_info = calculate_waiting_time(
        doctor_id=doc_id,
        appointment_date=target_d_str,
        appointment_time="09:30",
        db_path=db,
    )

    assert wait_info["patients_ahead"] == 1
    assert wait_info["doctor_delay"] == 15
    assert wait_info["estimated_wait_minutes"] == 19


def test_backfill_matcher_and_open_cancelled_filter(opt_setup):
    """Backfill matcher ranks urgent first, and already-rebooked cancelled slots are excluded."""
    db = opt_setup["db"]
    doc_id = opt_setup["doc_id"]
    p1 = opt_setup["p1"]
    p2 = opt_setup["p2"]
    target_d_str = get_target_weekday(2).strftime("%Y-%m-%d")

    # Book & cancel 09:30 slot
    aid, _ = create_appointment(
        {
            "patient_id": p1,
            "doctor_id": doc_id,
            "appointment_date": target_d_str,
            "appointment_time": "09:30",
            "duration_minutes": 30,
            "status": "scheduled",
        },
        db_path=db,
    )
    update_appointment_status(aid, "cancelled", "Test cancel", db_path=db)

    open_slots = get_open_cancelled_slots(db_path=db)
    assert any(s["id"] == aid for s in open_slots)

    create_waiting_entry(
        {
            "patient_id": p1,
            "doctor_id": doc_id,
            "preferred_date": target_d_str,
            "preferred_time_of_day": "morning",
            "priority": "urgent",
        },
        db_path=db,
    )
    create_waiting_entry(
        {
            "patient_id": p2,
            "doctor_id": doc_id,
            "preferred_date": target_d_str,
            "preferred_time_of_day": "afternoon",
            "priority": "normal",
        },
        db_path=db,
    )

    candidates = find_backfill_candidates_for_slot(
        doctor_id=doc_id,
        appointment_date=target_d_str,
        appointment_time="09:30",
        db_path=db,
    )
    assert len(candidates) >= 2
    assert candidates[0]["priority"] == "urgent"
    assert candidates[0]["patient_id"] == p1

    # Reallocate / backfill slot -> should no longer appear in open cancelled slots
    create_appointment(
        {
            "patient_id": p2,
            "doctor_id": doc_id,
            "appointment_date": target_d_str,
            "appointment_time": "09:30",
            "duration_minutes": 30,
            "status": "confirmed",
        },
        db_path=db,
    )
    open_after = get_open_cancelled_slots(db_path=db)
    assert not any(s["id"] == aid for s in open_after)
