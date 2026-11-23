"""
Deep Subsystem Integration & Boundary Stress Test Suite
Tests every edge case across Database constraints, AI inference sensitivity,
double-booking overlap topology, queuing theory, and slot optimization.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from datetime import date, timedelta

from database.db import (
    check_appointment_conflict,
    create_appointment,
    create_doctor,
    create_patient,
    create_waiting_entry,
    get_doctor_by_id,
    get_patients,
    init_db,
)
from modules.no_show_prediction import load_model_and_metadata, predict_noshow
from modules.slot_optimizer import (
    find_backfill_candidates_for_slot,
    get_candidate_slots_for_day,
)
from modules.waiting_time import calculate_waiting_time


def run_all_deep_tests():
    print("=" * 70)
    print("🏥 STARTING DEEP SYSTEM INTEGRATION & STRESS TEST")
    print("=" * 70)

    # ---------------------------------------------------------
    # 1. DATABASE CONSTRAINT & TRANSACTION STRESS TEST
    # ---------------------------------------------------------
    print("\n[TEST 1/6] Testing Database Schema, Foreign Keys & Constraints...")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        test_db = Path(f.name)

    init_db(test_db)

    # Test CHECK constraint on invalid age
    try:
        conn = sqlite3.connect(str(test_db))
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(
            "INSERT INTO patients (first_name, last_name, gender, age, phone) VALUES ('Bad', 'Age', 'M', -5, '123')"
        )
        conn.commit()
        raise AssertionError(
            "Database allowed negative age violating CHECK constraint!"
        )
    except sqlite3.IntegrityError:
        print("  ✓ CHECK constraint properly rejected negative age (-5).")
    finally:
        conn.close()

    # Test SQL injection safety in search
    create_patient(
        {
            "first_name": "Innocent",
            "last_name": "Patient",
            "gender": "F",
            "age": 28,
            "phone": "+1-555-0000",
        },
        db_path=test_db,
    )

    malicious_search = "' OR 1=1; DROP TABLE patients; --"
    res = get_patients(search_term=malicious_search, db_path=test_db)
    assert len(res) == 0
    # Confirm table still exists
    assert len(get_patients(db_path=test_db)) == 1
    print("  ✓ Parameterized SQL safely neutralized SQL injection attack string.")

    # ---------------------------------------------------------
    # 2. OVERLAP TOPOLOGY & DOUBLE-BOOKING STRESS TEST
    # ---------------------------------------------------------
    print("\n[TEST 2/6] Testing Double-Booking Overlap Geometry & Boundary Cases...")
    doc_id = create_doctor(
        {
            "name": "Dr. House",
            "specialization": "Diagnostic",
            "phone": "+1-555-1000",
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
            "start_time": "08:00",
            "end_time": "18:00",
            "slot_duration_minutes": 30,
        },
        db_path=test_db,
    )

    p_id = create_patient(
        {
            "first_name": "John",
            "last_name": "Doe",
            "gender": "M",
            "age": 45,
            "phone": "+1-555-1001",
        },
        db_path=test_db,
    )

    # Find a future weekday
    target_d = date.today() + timedelta(days=2)
    while target_d.weekday() >= 5:
        target_d += timedelta(days=1)
    target_d_str = target_d.strftime("%Y-%m-%d")

    # Base appointment: 10:00 - 10:30
    _appt_id, err = create_appointment(
        {
            "patient_id": p_id,
            "doctor_id": doc_id,
            "appointment_date": target_d_str,
            "appointment_time": "10:00",
            "end_time": "10:30",
            "duration_minutes": 30,
            "status": "scheduled",
        },
        db_path=test_db,
    )
    assert err is None
    print("  ✓ Base appointment created (10:00 - 10:30).")

    # Scenario A: Exact overlap (10:00 - 10:30) -> REJECT
    c1, _ = check_appointment_conflict(
        doc_id, target_d_str, "10:00", "10:30", db_path=test_db
    )
    assert c1 is True
    print("  ✓ Exact overlap (10:00 - 10:30) correctly detected as conflict.")

    # Scenario B: Partial front overlap (09:45 - 10:15) -> REJECT
    c2, _ = check_appointment_conflict(
        doc_id, target_d_str, "09:45", "10:15", db_path=test_db
    )
    assert c2 is True
    print("  ✓ Partial front overlap (09:45 - 10:15) correctly detected as conflict.")

    # Scenario C: Partial back overlap (10:15 - 10:45) -> REJECT
    c3, _ = check_appointment_conflict(
        doc_id, target_d_str, "10:15", "10:45", db_path=test_db
    )
    assert c3 is True
    print("  ✓ Partial back overlap (10:15 - 10:45) correctly detected as conflict.")

    # Scenario D: Engulfing overlap (09:30 - 11:00) -> REJECT
    c4, _ = check_appointment_conflict(
        doc_id, target_d_str, "09:30", "11:00", db_path=test_db
    )
    assert c4 is True
    print("  ✓ Engulfing overlap (09:30 - 11:00) correctly detected as conflict.")

    # Scenario E: Adjacent preceding slot (09:30 - 10:00) -> ALLOW!
    c5, _ = check_appointment_conflict(
        doc_id, target_d_str, "09:30", "10:00", db_path=test_db
    )
    assert c5 is False
    print(
        "  ✓ Adjacent preceding slot (09:30 - 10:00) correctly ALLOWED (touching boundary)."
    )

    # Scenario F: Adjacent succeeding slot (10:30 - 11:00) -> ALLOW!
    c6, _ = check_appointment_conflict(
        doc_id, target_d_str, "10:30", "11:00", db_path=test_db
    )
    assert c6 is False
    print(
        "  ✓ Adjacent succeeding slot (10:30 - 11:00) correctly ALLOWED (touching boundary)."
    )

    # ---------------------------------------------------------
    # 3. MACHINE LEARNING MODEL SENSITIVITY & INVARIANCE TEST
    # ---------------------------------------------------------
    print(
        "\n[TEST 3/6] Testing AI No-Show Model Sensitivity & Behavioral Monotonicity..."
    )
    model, metadata = load_model_and_metadata()
    assert model is not None, "Model must load from models/noshow_model.joblib"
    print(
        f"  ✓ Model loaded: {metadata['model_type']} (Test ROC-AUC: {metadata['test_metrics']['roc_auc']:.4f})"
    )

    # Monotonicity test: As lead days increase, does risk increase?
    patient_base = {
        "age": 35,
        "gender": "F",
        "scholarship": 0,
        "hypertension": 0,
        "diabetes": 0,
        "alcoholism": 0,
        "disability": 0,
    }
    today_str = date.today().strftime("%Y-%m-%d")

    # 0 days lead time
    res_0 = predict_noshow(
        patient_base, today_str, scheduled_date=today_str, sms_received=1
    )
    # 7 days lead time
    date_7 = (date.today() + timedelta(days=7)).strftime("%Y-%m-%d")
    res_7 = predict_noshow(
        patient_base, date_7, scheduled_date=today_str, sms_received=1
    )
    # 30 days lead time
    date_30 = (date.today() + timedelta(days=30)).strftime("%Y-%m-%d")
    res_30 = predict_noshow(
        patient_base, date_30, scheduled_date=today_str, sms_received=1
    )

    assert res_0["probability"] <= res_7["probability"] <= res_30["probability"]
    print(
        f"  ✓ Monotonicity confirmed: Lead 0d={res_0['probability']:.1%} <= Lead 7d={res_7['probability']:.1%} <= Lead 30d={res_30['probability']:.1%}"
    )

    # SMS Sensitivity test: Does missing SMS increase risk?
    res_no_sms = predict_noshow(
        patient_base, date_7, scheduled_date=today_str, sms_received=0
    )
    res_with_sms = predict_noshow(
        patient_base, date_7, scheduled_date=today_str, sms_received=1
    )
    assert res_no_sms["probability"] > res_with_sms["probability"]
    print(
        f"  ✓ SMS protective effect confirmed: No-SMS={res_no_sms['probability']:.1%} > With-SMS={res_with_sms['probability']:.1%}"
    )

    # ---------------------------------------------------------
    # 4. EXPLAINABLE QUEUING & WAITING-TIME TEST
    # ---------------------------------------------------------
    print(
        "\n[TEST 4/6] Testing Explainable Queuing Formula & Clinician Delay Adjustment..."
    )
    # Add second appointment at 10:30
    create_appointment(
        {
            "patient_id": p_id,
            "doctor_id": doc_id,
            "appointment_date": target_d_str,
            "appointment_time": "10:30",
            "end_time": "11:00",
            "duration_minutes": 30,
            "status": "scheduled",
        },
        db_path=test_db,
    )

    # Calculate wait for 10:30 appointment (1 patient ahead at 10:00)
    w_info = calculate_waiting_time(doc_id, target_d_str, "10:30", db_path=test_db)
    assert w_info["patients_ahead"] == 1
    # Doctor has 0 delay currently, 1 patient ahead * 4 min buffer = 4 mins
    assert w_info["estimated_wait_minutes"] == 4
    print(
        "  ✓ Waiting time correctly computed: 1 patient ahead × 4 min = 4 minutes wait."
    )

    # ---------------------------------------------------------
    # 5. SLOT OPTIMIZER & LUNCH BREAK EXCLUSION TEST
    # ---------------------------------------------------------
    print("\n[TEST 5/6] Testing Slot Optimizer Constraints & Lunch Break Exclusion...")
    doc = get_doctor_by_id(doc_id, db_path=test_db)
    available_slots = get_candidate_slots_for_day(doc, target_d, db_path=test_db)

    # Confirm lunch window (12:30 - 13:30) is NEVER in candidate slots
    for slot in available_slots:
        st_t = slot["start_time"]
        assert not ("12:30" <= st_t < "13:30"), (
            f"Slot optimizer generated a slot inside lunch break! ({st_t})"
        )
        # Confirm existing appointment (10:00 - 10:30) is not in available slots
        assert st_t != "10:00", "Slot optimizer generated a booked slot! (10:00)"
    print(f"  ✓ Generated {len(available_slots)} open candidate slots.")
    print(
        "  ✓ Confirmed 100% exclusion of clinic lunch break (12:30 - 13:30) and booked intervals."
    )

    # ---------------------------------------------------------
    # 6. CANCELLATION BACKFILL & WAITING LIST MATCH TEST
    # ---------------------------------------------------------
    print("\n[TEST 6/6] Testing Cancellation Backfill & Waiting List Prioritization...")
    # Add urgent patient and normal patient to waiting list
    p_urgent = create_patient(
        {
            "first_name": "Urgent",
            "last_name": "Case",
            "gender": "F",
            "age": 60,
            "phone": "111",
        },
        db_path=test_db,
    )
    p_normal = create_patient(
        {
            "first_name": "Routine",
            "last_name": "Case",
            "gender": "M",
            "age": 25,
            "phone": "222",
        },
        db_path=test_db,
    )

    create_waiting_entry(
        {
            "patient_id": p_normal,
            "doctor_id": doc_id,
            "preferred_date": target_d_str,
            "preferred_time_of_day": "morning",
            "priority": "normal",
        },
        db_path=test_db,
    )

    create_waiting_entry(
        {
            "patient_id": p_urgent,
            "doctor_id": doc_id,
            "preferred_date": target_d_str,
            "preferred_time_of_day": "morning",
            "priority": "urgent",
        },
        db_path=test_db,
    )

    candidates = find_backfill_candidates_for_slot(
        doc_id, target_d_str, "10:00", db_path=test_db
    )
    assert len(candidates) == 2
    assert candidates[0]["priority"] == "urgent"
    assert candidates[0]["patient_id"] == p_urgent
    assert candidates[0]["match_score"] > candidates[1]["match_score"]
    print(
        f"  ✓ Backfill prioritization verified: Urgent patient (Score {candidates[0]['match_score']}) ranked ahead of Normal patient (Score {candidates[1]['match_score']})."
    )

    # Clean up test database
    if test_db.exists():
        os.unlink(test_db)

    print("\n" + "=" * 70)
    print("🎉 ALL 6 DEEP SUBSYSTEM INTEGRATION TESTS PASSED WITH 100% SUCCESS!")
    print("=" * 70)


if __name__ == "__main__":
    run_all_deep_tests()
