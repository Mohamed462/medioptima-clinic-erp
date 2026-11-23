"""Unit tests for PBKDF2 authentication, user management, audit logs, and RBAC routing."""

from __future__ import annotations

from pathlib import Path

from database.db import (
    authenticate_user,
    create_user,
    delete_user_account,
    get_audit_logs,
    get_clinic_settings,
    get_doctors,
    get_patients,
    get_user_by_id,
    get_users,
    hash_password,
    init_db,
    log_audit,
    reset_user_password,
    seed_default_users_if_empty,
    seed_sample_data_if_empty,
    update_clinic_settings,
    update_user_account,
    verify_password,
)
from modules.auth import get_allowed_routes
from utils.i18n import format_currency, t_audit_action, t_plural_ar
from utils.ui_components import build_ics_invite, build_printable_pass_html


def _setup_temp_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "test_auth.db"
    init_db(db_path=db_path)
    return db_path


def test_password_hashing_and_verification() -> None:
    """PBKDF2 hashes verify matching passwords and reject wrong or malformed hashes."""
    stored = hash_password("SecurePass!2026")
    assert "$" in stored
    assert verify_password("SecurePass!2026", stored) is True
    assert verify_password("WrongPass!2026", stored) is False
    assert verify_password("SecurePass!2026", "malformed-without-dollar") is False


def test_user_creation_duplicate_and_authentication(tmp_path: Path) -> None:
    """User creation enforces unique usernames and authenticates valid credentials only."""
    db_path = _setup_temp_db(tmp_path)

    ok, err, uid = create_user(
        username="nurse.aya",
        password="ClinicUser#1",
        full_name="Aya Hassan",
        role="receptionist",
        email="aya@medioptima.ai",
        phone="555-8001",
        db_path=db_path,
    )
    assert ok is True
    assert err is None
    assert uid is not None

    dup_ok, dup_err, dup_uid = create_user(
        username="nurse.aya",
        password="AnotherPassword#2",
        full_name="Duplicate",
        role="receptionist",
        db_path=db_path,
    )
    assert dup_ok is False
    assert dup_err is not None
    assert dup_uid is None

    authed = authenticate_user("nurse.aya", "ClinicUser#1", db_path=db_path)
    assert authed is not None
    assert authed["id"] == uid
    assert authed["role"] == "receptionist"
    assert "password_hash" not in authed

    assert authenticate_user("nurse.aya", "wrong", db_path=db_path) is None
    assert authenticate_user("missing.user", "ClinicUser#1", db_path=db_path) is None

    fetched = get_user_by_id(uid, db_path=db_path)
    assert fetched is not None
    assert fetched["username"] == "nurse.aya"
    assert len(get_users(db_path=db_path)) == 1


def test_seed_default_users_and_audit_trail(tmp_path: Path) -> None:
    """Demo seeding creates all 5 RBAC personas and audit logging records ordered events."""
    db_path = _setup_temp_db(tmp_path)
    seed_sample_data_if_empty(db_path=db_path)
    seed_default_users_if_empty(db_path=db_path)

    users = get_users(db_path=db_path)
    usernames = {u["username"] for u in users}
    assert {"admin", "dr.sarah", "dr.marcus", "receptionist", "patient"}.issubset(
        usernames
    )

    assert authenticate_user("admin", "admin123", db_path=db_path) is not None
    assert authenticate_user("dr.sarah", "doctor123", db_path=db_path) is not None
    assert authenticate_user("receptionist", "recep123", db_path=db_path) is not None
    assert authenticate_user("patient", "patient123", db_path=db_path) is not None
    users_by_name = {u["username"]: u for u in users}
    assert users_by_name["dr.sarah"]["doctor_id"] == get_doctors(db_path=db_path)[0]["id"]
    assert users_by_name["patient"]["patient_id"] == get_patients(db_path=db_path)[0]["id"]

    logged = log_audit(
        "admin",
        "RBAC_CHECK",
        "Verified RBAC demo baseline",
        db_path=db_path,
    )
    assert logged is True

    logs = get_audit_logs(limit=10, db_path=db_path)
    assert any(entry["action"] == "RBAC_CHECK" for entry in logs)
    filtered_action = get_audit_logs(
        limit=10, action_filter="RBAC_CHECK", db_path=db_path
    )
    assert len(filtered_action) == 1
    assert filtered_action[0]["action"] == "RBAC_CHECK"

    filtered_search = get_audit_logs(
        limit=10, search_term="demo baseline", db_path=db_path
    )
    assert len(filtered_search) == 1


def test_legacy_seed_accounts_are_linked_to_existing_synthetic_profiles(tmp_path: Path) -> None:
    db_path = _setup_temp_db(tmp_path)
    seed_sample_data_if_empty(db_path=db_path)
    from database.db import get_db_connection

    with get_db_connection(db_path) as conn:
        conn.execute("UPDATE users SET doctor_id = NULL WHERE username = 'dr.sarah'")
        conn.execute("UPDATE users SET patient_id = NULL WHERE username = 'patient'")
        conn.commit()

    assert seed_sample_data_if_empty(db_path=db_path) is False
    users_by_name = {u["username"]: u for u in get_users(db_path=db_path)}
    assert users_by_name["dr.sarah"]["doctor_id"] == get_doctors(db_path=db_path)[0]["id"]
    assert users_by_name["patient"]["patient_id"] == get_patients(db_path=db_path)[0]["id"]


def test_rbac_allowed_routes_isolation() -> None:
    """Each role receives strictly scoped routes and unknown roles fall back to patient."""
    admin_routes = get_allowed_routes("admin")
    assert "admin_audit" in admin_routes
    assert "dashboard" in admin_routes
    assert "patient_portal" not in admin_routes

    doctor_routes = get_allowed_routes("doctor")
    assert "appointments" in doctor_routes
    assert "admin_audit" not in doctor_routes
    assert "patient_portal" not in doctor_routes

    recep_routes = get_allowed_routes("receptionist")
    assert "optimizer" in recep_routes
    assert "admin_audit" not in recep_routes

    patient_routes = get_allowed_routes("patient")
    assert patient_routes == ["patient_portal"]
    assert get_allowed_routes(None) == ["patient_portal"]
    assert get_allowed_routes("unknown_role") == ["patient_portal"]


def test_user_lifecycle_governance_controls(tmp_path: Path) -> None:
    """Admins can update user roles/status, reset passwords, and delete accounts safely."""
    db_path = _setup_temp_db(tmp_path)
    ok, _, uid = create_user(
        username="staff.omar",
        password="InitialPass#9",
        full_name="Omar Adel",
        role="receptionist",
        db_path=db_path,
    )
    assert ok is True and uid is not None

    upd_ok, upd_err = update_user_account(
        uid, role="doctor", is_active=False, db_path=db_path
    )
    assert upd_ok is True and upd_err is None
    updated = get_user_by_id(uid, db_path=db_path)
    assert updated is not None
    assert updated["role"] == "doctor"
    assert updated["is_active"] == 0
    assert authenticate_user("staff.omar", "InitialPass#9", db_path=db_path) is None

    re_ok, _ = update_user_account(uid, is_active=True, db_path=db_path)
    assert re_ok is True

    bad_pw, _ = reset_user_password(uid, "123", db_path=db_path)
    assert bad_pw is False
    good_pw, _ = reset_user_password(uid, "ResetStrong#2026", db_path=db_path)
    assert good_pw is True
    assert (
        authenticate_user("staff.omar", "ResetStrong#2026", db_path=db_path) is not None
    )

    del_ok, del_err = delete_user_account(uid, db_path=db_path)
    assert del_ok is True and del_err is None
    assert get_user_by_id(uid, db_path=db_path) is None


def test_clinic_settings_persistence_and_exports(tmp_path: Path) -> None:
    """Clinic settings persist updates and calendar/printable pass builders produce valid artifacts."""
    db_path = _setup_temp_db(tmp_path)
    defaults = get_clinic_settings(db_path=db_path)
    assert defaults["currency"] == "USD"
    assert float(defaults["consultation_fee"]) == 85.0

    ok, err = update_clinic_settings(
        {
            "clinic_name": "Nile Valley Care",
            "currency": "SAR",
            "consultation_fee": "220",
        },
        db_path=db_path,
    )
    assert ok is True and err is None
    saved = get_clinic_settings(db_path=db_path)
    assert saved["clinic_name"] == "Nile Valley Care"
    assert saved["currency"] == "SAR"
    assert saved["consultation_fee"] == "220"

    sample_appt = {
        "id": 42,
        "appointment_date": "2026-12-01",
        "appointment_time": "10:30",
        "end_time": "11:00",
        "doctor_name": "Dr. Sarah Chen",
        "doctor_specialization": "Cardiology",
        "doctor_room": "B-204",
        "patient_first_name": "Layla",
        "patient_last_name": "Mansour",
        "reason_for_visit": "Follow-up",
        "status": "confirmed",
    }
    ics_bytes = build_ics_invite(sample_appt, clinic_name=saved["clinic_name"])
    ics_text = ics_bytes.decode("utf-8")
    assert "BEGIN:VCALENDAR" in ics_text
    assert "BEGIN:VEVENT" in ics_text
    assert "Nile Valley Care" in ics_text
    assert "PASS ID: OPT-0042".lower() in ics_text.lower()

    html_bytes = build_printable_pass_html(
        sample_appt, lang="ar", clinic_name=saved["clinic_name"]
    )
    html_text = html_bytes.decode("utf-8")
    assert 'lang="ar" dir="rtl"' in html_text
    assert "Nile Valley Care" in html_text
    assert "#OPT-0042" in html_text


def test_i18n_arabic_plurals_and_currency() -> None:
    """Arabic pluralization and currency formatting follow dual/plural/singular rules accurately."""
    assert t_plural_ar(1, "دقيقة", "دقيقتان", "دقائق", "min", "mins", "ar") == "1 دقيقة"
    assert t_plural_ar(2, "دقيقة", "دقيقتان", "دقائق", "min", "mins", "ar") == "دقيقتان"
    assert t_plural_ar(5, "دقيقة", "دقيقتان", "دقائق", "min", "mins", "ar") == "5 دقائق"
    assert (
        t_plural_ar(15, "دقيقة", "دقيقتان", "دقائق", "min", "mins", "ar") == "15 دقيقة"
    )
    assert t_plural_ar(5, "دقيقة", "دقيقتان", "دقائق", "min", "mins", "en") == "5 mins"
    assert format_currency(1500, "USD", "en") == "$1,500"
    assert "ر.س" in format_currency(1500, "SAR", "ar")
    assert t_audit_action("LOGIN", "ar") == "تسجيل دخول"
