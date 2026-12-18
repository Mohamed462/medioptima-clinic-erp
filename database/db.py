"""
Database Access Layer for Medical Appointment Optimization Platform
Provides SQLite connection management, ACID transactions, conflict prevention,
and comprehensive CRUD operations for patients, doctors, appointments, and waiting list.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DB_PATH = Path(
    os.environ.get(
        "MEDIOPTIMA_DB_PATH",
        str(Path(__file__).resolve().parent.parent / "data" / "clinic.db"),
    )
).expanduser()
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_db_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Create a thread-safe connection to SQLite with WAL mode and foreign keys enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Initialize database tables using schema.sql and run safe schema migrations."""
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Schema file not found at {SCHEMA_PATH}")

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    with get_db_connection(db_path) as conn:
        conn.executescript(schema_sql)

        # Patient profile fields added with the unified clinic workspace.
        patient_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(patients)").fetchall()
        }
        patient_migrations = {
            "date_of_birth": "TEXT",
            "address": "TEXT",
            "emergency_contact_name": "TEXT",
            "emergency_contact_phone": "TEXT",
            "preferred_language": "TEXT NOT NULL DEFAULT 'ar'",
        }
        for column, declaration in patient_migrations.items():
            if column not in patient_cols:
                conn.execute(f"ALTER TABLE patients ADD COLUMN {column} {declaration}")

        # Idempotent migration for existing databases missing break_start / break_end
        doctor_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(doctors)").fetchall()
        }
        if "break_start" not in doctor_cols:
            conn.execute(
                "ALTER TABLE doctors ADD COLUMN break_start TEXT NOT NULL DEFAULT '12:30'"
            )
        if "break_end" not in doctor_cols:
            conn.execute(
                "ALTER TABLE doctors ADD COLUMN break_end TEXT NOT NULL DEFAULT '13:30'"
            )

        # Idempotent migration for waiting_list missing preferred_specialization
        waiting_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(waiting_list)").fetchall()
        }
        if "preferred_specialization" not in waiting_cols:
            conn.execute(
                "ALTER TABLE waiting_list ADD COLUMN preferred_specialization TEXT DEFAULT NULL"
            )
        if "source_appointment_id" not in waiting_cols:
            conn.execute(
                "ALTER TABLE waiting_list ADD COLUMN source_appointment_id INTEGER REFERENCES appointments(id) ON DELETE SET NULL"
            )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_waiting_source_appointment_open "
            "ON waiting_list(source_appointment_id) "
            "WHERE source_appointment_id IS NOT NULL AND status = 'waiting'"
        )

        # Ensure users and audit_logs tables exist if migrating old db
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('admin', 'doctor', 'receptionist', 'patient')),
                doctor_id INTEGER,
                patient_id INTEGER,
                email TEXT,
                phone TEXT,
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE SET NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL,
                ip_address TEXT DEFAULT '127.0.0.1',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS clinic_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.commit()


# ============================================================================
# PATIENTS CRUD
# ============================================================================


def get_patients(
    search_term: str | None = None, db_path: Path = DB_PATH
) -> list[dict[str, Any]]:
    """Retrieve all patients, optionally filtered by name, phone, or email."""
    query = """
        SELECT id, first_name, last_name, gender, age, phone, email,
               scholarship, hypertension, diabetes, alcoholism, disability,
               sms_reminder, notes, date_of_birth, address, emergency_contact_name,
               emergency_contact_phone, preferred_language, created_at
        FROM patients
    """
    params: list[Any] = []
    if search_term and search_term.strip():
        term = f"%{search_term.strip()}%"
        query += " WHERE first_name LIKE ? OR last_name LIKE ? OR phone LIKE ? OR email LIKE ?"
        params = [term, term, term, term]

    query += " ORDER BY id DESC"

    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def get_patient_by_id(
    patient_id: int, db_path: Path = DB_PATH
) -> dict[str, Any] | None:
    """Get single patient by ID."""
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM patients WHERE id = ?", (patient_id,)
        ).fetchone()
        return dict(row) if row else None


def find_patient_duplicate_candidates(data: dict[str, Any], db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Return minimal, staff-reviewable matches by phone, email, or exact name."""
    def phone_key(value: Any) -> str:
        return "".join(character for character in str(value or "") if character.isdecimal())

    first_name = " ".join(str(data.get("first_name") or "").casefold().split())
    last_name = " ".join(str(data.get("last_name") or "").casefold().split())
    phone = phone_key(data.get("phone"))
    email = str(data.get("email") or "").strip().casefold()
    candidates: list[dict[str, Any]] = []
    for patient in get_patients(db_path=db_path):
        matches: list[str] = []
        if len(phone) >= 7 and phone_key(patient.get("phone")) == phone:
            matches.append("phone")
        if email and str(patient.get("email") or "").strip().casefold() == email:
            matches.append("email")
        existing_first = " ".join(str(patient.get("first_name") or "").casefold().split())
        existing_last = " ".join(str(patient.get("last_name") or "").casefold().split())
        if first_name and last_name and existing_first == first_name and existing_last == last_name:
            matches.append("name")
        if matches:
            candidates.append({
                "id": patient["id"],
                "full_name": f"{patient['first_name']} {patient['last_name']}",
                "phone": patient.get("phone"),
                "email": patient.get("email"),
                "matched_on": matches,
            })
    return sorted(candidates, key=lambda row: (len(row["matched_on"]), -int(row["id"])), reverse=True)


def create_patient(data: dict[str, Any], db_path: Path = DB_PATH) -> int:
    """Insert a new patient and return the assigned ID."""
    query = """
        INSERT INTO patients (
            first_name, last_name, gender, age, phone, email,
            scholarship, hypertension, diabetes, alcoholism, disability,
            sms_reminder, notes, date_of_birth, address, emergency_contact_name,
            emergency_contact_phone, preferred_language
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        data["first_name"].strip(),
        data["last_name"].strip(),
        data["gender"],
        int(data["age"]),
        data["phone"].strip(),
        (data.get("email") or "").strip() or None,
        int(data.get("scholarship", 0)),
        int(data.get("hypertension", 0)),
        int(data.get("diabetes", 0)),
        int(data.get("alcoholism", 0)),
        int(data.get("disability", 0)),
        int(data.get("sms_reminder", 1)),
        (data.get("notes") or "").strip() or None,
        (data.get("date_of_birth") or "").strip() or None,
        (data.get("address") or "").strip() or None,
        (data.get("emergency_contact_name") or "").strip() or None,
        (data.get("emergency_contact_phone") or "").strip() or None,
        data.get("preferred_language") or "ar",
    )
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid


def update_patient(
    patient_id: int, data: dict[str, Any], db_path: Path = DB_PATH
) -> bool:
    """Update existing patient details."""
    query = """
        UPDATE patients SET
            first_name = ?, last_name = ?, gender = ?, age = ?, phone = ?, email = ?,
            scholarship = ?, hypertension = ?, diabetes = ?, alcoholism = ?, disability = ?,
            sms_reminder = ?, notes = ?, date_of_birth = ?, address = ?,
            emergency_contact_name = ?, emergency_contact_phone = ?, preferred_language = ?
        WHERE id = ?
    """
    params = (
        data["first_name"].strip(),
        data["last_name"].strip(),
        data["gender"],
        int(data["age"]),
        data["phone"].strip(),
        (data.get("email") or "").strip() or None,
        int(data.get("scholarship", 0)),
        int(data.get("hypertension", 0)),
        int(data.get("diabetes", 0)),
        int(data.get("alcoholism", 0)),
        int(data.get("disability", 0)),
        int(data.get("sms_reminder", 1)),
        (data.get("notes") or "").strip() or None,
        (data.get("date_of_birth") or "").strip() or None,
        (data.get("address") or "").strip() or None,
        (data.get("emergency_contact_name") or "").strip() or None,
        (data.get("emergency_contact_phone") or "").strip() or None,
        data.get("preferred_language") or "ar",
        patient_id,
    )
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.rowcount > 0


def delete_patient(patient_id: int, db_path: Path = DB_PATH) -> bool:
    """Delete a patient (cascades to appointments and waiting list)."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
        conn.commit()
        return cursor.rowcount > 0


def has_active_appointments_for_patient(
    patient_id: int, db_path: Path = DB_PATH
) -> bool:
    """Returns True if patient has scheduled or confirmed upcoming appointments."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT 1 FROM appointments
            WHERE patient_id = ?
              AND status IN ('scheduled', 'confirmed')
              AND appointment_date >= ?
            LIMIT 1
            """,
            (patient_id, today_str),
        ).fetchone()
        return bool(row)


# ============================================================================
# DOCTORS CRUD & UNAVAILABLE / BLOCKED PERIODS
# ============================================================================


def get_doctors(
    specialty: str | None = None, db_path: Path = DB_PATH
) -> list[dict[str, Any]]:
    """Retrieve all doctors, optionally filtered by medical specialty."""
    query = """
        SELECT id, name, specialization, phone, email, working_days,
               start_time, end_time, break_start, break_end,
               slot_duration_minutes, current_delay_minutes,
               room_number, created_at
        FROM doctors
    """
    params: list[Any] = []
    if specialty and specialty.strip():
        query += " WHERE specialization = ?"
        params.append(specialty.strip())

    query += " ORDER BY name ASC"

    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def get_doctor_by_id(doctor_id: int, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    """Get single doctor by ID."""
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM doctors WHERE id = ?", (doctor_id,)
        ).fetchone()
        return dict(row) if row else None


def create_doctor(data: dict[str, Any], db_path: Path = DB_PATH) -> int:
    """Insert a new doctor record."""
    query = """
        INSERT INTO doctors (
            name, specialization, phone, email, working_days,
            start_time, end_time, break_start, break_end,
            slot_duration_minutes, current_delay_minutes, room_number
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        data["name"].strip(),
        data["specialization"].strip(),
        data["phone"].strip(),
        (data.get("email") or "").strip() or None,
        data.get("working_days", "Monday,Tuesday,Wednesday,Thursday,Friday"),
        data.get("start_time", "09:00"),
        data.get("end_time", "17:00"),
        data.get("break_start", "12:30"),
        data.get("break_end", "13:30"),
        int(data.get("slot_duration_minutes", 30)),
        int(data.get("current_delay_minutes", 0)),
        str(data.get("room_number", "101")).strip(),
    )
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid


def update_doctor(
    doctor_id: int, data: dict[str, Any], db_path: Path = DB_PATH
) -> bool:
    """Update doctor information."""
    query = """
        UPDATE doctors SET
            name = ?, specialization = ?, phone = ?, email = ?, working_days = ?,
            start_time = ?, end_time = ?, break_start = ?, break_end = ?,
            slot_duration_minutes = ?, current_delay_minutes = ?, room_number = ?
        WHERE id = ?
    """
    params = (
        data["name"].strip(),
        data["specialization"].strip(),
        data["phone"].strip(),
        (data.get("email") or "").strip() or None,
        data.get("working_days", "Monday,Tuesday,Wednesday,Thursday,Friday"),
        data.get("start_time", "09:00"),
        data.get("end_time", "17:00"),
        data.get("break_start", "12:30"),
        data.get("break_end", "13:30"),
        int(data.get("slot_duration_minutes", 30)),
        int(data.get("current_delay_minutes", 0)),
        str(data.get("room_number", "101")).strip(),
        doctor_id,
    )
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.rowcount > 0


def delete_doctor(doctor_id: int, db_path: Path = DB_PATH) -> bool:
    """Delete a doctor."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
        conn.commit()
        return cursor.rowcount > 0


def has_active_appointments_for_doctor(doctor_id: int, db_path: Path = DB_PATH) -> bool:
    """Returns True if doctor has scheduled or confirmed upcoming appointments."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT 1 FROM appointments
            WHERE doctor_id = ?
              AND status IN ('scheduled', 'confirmed')
              AND appointment_date >= ?
            LIMIT 1
            """,
            (doctor_id, today_str),
        ).fetchone()
        return bool(row)


def get_blocked_slots(
    doctor_id: int | None = None,
    blocked_date: str | None = None,
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    """Retrieve unavailable/blocked time windows for doctors."""
    query = """
        SELECT b.id, b.doctor_id, b.blocked_date, b.start_time, b.end_time,
               b.reason, b.created_at, d.name AS doctor_name, d.specialization
        FROM doctor_blocked_slots b
        JOIN doctors d ON b.doctor_id = d.id
        WHERE 1=1
    """
    params: list[Any] = []
    if doctor_id is not None:
        query += " AND b.doctor_id = ?"
        params.append(int(doctor_id))
    if blocked_date:
        query += " AND b.blocked_date = ?"
        params.append(blocked_date)

    query += " ORDER BY b.blocked_date ASC, b.start_time ASC"

    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def create_blocked_slot(
    data: dict[str, Any], db_path: Path = DB_PATH
) -> tuple[int | None, str | None]:
    """Create a doctor unavailable/blocked time period after validating format."""
    try:
        datetime.strptime(data["blocked_date"], "%Y-%m-%d")
        t_start = datetime.strptime(data["start_time"].strip(), "%H:%M")
        t_end = datetime.strptime(data["end_time"].strip(), "%H:%M")
    except (ValueError, KeyError):
        return None, "Invalid date or time format. Expected YYYY-MM-DD and HH:MM."

    if t_start >= t_end:
        return None, "Blocked period end time must be after start time."

    query = """
        INSERT INTO doctor_blocked_slots (doctor_id, blocked_date, start_time, end_time, reason)
        VALUES (?, ?, ?, ?, ?)
    """
    params = (
        int(data["doctor_id"]),
        data["blocked_date"],
        t_start.strftime("%H:%M"),
        t_end.strftime("%H:%M"),
        (data.get("reason") or "Unavailable").strip(),
    )
    with get_db_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        doctor = conn.execute("SELECT id FROM doctors WHERE id=?", (params[0],)).fetchone()
        if not doctor:
            return None, "Physician not found."
        appointment = conn.execute(
            """SELECT id, appointment_time, end_time FROM appointments
               WHERE doctor_id=? AND appointment_date=?
                 AND status IN ('scheduled', 'confirmed')
                 AND appointment_time < ? AND end_time > ? LIMIT 1""",
            (params[0], params[1], params[3], params[2]),
        ).fetchone()
        if appointment:
            return None, f"Cannot block time while appointment #{appointment['id']} is booked."
        overlap = conn.execute(
            """SELECT id FROM doctor_blocked_slots
               WHERE doctor_id=? AND blocked_date=?
                 AND start_time < ? AND end_time > ? LIMIT 1""",
            (params[0], params[1], params[3], params[2]),
        ).fetchone()
        if overlap:
            return None, f"Blocked period overlaps existing block #{overlap['id']}."
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid, None


def delete_blocked_slot(slot_id: int, db_path: Path = DB_PATH) -> bool:
    """Delete a blocked time period."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM doctor_blocked_slots WHERE id = ?", (slot_id,)
        )
        conn.commit()
        return cursor.rowcount > 0


# ============================================================================
# APPOINTMENTS CRUD & CONFLICT PREVENTION
# ============================================================================


def check_appointment_conflict(
    doctor_id: int,
    appointment_date: str,
    appointment_time: str,
    end_time: str,
    exclude_appointment_id: int | None = None,
    db_path: Path = DB_PATH,
) -> tuple[bool, str | None]:
    """
    Checks if a proposed time slot conflicts with an existing booking for the doctor.
    Interval overlap occurs if: (new_start < existing_end) AND (new_end > existing_start)
    Only considers active statuses: 'scheduled' and 'confirmed'.
    """
    query = """
        SELECT id, appointment_time, end_time, status
        FROM appointments
        WHERE doctor_id = ?
          AND appointment_date = ?
          AND status IN ('scheduled', 'confirmed')
          AND appointment_time < ?
          AND end_time > ?
    """
    params: list[Any] = [doctor_id, appointment_date, end_time, appointment_time]

    if exclude_appointment_id:
        query += " AND id != ?"
        params.append(exclude_appointment_id)

    with get_db_connection(db_path) as conn:
        conflict = conn.execute(query, params).fetchone()
        if conflict:
            return (
                True,
                f"Conflict with active appointment #{conflict['id']} ({conflict['appointment_time']} - {conflict['end_time']})",
            )
        return False, None


def validate_doctor_availability(
    doctor_id: int,
    appointment_date: str,
    appointment_time: str,
    end_time: str,
    db_path: Path = DB_PATH,
) -> tuple[bool, str | None]:
    """
    Verifies that:
    1. Date and time formats are valid and end_time > start_time.
    2. Appointment date/time is not in the past (including earlier today).
    3. The day of the week is within the doctor's scheduled working days.
    4. The slot start and end fall strictly within doctor's working hours.
    5. The slot does not overlap with the doctor's configured break period.
    6. The slot does not overlap with any doctor unavailable / blocked period.
    """
    try:
        appt_date_obj = datetime.strptime(appointment_date, "%Y-%m-%d").date()
        start_dt = datetime.strptime(
            f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M"
        )
        end_dt = datetime.strptime(f"{appointment_date} {end_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return False, "Invalid date or time format. Expected YYYY-MM-DD and HH:MM."

    if start_dt >= end_dt:
        return False, "Appointment end time must be after start time."

    now = datetime.now()
    if appt_date_obj < now.date():
        return False, "Cannot schedule appointments in the past."
    if appt_date_obj == now.date() and start_dt <= now:
        return (
            False,
            f"Cannot schedule an appointment at {appointment_time} today because that time has already passed.",
        )

    # Check doctor profile
    doctor = get_doctor_by_id(doctor_id, db_path)
    if not doctor:
        return False, f"Doctor #{doctor_id} not found."

    day_name = appt_date_obj.strftime("%A")
    allowed_days = [d.strip() for d in doctor["working_days"].split(",")]
    if day_name not in allowed_days:
        return (
            False,
            f"Doctor {doctor['name']} does not work on {day_name}s (Working days: {doctor['working_days']}).",
        )

    # Working hours check
    if appointment_time < doctor["start_time"] or end_time > doctor["end_time"]:
        return (
            False,
            f"Time slot {appointment_time}-{end_time} is outside doctor's shift ({doctor['start_time']} - {doctor['end_time']}).",
        )

    # Break period check
    break_start = (doctor.get("break_start") or "").strip()
    break_end = (doctor.get("break_end") or "").strip()
    if (
        break_start
        and break_end
        and break_start < break_end
        and appointment_time < break_end
        and end_time > break_start
    ):
        return (
            False,
            f"Time slot {appointment_time}-{end_time} overlaps with doctor's break period ({break_start} - {break_end}).",
        )

    # Blocked / unavailable period check
    blocked = get_blocked_slots(
        doctor_id=doctor_id, blocked_date=appointment_date, db_path=db_path
    )
    for b in blocked:
        if appointment_time < b["end_time"] and end_time > b["start_time"]:
            return (
                False,
                f"Time slot {appointment_time}-{end_time} falls during an unavailable period ({b['start_time']} - {b['end_time']}: {b['reason']}).",
            )

    return True, None


def calculate_end_time(start_time_str: str, duration_minutes: int) -> str:
    """Helper to add duration minutes to HH:MM time string."""
    t = datetime.strptime(start_time_str, "%H:%M")
    end_t = t + timedelta(minutes=duration_minutes)
    return end_t.strftime("%H:%M")


def create_appointment(
    data: dict[str, Any], db_path: Path = DB_PATH
) -> tuple[int | None, str | None]:
    """
    Creates an appointment with atomic validation:
    1. Working hours, working day, break, and blocked period validation.
    2. Overlap / double-booking conflict prevention.
    3. Insertion and audit log creation.
    """
    doctor_id = int(data["doctor_id"])
    patient_id = int(data["patient_id"])
    appt_date = data["appointment_date"]
    start_time = data["appointment_time"]
    duration = int(data.get("duration_minutes", 30))
    end_time = data.get("end_time") or calculate_end_time(start_time, duration)

    # Validate availability
    valid, err = validate_doctor_availability(
        doctor_id, appt_date, start_time, end_time, db_path
    )
    if not valid:
        return None, err

    # Check conflict
    conflict, c_err = check_appointment_conflict(
        doctor_id, appt_date, start_time, end_time, None, db_path
    )
    if conflict:
        return None, c_err

    status = data.get("status", "scheduled")
    query = """
        INSERT INTO appointments (
            patient_id, doctor_id, appointment_date, appointment_time, end_time,
            duration_minutes, status, predicted_noshow_prob, risk_category,
            reason_for_visit, sms_sent, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        patient_id,
        doctor_id,
        appt_date,
        start_time,
        end_time,
        duration,
        status,
        data.get("predicted_noshow_prob"),
        data.get("risk_category"),
        data.get("reason_for_visit"),
        int(data.get("sms_sent", 0)),
        data.get("notes"),
    )

    with get_db_connection(db_path) as conn:
        # Atomic double-booking prevention check inside write connection
        conn.execute("BEGIN IMMEDIATE")
        patient_conflict = conn.execute(
            """SELECT id, appointment_time FROM appointments
               WHERE patient_id = ? AND appointment_date = ?
                 AND status IN ('scheduled', 'confirmed')
                 AND appointment_time < ? AND end_time > ? LIMIT 1""",
            (patient_id, appt_date, end_time, start_time),
        ).fetchone()
        if patient_conflict:
            return (
                None,
                f"Patient already has an active appointment #{patient_conflict['id']} at {patient_conflict['appointment_time']}.",
            )
        conflict_row = conn.execute(
            """
            SELECT id, appointment_time, end_time FROM appointments
            WHERE doctor_id = ?
              AND appointment_date = ?
              AND status IN ('scheduled', 'confirmed')
              AND appointment_time < ?
              AND end_time > ?
            """,
            (doctor_id, appt_date, end_time, start_time),
        ).fetchone()
        if conflict_row:
            return (
                None,
                f"Conflict with active appointment #{conflict_row['id']} ({conflict_row['appointment_time']} - {conflict_row['end_time']})",
            )

        cursor = conn.execute(query, params)
        appt_id = cursor.lastrowid
        # Log to audit history
        conn.execute(
            """
            INSERT INTO appointment_status_history (appointment_id, old_status, new_status, reason)
            VALUES (?, NULL, ?, 'Initial booking')
            """,
            (appt_id, status),
        )
        conn.commit()
        return appt_id, None


def get_appointments(
    appointment_date: str | None = None,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    status: str | None = None,
    risk_category: str | None = None,
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    """Retrieve appointments with patient and doctor details joined."""
    query = """
        SELECT a.id, a.patient_id, a.doctor_id, a.appointment_date, a.appointment_time,
               a.end_time, a.duration_minutes, a.status, a.predicted_noshow_prob,
               a.risk_category, a.reason_for_visit, a.sms_sent, a.notes, a.created_at,
               (SELECT c.checked_in_at FROM appointment_checkins c WHERE c.appointment_id = a.id) AS checked_in_at,
               p.first_name AS patient_first_name, p.last_name AS patient_last_name,
               p.phone AS patient_phone, p.age AS patient_age, p.gender AS patient_gender,
               d.name AS doctor_name, d.specialization AS doctor_specialization,
               d.room_number AS doctor_room
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        WHERE 1=1
    """
    params: list[Any] = []
    if appointment_date:
        query += " AND a.appointment_date = ?"
        params.append(appointment_date)
    if doctor_id:
        query += " AND a.doctor_id = ?"
        params.append(doctor_id)
    if patient_id:
        query += " AND a.patient_id = ?"
        params.append(patient_id)
    if status and status != "All":
        query += " AND a.status = ?"
        params.append(status)
    if risk_category and risk_category != "All":
        query += " AND a.risk_category = ?"
        params.append(risk_category)

    query += " ORDER BY a.appointment_date ASC, a.appointment_time ASC"

    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def get_appointment_by_id(
    appointment_id: int, db_path: Path = DB_PATH
) -> dict[str, Any] | None:
    """Get complete appointment details by ID."""
    query = """
        SELECT a.*,
               (SELECT c.checked_in_at FROM appointment_checkins c WHERE c.appointment_id = a.id) AS checked_in_at,
               p.first_name AS patient_first_name, p.last_name AS patient_last_name,
               p.phone AS patient_phone, p.age AS patient_age, p.gender AS patient_gender,
               p.scholarship, p.hypertension, p.diabetes, p.alcoholism, p.disability,
               d.name AS doctor_name, d.specialization AS doctor_specialization,
               d.room_number AS doctor_room
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.id = ?
    """
    with get_db_connection(db_path) as conn:
        row = conn.execute(query, (appointment_id,)).fetchone()
        return dict(row) if row else None


def get_appointment_history(
    appointment_id: int | None = None, db_path: Path = DB_PATH
) -> list[dict[str, Any]]:
    """Retrieve appointment audit trail entries."""
    query = """
        SELECT h.id, h.appointment_id, h.old_status, h.new_status, h.changed_at, h.reason,
               a.appointment_date, a.appointment_time,
               p.first_name || ' ' || p.last_name AS patient_name,
               d.name AS doctor_name
        FROM appointment_status_history h
        JOIN appointments a ON h.appointment_id = a.id
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        WHERE 1=1
    """
    params: list[Any] = []
    if appointment_id is not None:
        query += " AND h.appointment_id = ?"
        params.append(int(appointment_id))
    query += " ORDER BY h.changed_at DESC, h.id DESC"

    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def mark_appointment_arrived(
    appointment_id: int,
    staff_user_id: int,
    db_path: Path = DB_PATH,
) -> tuple[str, str | None]:
    """Record one staff check-in without changing the appointment lifecycle status."""
    with get_db_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        appointment = conn.execute(
            "SELECT status FROM appointments WHERE id = ?", (appointment_id,)
        ).fetchone()
        if not appointment:
            return "not_found", None
        if appointment["status"] not in {"scheduled", "confirmed"}:
            return "ineligible", None
        existing = conn.execute(
            "SELECT checked_in_at FROM appointment_checkins WHERE appointment_id = ?",
            (appointment_id,),
        ).fetchone()
        if existing:
            return "already_checked_in", str(existing["checked_in_at"])
        conn.execute(
            "INSERT INTO appointment_checkins (appointment_id, checked_in_by) VALUES (?, ?)",
            (appointment_id, staff_user_id),
        )
        checked_in_at = conn.execute(
            "SELECT checked_in_at FROM appointment_checkins WHERE appointment_id = ?",
            (appointment_id,),
        ).fetchone()["checked_in_at"]
        conn.commit()
        return "checked_in", str(checked_in_at)


def update_appointment_status(
    appointment_id: int,
    new_status: str,
    reason: str | None = None,
    db_path: Path = DB_PATH,
) -> bool:
    """Updates appointment status and logs the transition in audit history."""
    with get_db_connection(db_path) as conn:
        curr = conn.execute(
            "SELECT status FROM appointments WHERE id = ?", (appointment_id,)
        ).fetchone()
        if not curr:
            return False
        old_status = curr["status"]

        conn.execute(
            "UPDATE appointments SET status = ? WHERE id = ?",
            (new_status, appointment_id),
        )
        conn.execute(
            """
            INSERT INTO appointment_status_history (appointment_id, old_status, new_status, reason)
            VALUES (?, ?, ?, ?)
            """,
            (
                appointment_id,
                old_status,
                new_status,
                reason or f"Changed from {old_status} to {new_status}",
            ),
        )
        conn.commit()
        return True


def update_appointment(
    appointment_id: int,
    data: dict[str, Any],
    db_path: Path = DB_PATH,
) -> tuple[bool, str | None]:
    """Updates appointment details with full availability, break, blocked-slot, and conflict validation."""
    existing = get_appointment_by_id(appointment_id, db_path=db_path)
    if not existing:
        return False, f"Appointment #{appointment_id} not found."

    doctor_id = int(data["doctor_id"])
    appt_date = data["appointment_date"]
    start_time = data["appointment_time"]
    duration = int(data.get("duration_minutes", 30))
    end_time = data.get("end_time") or calculate_end_time(start_time, duration)
    new_status = data.get("status", existing["status"])

    schedule_changed = (
        doctor_id != existing["doctor_id"]
        or appt_date != existing["appointment_date"]
        or start_time != existing["appointment_time"]
        or end_time != existing["end_time"]
    )

    status_reactivated = new_status in (
        "scheduled",
        "confirmed",
    ) and existing["status"] not in ("scheduled", "confirmed")

    if schedule_changed or status_reactivated:
        valid, err = validate_doctor_availability(
            doctor_id, appt_date, start_time, end_time, db_path
        )
        if not valid:
            return False, err

        conflict, c_err = check_appointment_conflict(
            doctor_id, appt_date, start_time, end_time, appointment_id, db_path
        )
        if conflict:
            return False, c_err

    query = """
        UPDATE appointments SET
            patient_id = ?, doctor_id = ?, appointment_date = ?, appointment_time = ?,
            end_time = ?, duration_minutes = ?, status = ?, predicted_noshow_prob = ?,
            risk_category = ?, reason_for_visit = ?, sms_sent = ?, notes = ?
        WHERE id = ?
    """
    params = (
        int(data["patient_id"]),
        doctor_id,
        appt_date,
        start_time,
        end_time,
        duration,
        new_status,
        data.get("predicted_noshow_prob", existing.get("predicted_noshow_prob")),
        data.get("risk_category", existing.get("risk_category")),
        data.get("reason_for_visit", existing.get("reason_for_visit")),
        int(data.get("sms_sent", existing.get("sms_sent", 0))),
        data.get("notes", existing.get("notes")),
        appointment_id,
    )
    with get_db_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if new_status in ("scheduled", "confirmed"):
            patient_conflict = conn.execute(
                """SELECT id, appointment_time FROM appointments
                   WHERE patient_id = ? AND appointment_date = ? AND id != ?
                     AND status IN ('scheduled', 'confirmed')
                     AND appointment_time < ? AND end_time > ? LIMIT 1""",
                (data["patient_id"], appt_date, appointment_id, end_time, start_time),
            ).fetchone()
            if patient_conflict:
                return False, f"Patient already has an active appointment #{patient_conflict['id']} at {patient_conflict['appointment_time']}."
        cursor = conn.execute(query, params)
        if cursor.rowcount > 0:
            reason = (
                f"Rescheduled to {appt_date} {start_time}-{end_time}"
                if schedule_changed
                else f"Appointment details updated ({existing['status']} -> {new_status})"
            )
            conn.execute(
                """
                INSERT INTO appointment_status_history (appointment_id, old_status, new_status, reason)
                VALUES (?, ?, ?, ?)
                """,
                (appointment_id, existing["status"], new_status, reason),
            )
        conn.commit()
        return cursor.rowcount > 0, None


def update_appointment_prediction_and_sms(
    appointment_id: int,
    predicted_noshow_prob: float | None = None,
    risk_category: str | None = None,
    sms_sent: int = 1,
    db_path: Path = DB_PATH,
) -> bool:
    """
    Updates AI prediction probability, risk category, and SMS delivery flag
    without polluting appointment_status_history with redundant status entries.
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE appointments SET
                predicted_noshow_prob = COALESCE(?, predicted_noshow_prob),
                risk_category = COALESCE(?, risk_category),
                sms_sent = ?
            WHERE id = ?
            """,
            (predicted_noshow_prob, risk_category, int(sms_sent), appointment_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def delete_appointment(appointment_id: int, db_path: Path = DB_PATH) -> bool:
    """Deletes an appointment."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM appointments WHERE id = ?", (appointment_id,)
        )
        conn.commit()
        return cursor.rowcount > 0


# ============================================================================
# WAITING LIST
# ============================================================================


def get_waiting_list(
    doctor_id: int | None = None,
    status: str = "waiting",
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    """Retrieve active waiting list entries."""
    query = """
        SELECT w.*,
               p.first_name AS patient_first_name, p.last_name AS patient_last_name,
               p.phone AS patient_phone, p.age AS patient_age, p.gender AS patient_gender,
               p.scholarship, p.hypertension, p.diabetes, p.alcoholism, p.disability,
               d.name AS doctor_name, d.specialization AS doctor_specialization
        FROM waiting_list w
        JOIN patients p ON w.patient_id = p.id
        LEFT JOIN doctors d ON w.doctor_id = d.id
        WHERE 1=1
    """
    params: list[Any] = []
    if status and status != "All":
        query += " AND w.status = ?"
        params.append(status)
    if doctor_id:
        query += " AND (w.doctor_id = ? OR w.doctor_id IS NULL)"
        params.append(doctor_id)

    query += " ORDER BY CASE w.priority WHEN 'urgent' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END, w.created_at ASC"

    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def create_waiting_entry(data: dict[str, Any], db_path: Path = DB_PATH) -> int:
    """Add a patient to the waiting list."""
    query = """
        INSERT INTO waiting_list (
            patient_id, doctor_id, preferred_specialization, preferred_date,
            preferred_time_of_day, priority, status, notes, source_appointment_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    doc_id = data.get("doctor_id") or data.get("preferred_doctor_id")
    params = (
        int(data["patient_id"]),
        int(doc_id) if doc_id else None,
        (data.get("preferred_specialization") or "").strip() or None,
        data.get("preferred_date") or None,
        data.get("preferred_time_of_day", "any"),
        data.get("priority", "normal"),
        data.get("status", "waiting"),
        data.get("notes") or None,
        int(data["source_appointment_id"]) if data.get("source_appointment_id") else None,
    )
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid


def update_waiting_status(
    waiting_id: int, new_status: str, db_path: Path = DB_PATH
) -> bool:
    """Update status of waiting list entry (e.g. matched, cancelled)."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE waiting_list SET status = ? WHERE id = ?", (new_status, waiting_id)
        )
        conn.commit()
        return cursor.rowcount > 0


def delete_waiting_entry(waiting_id: int, db_path: Path = DB_PATH) -> bool:
    """Delete a waiting list entry."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM waiting_list WHERE id = ?", (waiting_id,))
        conn.commit()
        return cursor.rowcount > 0


# ============================================================================
# REALISTIC SEED DATA GENERATOR
# ============================================================================


def _next_weekday_str(offset_days: int) -> str:
    """Return a YYYY-MM-DD date at least offset_days ahead that lands on Mon-Fri."""
    d = datetime.now().date() + timedelta(days=offset_days)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def _populate_seed_data(db_path: Path = DB_PATH) -> None:
    """Populate realistic clinic demonstration data anchored to today's date."""
    doctors = [
        {
            "name": "Dr. Sarah Jenkins",
            "specialization": "Cardiology",
            "phone": "+1-555-0101",
            "email": "s.jenkins@clinic.org",
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
            "start_time": "08:30",
            "end_time": "16:30",
            "break_start": "12:30",
            "break_end": "13:30",
            "slot_duration_minutes": 30,
            "current_delay_minutes": 10,
            "room_number": "204",
        },
        {
            "name": "Dr. Marcus Vance",
            "specialization": "General Practice",
            "phone": "+1-555-0102",
            "email": "m.vance@clinic.org",
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
            "start_time": "09:00",
            "end_time": "17:00",
            "break_start": "12:30",
            "break_end": "13:30",
            "slot_duration_minutes": 20,
            "current_delay_minutes": 5,
            "room_number": "101",
        },
        {
            "name": "Dr. Elena Rostova",
            "specialization": "Pediatrics",
            "phone": "+1-555-0103",
            "email": "e.rostova@clinic.org",
            "working_days": "Monday,Wednesday,Thursday,Friday",
            "start_time": "09:00",
            "end_time": "15:30",
            "break_start": "12:30",
            "break_end": "13:30",
            "slot_duration_minutes": 30,
            "current_delay_minutes": 0,
            "room_number": "310",
        },
        {
            "name": "Dr. Arthur Pendelton",
            "specialization": "Dermatology",
            "phone": "+1-555-0104",
            "email": "a.pendelton@clinic.org",
            "working_days": "Tuesday,Thursday,Friday",
            "start_time": "10:00",
            "end_time": "18:00",
            "break_start": "13:00",
            "break_end": "14:00",
            "slot_duration_minutes": 25,
            "current_delay_minutes": 15,
            "room_number": "405",
        },
    ]
    doc_ids = [create_doctor(doc, db_path) for doc in doctors]

    patients = [
        {
            "first_name": "James",
            "last_name": "Wilson",
            "gender": "M",
            "age": 64,
            "phone": "+1-555-1101",
            "email": "j.wilson@email.com",
            "scholarship": 0,
            "hypertension": 1,
            "diabetes": 1,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Requires cardiac monitoring.",
        },
        {
            "first_name": "Emily",
            "last_name": "Chen",
            "gender": "F",
            "age": 28,
            "phone": "+1-555-1102",
            "email": "emily.chen@techcorp.io",
            "scholarship": 0,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Routine wellness checkup.",
        },
        {
            "first_name": "Carlos",
            "last_name": "Mendez",
            "gender": "M",
            "age": 42,
            "phone": "+1-555-1103",
            "email": "c.mendez@trade.net",
            "scholarship": 1,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 1,
            "disability": 0,
            "sms_reminder": 0,
            "notes": "History of missed visits without SMS reminder.",
        },
        {
            "first_name": "Amina",
            "last_name": "Al-Mansoor",
            "gender": "F",
            "age": 55,
            "phone": "+1-555-1104",
            "email": "amina.mansoor@edu.org",
            "scholarship": 0,
            "hypertension": 1,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Follow-up blood pressure review.",
        },
        {
            "first_name": "Lucas",
            "last_name": "Gomez",
            "gender": "M",
            "age": 7,
            "phone": "+1-555-1105",
            "email": "mgomez_parent@family.com",
            "scholarship": 0,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Pediatric seasonal allergy consultation.",
        },
        {
            "first_name": "Sophia",
            "last_name": "Taylor",
            "gender": "F",
            "age": 73,
            "phone": "+1-555-1106",
            "email": "s.taylor@senior.net",
            "scholarship": 0,
            "hypertension": 1,
            "diabetes": 1,
            "alcoholism": 0,
            "disability": 1,
            "sms_reminder": 1,
            "notes": "Mobility assistance needed at reception.",
        },
        {
            "first_name": "Tariq",
            "last_name": "Nasser",
            "gender": "M",
            "age": 34,
            "phone": "+1-555-1107",
            "email": "t.nasser@cloudmail.com",
            "scholarship": 0,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Dermatology skin lesion inspection.",
        },
        {
            "first_name": "Grace",
            "last_name": "O'Connor",
            "gender": "F",
            "age": 19,
            "phone": "+1-555-1108",
            "email": "g.oconnor@college.edu",
            "scholarship": 1,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 0,
            "notes": "College student, morning preferences.",
        },
        {
            "first_name": "David",
            "last_name": "Kim",
            "gender": "M",
            "age": 50,
            "phone": "+1-555-1109",
            "email": "d.kim@studio.design",
            "scholarship": 0,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Annual physical.",
        },
        {
            "first_name": "Maria",
            "last_name": "Santos",
            "gender": "F",
            "age": 38,
            "phone": "+1-555-1110",
            "email": "m.santos@hospitality.com",
            "scholarship": 0,
            "hypertension": 0,
            "diabetes": 0,
            "alcoholism": 0,
            "disability": 0,
            "sms_reminder": 1,
            "notes": "Chronic migraine review.",
        },
    ]
    pat_ids = [create_patient(pat, db_path) for pat in patients]

    today_str = datetime.now().strftime("%Y-%m-%d")
    yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    next_wd_1 = _next_weekday_str(1)
    next_wd_2 = _next_weekday_str(4)

    # Unavailable / blocked periods for realistic scheduling demonstration
    create_blocked_slot(
        {
            "doctor_id": doc_ids[0],
            "blocked_date": next_wd_1,
            "start_time": "14:00",
            "end_time": "15:00",
            "reason": "Cardiology Case Review Board",
        },
        db_path=db_path,
    )
    create_blocked_slot(
        {
            "doctor_id": doc_ids[1],
            "blocked_date": next_wd_2,
            "start_time": "15:00",
            "end_time": "16:00",
            "reason": "Outpatient Clinic Rounds",
        },
        db_path=db_path,
    )

    appointments = [
        # Yesterday (completed & no-show)
        {
            "patient_id": pat_ids[0],
            "doctor_id": doc_ids[0],
            "appointment_date": yesterday_str,
            "appointment_time": "09:00",
            "end_time": "09:30",
            "duration_minutes": 30,
            "status": "completed",
            "predicted_noshow_prob": 0.14,
            "risk_category": "Low",
            "reason_for_visit": "Hypertension follow-up",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[2],
            "doctor_id": doc_ids[1],
            "appointment_date": yesterday_str,
            "appointment_time": "10:00",
            "end_time": "10:20",
            "duration_minutes": 20,
            "status": "no-show",
            "predicted_noshow_prob": 0.74,
            "risk_category": "High",
            "reason_for_visit": "General consultation",
            "sms_sent": 0,
        },
        {
            "patient_id": pat_ids[1],
            "doctor_id": doc_ids[1],
            "appointment_date": yesterday_str,
            "appointment_time": "10:30",
            "end_time": "10:50",
            "duration_minutes": 20,
            "status": "completed",
            "predicted_noshow_prob": 0.18,
            "risk_category": "Low",
            "reason_for_visit": "Wellness check",
            "sms_sent": 1,
        },
        # Today's appointments (active schedule)
        {
            "patient_id": pat_ids[3],
            "doctor_id": doc_ids[0],
            "appointment_date": today_str,
            "appointment_time": "09:00",
            "end_time": "09:30",
            "duration_minutes": 30,
            "status": "confirmed",
            "predicted_noshow_prob": 0.22,
            "risk_category": "Low",
            "reason_for_visit": "Cardiology screening",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[5],
            "doctor_id": doc_ids[0],
            "appointment_date": today_str,
            "appointment_time": "10:00",
            "end_time": "10:30",
            "duration_minutes": 30,
            "status": "scheduled",
            "predicted_noshow_prob": 0.38,
            "risk_category": "Medium",
            "reason_for_visit": "Cardiac medication review",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[4],
            "doctor_id": doc_ids[2],
            "appointment_date": today_str,
            "appointment_time": "09:30",
            "end_time": "10:00",
            "duration_minutes": 30,
            "status": "confirmed",
            "predicted_noshow_prob": 0.18,
            "risk_category": "Low",
            "reason_for_visit": "Pediatric checkup",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[6],
            "doctor_id": doc_ids[3],
            "appointment_date": today_str,
            "appointment_time": "10:30",
            "end_time": "10:55",
            "duration_minutes": 25,
            "status": "scheduled",
            "predicted_noshow_prob": 0.28,
            "risk_category": "Low",
            "reason_for_visit": "Eczema consultation",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[7],
            "doctor_id": doc_ids[1],
            "appointment_date": today_str,
            "appointment_time": "11:00",
            "end_time": "11:20",
            "duration_minutes": 20,
            "status": "scheduled",
            "predicted_noshow_prob": 0.68,
            "risk_category": "High",
            "reason_for_visit": "Fever and flu symptoms",
            "sms_sent": 0,
        },
        # Upcoming appointments (including an open cancelled slot for Backfill demo)
        {
            "patient_id": pat_ids[8],
            "doctor_id": doc_ids[1],
            "appointment_date": next_wd_1,
            "appointment_time": "09:30",
            "end_time": "09:50",
            "duration_minutes": 20,
            "status": "scheduled",
            "predicted_noshow_prob": 0.21,
            "risk_category": "Low",
            "reason_for_visit": "Annual checkup",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[9],
            "doctor_id": doc_ids[0],
            "appointment_date": next_wd_1,
            "appointment_time": "11:00",
            "end_time": "11:30",
            "duration_minutes": 30,
            "status": "scheduled",
            "predicted_noshow_prob": 0.45,
            "risk_category": "Medium",
            "reason_for_visit": "Migraine assessment",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[0],
            "doctor_id": doc_ids[2],
            "appointment_date": next_wd_1,
            "appointment_time": "10:00",
            "end_time": "10:30",
            "duration_minutes": 30,
            "status": "cancelled",
            "predicted_noshow_prob": 0.19,
            "risk_category": "Low",
            "reason_for_visit": "Follow-up slot cancelled by patient",
            "sms_sent": 1,
        },
        {
            "patient_id": pat_ids[2],
            "doctor_id": doc_ids[1],
            "appointment_date": next_wd_2,
            "appointment_time": "14:00",
            "end_time": "14:20",
            "duration_minutes": 20,
            "status": "scheduled",
            "predicted_noshow_prob": 0.72,
            "risk_category": "High",
            "reason_for_visit": "Re-scheduled consultation",
            "sms_sent": 0,
        },
    ]

    with get_db_connection(db_path) as conn:
        for appt in appointments:
            cursor = conn.execute(
                """
                INSERT INTO appointments (
                    patient_id, doctor_id, appointment_date, appointment_time, end_time,
                    duration_minutes, status, predicted_noshow_prob, risk_category,
                    reason_for_visit, sms_sent
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    appt["patient_id"],
                    appt["doctor_id"],
                    appt["appointment_date"],
                    appt["appointment_time"],
                    appt["end_time"],
                    appt["duration_minutes"],
                    appt["status"],
                    appt["predicted_noshow_prob"],
                    appt["risk_category"],
                    appt["reason_for_visit"],
                    appt["sms_sent"],
                ),
            )
            conn.execute(
                """
                INSERT INTO appointment_status_history (appointment_id, old_status, new_status, reason)
                VALUES (?, NULL, ?, 'Demo seed data')
                """,
                (cursor.lastrowid, appt["status"]),
            )
        conn.commit()

    waiting_entries = [
        {
            "patient_id": pat_ids[7],
            "doctor_id": doc_ids[0],
            "preferred_date": today_str,
            "preferred_time_of_day": "morning",
            "priority": "urgent",
            "status": "waiting",
            "notes": "Urgent consultation if any morning cancellation arises.",
        },
        {
            "patient_id": pat_ids[1],
            "doctor_id": doc_ids[3],
            "preferred_date": next_wd_1,
            "preferred_time_of_day": "afternoon",
            "priority": "normal",
            "status": "waiting",
            "notes": "Flexible afternoon slot.",
        },
        {
            "patient_id": pat_ids[4],
            "doctor_id": doc_ids[2],
            "preferred_date": next_wd_1,
            "preferred_time_of_day": "morning",
            "priority": "urgent",
            "status": "waiting",
            "notes": "Child follow-up (ideal match for cancelled Pediatrics morning slot).",
        },
    ]
    for w in waiting_entries:
        create_waiting_entry(w, db_path)

    seed_default_users_if_empty(db_path)


def seed_sample_data_if_empty(db_path: Path = DB_PATH) -> bool:
    """Seeds rich, realistic demonstration data if database is unpopulated."""
    init_db(db_path)

    with get_db_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) as c FROM patients").fetchone()["c"]
    if count > 0:
        seed_default_users_if_empty(db_path)
        _repair_seeded_demo_user_links(db_path)
        return False

    _populate_seed_data(db_path)
    return True


def seed_extended_demo_data_if_needed(
    db_path: Path = DB_PATH,
    patient_target: int = 60,
    appointment_target: int = 160,
) -> dict[str, int]:
    """Add a large, fictional, idempotent demo corpus without replacing clinic records."""
    init_db(db_path)
    demo_specialties = [
        "Family Medicine", "Neurology", "Orthopedics", "Dentistry",
        "Ophthalmology", "Endocrinology", "ENT", "Psychiatry",
    ]
    demo_doctors: list[dict[str, Any]] = []
    for index, specialty in enumerate(demo_specialties, start=1):
        email = f"demo.physician.{index:02d}@medioptima.example"
        with get_db_connection(db_path) as conn:
            exists = conn.execute("SELECT id FROM doctors WHERE email = ?", (email,)).fetchone()
        if exists:
            continue
        demo_doctors.append({
            "name": f"Dr. Sample {('Alder', 'Bennett', 'Carter', 'Dawson', 'Ellis', 'Farouk', 'Geller', 'Haddad')[index - 1]}",
            "specialization": specialty,
            "phone": f"+1-555-03{index:02d}",
            "email": email,
            "working_days": "Monday,Tuesday,Wednesday,Thursday,Friday",
            "start_time": "09:00",
            "end_time": "17:00",
            "break_start": "12:30",
            "break_end": "13:30",
            "slot_duration_minutes": 30,
            "current_delay_minutes": (index * 5) % 20,
            "room_number": f"D-{200 + index}",
        })
    for doctor in demo_doctors:
        create_doctor(doctor, db_path)

    first_names = [
        "Sample Alex", "Sample Blair", "Sample Casey", "Sample Devon", "Sample Eden",
        "Sample Finley", "Sample Gray", "Sample Harper", "Sample Indy", "Sample Jules",
        "Sample Kai", "Sample Lane", "Sample Morgan", "Sample Noor", "Sample Oakley",
        "Sample Parker", "Sample Quinn", "Sample Riley", "Sample Sage", "Sample Taylor",
    ]
    last_names = [
        "Demo", "Example", "Fiction", "Mock", "Placeholder", "Practice", "Preview",
        "Sample", "Training", "Workspace",
    ]
    with get_db_connection(db_path) as conn:
        existing_patients = conn.execute(
            "SELECT COUNT(*) AS n FROM patients WHERE email LIKE 'demo.patient.%@medioptima.example'"
        ).fetchone()["n"]
    new_patients = 0
    for index in range(int(existing_patients) + 1, max(int(existing_patients), patient_target) + 1):
        first = first_names[(index - 1) % len(first_names)]
        last = last_names[((index - 1) // len(first_names)) % len(last_names)]
        create_patient({
            "first_name": first,
            "last_name": f"{last} {index:03d}",
            "gender": ("F", "M", "Other")[index % 3],
            "age": 18 + ((index * 7) % 73),
            "phone": f"+1-555-{1200 + index:04d}",
            "email": f"demo.patient.{index:03d}@medioptima.example",
            "scholarship": int(index % 9 == 0),
            "hypertension": int(index % 5 == 0),
            "diabetes": int(index % 7 == 0),
            "alcoholism": 0,
            "disability": int(index % 13 == 0),
            "sms_reminder": 0,
            "preferred_language": "ar" if index % 2 else "en",
            "notes": "Synthetic demonstration profile. No real patient data.",
        }, db_path)
        new_patients += 1

    demo_doctor_rows = get_doctors(db_path=db_path)
    with get_db_connection(db_path) as conn:
        patient_ids = [
            int(row["id"]) for row in conn.execute(
                "SELECT id FROM patients WHERE email LIKE 'demo.patient.%@medioptima.example' ORDER BY email"
            ).fetchall()
        ]
        existing_demo_count = int(conn.execute(
            "SELECT COUNT(*) AS n FROM appointments WHERE reason_for_visit LIKE 'Synthetic demo visit #%'"
        ).fetchone()["n"])
        all_appointments = conn.execute(
            "SELECT doctor_id, appointment_date, appointment_time, end_time FROM appointments"
        ).fetchall()
        all_blocked = conn.execute(
            "SELECT doctor_id, blocked_date, start_time, end_time FROM doctor_blocked_slots"
        ).fetchall()
    occupied: dict[tuple[int, str], list[tuple[int, int]]] = {}
    for row in all_appointments:
        key = (int(row["doctor_id"]), str(row["appointment_date"]))
        occupied.setdefault(key, []).append((
            _time_to_minutes(str(row["appointment_time"])),
            _time_to_minutes(str(row["end_time"])),
        ))
    blocked: dict[tuple[int, str], list[tuple[int, int]]] = {}
    for row in all_blocked:
        key = (int(row["doctor_id"]), str(row["blocked_date"]))
        blocked.setdefault(key, []).append((
            _time_to_minutes(str(row["start_time"])),
            _time_to_minutes(str(row["end_time"])),
        ))

    inserted = 0
    sequence = existing_demo_count
    today = datetime.now().date()
    for offset in range(-21, 91):
        visit_day = today + timedelta(days=offset)
        day_name = visit_day.strftime("%A")
        visit_date = visit_day.strftime("%Y-%m-%d")
        for doctor in demo_doctor_rows:
            if day_name not in str(doctor["working_days"]).split(","):
                continue
            start = _time_to_minutes(str(doctor["start_time"]))
            finish = _time_to_minutes(str(doctor["end_time"]))
            break_start = _time_to_minutes(str(doctor["break_start"]))
            break_end = _time_to_minutes(str(doctor["break_end"]))
            duration = int(doctor["slot_duration_minutes"])
            key = (int(doctor["id"]), visit_date)
            cursor = start
            daily_added = 0
            while cursor + duration <= finish and daily_added < 1 and inserted + existing_demo_count < appointment_target:
                end = cursor + duration
                if cursor >= break_start and cursor < break_end:
                    cursor = break_end
                    continue
                taken = occupied.get(key, []) + blocked.get(key, [])
                if not any(cursor < occupied_end and end > occupied_start for occupied_start, occupied_end in taken):
                    sequence += 1
                    patient_id = patient_ids[(sequence - 1) % len(patient_ids)]
                    probability = ((sequence * 29) % 71 + 12) / 100
                    risk = "High" if probability >= 0.65 else "Medium" if probability >= 0.35 else "Low"
                    if offset < 0:
                        status = "no-show" if sequence % 6 == 0 else "completed"
                    else:
                        status = "confirmed" if sequence % 4 == 0 else "scheduled"
                    if offset > 3 and sequence % 29 == 0:
                        status = "cancelled"
                    start_label = f"{cursor // 60:02d}:{cursor % 60:02d}"
                    end_label = f"{end // 60:02d}:{end % 60:02d}"
                    with get_db_connection(db_path) as conn:
                        cur = conn.execute(
                            """INSERT INTO appointments (
                                patient_id, doctor_id, appointment_date, appointment_time, end_time,
                                duration_minutes, status, predicted_noshow_prob, risk_category,
                                reason_for_visit, sms_sent, notes
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                            (patient_id, int(doctor["id"]), visit_date, start_label, end_label,
                             duration, status, probability, risk,
                             f"Synthetic demo visit #{sequence:04d}",
                             "Fictional appointment for interface demonstration."),
                        )
                        conn.execute(
                            """INSERT INTO appointment_status_history
                               (appointment_id, old_status, new_status, reason)
                               VALUES (?, NULL, ?, 'Synthetic demo seed')""",
                            (cur.lastrowid, status),
                        )
                        conn.commit()
                    occupied.setdefault(key, []).append((cursor, end))
                    inserted += 1
                    daily_added += 1
                cursor = end + 10
            if inserted + existing_demo_count >= appointment_target:
                break
        if inserted + existing_demo_count >= appointment_target:
            break
    return {
        "doctors_added": len(demo_doctors),
        "patients_added": new_patients,
        "appointments_added": inserted,
    }


def _time_to_minutes(value: str) -> int:
    hour, minute = value.split(":", 1)
    return int(hour) * 60 + int(minute)


def _repair_seeded_demo_user_links(db_path: Path = DB_PATH) -> None:
    """Repair only recognizable legacy seed accounts whose profile links are null."""
    doctors = get_doctors(db_path=db_path)
    patients = get_patients(db_path=db_path)
    if not doctors or not patients:
        return
    links = (
        ("dr.sarah", "doctor", "s.jenkins@medioptima.io", "doctor_id", doctors[0]["id"]),
        ("dr.marcus", "doctor", "m.vance@medioptima.io", "doctor_id", doctors[1]["id"] if len(doctors) > 1 else None),
        ("patient", "patient", "m.santos@hospitality.com", "patient_id", patients[0]["id"]),
    )
    with get_db_connection(db_path) as conn:
        for username, role, email, column, profile_id in links:
            if profile_id is None:
                continue
            if column == "doctor_id":
                conn.execute(
                    "UPDATE users SET doctor_id = ? WHERE username = ? AND role = ? AND email = ? AND doctor_id IS NULL",
                    (int(profile_id), username, role, email),
                )
            else:
                conn.execute(
                    "UPDATE users SET patient_id = ? WHERE username = ? AND role = ? AND email = ? AND patient_id IS NULL",
                    (int(profile_id), username, role, email),
                )
        conn.commit()


def reset_demo_data(db_path: Path = DB_PATH) -> bool:
    """Clears all records and re-seeds demonstration data anchored to today's date."""
    init_db(db_path)
    with get_db_connection(db_path) as conn:
        conn.execute("DELETE FROM appointment_status_history")
        conn.execute("DELETE FROM appointments")
        conn.execute("DELETE FROM waiting_list")
        conn.execute("DELETE FROM doctor_blocked_slots")
        conn.execute("DELETE FROM doctors")
        conn.execute("DELETE FROM patients")
        conn.execute("DELETE FROM users")
        conn.execute("DELETE FROM audit_logs")
        conn.commit()
    _populate_seed_data(db_path)
    return True


# ============================================================================
# AUTHENTICATION, RBAC & AUDIT LOGGING
# ============================================================================


def hash_password(password: str, salt: str | None = None) -> str:
    """Hashes a password with PBKDF2-HMAC-SHA256 and a cryptographically secure salt."""
    if not salt:
        salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000
    )
    return f"{salt}${key.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies a plain password against the stored salt$hash string."""
    try:
        salt, key_hex = stored_hash.split("$", 1)
        expected_key = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000
        )
        return secrets.compare_digest(expected_key.hex(), key_hex)
    except (ValueError, TypeError, AttributeError):
        return False


def create_user(
    username: str,
    password: str,
    full_name: str,
    role: str,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    email: str | None = None,
    phone: str | None = None,
    db_path: Path = DB_PATH,
) -> tuple[bool, str | None, int | None]:
    """Creates a new user record with a secure PBKDF2 hashed password."""
    clean_username = username.strip().lower()
    if len(clean_username) < 3:
        return False, "Username must be at least 3 characters.", None
    if len(password) < 4:
        return False, "Password must be at least 4 characters.", None
    if role not in ("admin", "doctor", "receptionist", "patient"):
        return False, f"Invalid role: {role}", None

    pw_hash = hash_password(password)

    try:
        with get_db_connection(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role, doctor_id, patient_id, email, phone, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    clean_username,
                    pw_hash,
                    full_name.strip(),
                    role,
                    doctor_id,
                    patient_id,
                    email,
                    phone,
                ),
            )
            conn.commit()
            return True, None, cur.lastrowid
    except sqlite3.IntegrityError:
        return False, f"Username '{clean_username}' already exists.", None
    except sqlite3.Error as e:
        return False, str(e), None


def authenticate_user(
    username: str, password: str, db_path: Path = DB_PATH
) -> dict[str, Any] | None:
    """Authenticates username/password and returns user profile dict if valid, else None."""
    clean_username = username.strip().lower()
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, username, password_hash, full_name, role, doctor_id, patient_id, email, phone, is_active, created_at
            FROM users
            WHERE username = ? AND is_active = 1
            """,
            (clean_username,),
        ).fetchone()
        if not row:
            return None
        user = dict(row)
        if verify_password(password, user["password_hash"]):
            del user["password_hash"]
            return user
        return None


def get_users(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Lists all user accounts excluding password hashes."""
    with get_db_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, username, full_name, role, doctor_id, patient_id, email, phone, is_active, created_at
            FROM users
            ORDER BY id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_user_by_id(user_id: int, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    """Fetches user account by ID without password hash."""
    with get_db_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, username, full_name, role, doctor_id, patient_id, email, phone, is_active, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def log_audit(
    username: str,
    action: str,
    details: str,
    user_id: int | None = None,
    ip_address: str = "127.0.0.1",
    db_path: Path = DB_PATH,
) -> bool:
    """Logs an operational action to the system-wide audit trail."""
    try:
        with get_db_connection(db_path) as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (user_id, username, action, details, ip_address)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, username, action, details, ip_address),
            )
            conn.commit()
            return True
    except sqlite3.Error:
        return False


def get_audit_logs(
    limit: int = 100,
    action_filter: str | None = None,
    search_term: str | None = None,
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    """Retrieves recent system-wide audit trail entries with optional filtering."""
    query = """
        SELECT id, user_id, username, action, details, ip_address, created_at
        FROM audit_logs
        WHERE 1=1
    """
    params: list[Any] = []
    if action_filter and action_filter != "ALL":
        query += " AND action = ?"
        params.append(action_filter)
    if search_term and search_term.strip():
        like = f"%{search_term.strip()}%"
        query += " AND (username LIKE ? OR action LIKE ? OR details LIKE ?)"
        params.extend([like, like, like])
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with get_db_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def update_user_account(
    user_id: int,
    role: str | None = None,
    is_active: bool | None = None,
    full_name: str | None = None,
    doctor_id: int | None = -1,
    patient_id: int | None = -1,
    db_path: Path = DB_PATH,
) -> tuple[bool, str | None]:
    """Updates an existing user's RBAC role, activation state, profile name, or links."""
    if role is not None and role not in ("admin", "doctor", "receptionist", "patient"):
        return False, f"Invalid role: {role}"

    active_val = (1 if is_active else 0) if is_active is not None else None
    name_val = (
        full_name.strip() if full_name is not None and full_name.strip() else None
    )
    set_doc = 1 if doctor_id != -1 else 0
    doc_val = doctor_id if set_doc else None
    set_pat = 1 if patient_id != -1 else 0
    pat_val = patient_id if set_pat else None

    if (
        all(v is None for v in (role, active_val, name_val))
        and not set_doc
        and not set_pat
    ):
        return True, None

    try:
        with get_db_connection(db_path) as conn:
            cur = conn.execute(
                """
                UPDATE users
                SET role = COALESCE(?, role),
                    is_active = COALESCE(?, is_active),
                    full_name = COALESCE(?, full_name),
                    doctor_id = CASE WHEN ? = 1 THEN ? ELSE doctor_id END,
                    patient_id = CASE WHEN ? = 1 THEN ? ELSE patient_id END
                WHERE id = ?
                """,
                (
                    role,
                    active_val,
                    name_val,
                    set_doc,
                    doc_val,
                    set_pat,
                    pat_val,
                    user_id,
                ),
            )
            conn.commit()
            if cur.rowcount == 0:
                return False, "User not found."
            return True, None
    except sqlite3.Error as e:
        return False, str(e)


def reset_user_password(
    user_id: int, new_password: str, db_path: Path = DB_PATH
) -> tuple[bool, str | None]:
    """Resets a user's password hash using PBKDF2-HMAC-SHA256."""
    if len(new_password) < 4:
        return False, "Password must be at least 4 characters."
    pw_hash = hash_password(new_password)
    try:
        with get_db_connection(db_path) as conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (pw_hash, user_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return False, "User not found."
            return True, None
    except sqlite3.Error as e:
        return False, str(e)


def delete_user_account(
    user_id: int, db_path: Path = DB_PATH
) -> tuple[bool, str | None]:
    """Deletes a user account by ID."""
    try:
        with get_db_connection(db_path) as conn:
            cur = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
            if cur.rowcount == 0:
                return False, "User not found."
            return True, None
    except sqlite3.Error as e:
        return False, str(e)


DEFAULT_CLINIC_SETTINGS: dict[str, str] = {
    "clinic_name": "MediOptima Medical Center",
    "clinic_name_ar": "مركز MediOptima الطبي الذكي",
    "clinic_tagline": "AI-Driven Zero-Conflict Medical Appointment & Queue Platform",
    "clinic_tagline_ar": "منظومة سحابية ذكية لإدارة المواعيد الطبية وتقليل الغياب بالذكاء الاصطناعي",
    "clinic_phone": "+1-555-0100",
    "clinic_address": "1200 Medical Innovation Blvd, Suite 400",
    "currency": "USD",
    "consultation_fee": "85",
    "patient_cancellation_hours": "24",
    "invoice_number_prefix": "MO",
    "high_risk_threshold": "0.60",
    "auto_sms_enabled": "0",
    "seo_keywords": "medical appointment optimization, AI no-show prediction, clinic scheduling, حجز مواعيد طبية, ذكاء اصطناعي للعيادات",
}


def get_clinic_settings(db_path: Path = DB_PATH) -> dict[str, str]:
    """Retrieves clinic governance & SEO policy settings merged with defaults."""
    settings = dict(DEFAULT_CLINIC_SETTINGS)
    try:
        with get_db_connection(db_path) as conn:
            rows = conn.execute("SELECT key, value FROM clinic_settings").fetchall()
            for r in rows:
                settings[str(r["key"])] = str(r["value"])
    except sqlite3.Error:
        pass
    return settings


def update_clinic_settings(
    updates: dict[str, str], db_path: Path = DB_PATH
) -> tuple[bool, str | None]:
    """Upserts clinic governance & SEO policy settings."""
    try:
        with get_db_connection(db_path) as conn:
            for k, v in updates.items():
                conn.execute(
                    """
                    INSERT INTO clinic_settings (key, value, updated_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (str(k).strip(), str(v).strip()),
                )
            conn.commit()
            return True, None
    except sqlite3.Error as e:
        return False, str(e)


def seed_default_users_if_empty(db_path: Path = DB_PATH) -> None:
    """Seeds baseline RBAC accounts for demo and operational testing."""
    with get_db_connection(db_path) as conn:
        cnt = conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
        if cnt > 0:
            return

    # Fetch reference doctors & patients for role linking
    docs = get_doctors(db_path=db_path)
    pats = get_patients(db_path=db_path)

    doc_sarah_id = docs[0]["id"] if docs else None
    doc_marcus_id = docs[1]["id"] if len(docs) > 1 else None
    pat_maria_id = pats[0]["id"] if pats else None

    # Default demo users
    demo_accounts = [
        (
            "admin",
            "admin123",
            "Dr. Alexander Wright (Medical Director)",
            "admin",
            None,
            None,
            "director@medioptima.io",
            "+1-555-0100",
        ),
        (
            "dr.sarah",
            "doctor123",
            "Dr. Sarah Jenkins",
            "doctor",
            doc_sarah_id,
            None,
            "s.jenkins@medioptima.io",
            "+1-555-0101",
        ),
        (
            "dr.marcus",
            "doctor123",
            "Dr. Marcus Vance",
            "doctor",
            doc_marcus_id,
            None,
            "m.vance@medioptima.io",
            "+1-555-0102",
        ),
        (
            "receptionist",
            "recep123",
            "Layla Al-Amiri (Front Desk Lead)",
            "receptionist",
            None,
            None,
            "frontdesk@medioptima.io",
            "+1-555-0103",
        ),
        (
            "patient",
            "patient123",
            "Maria Santos",
            "patient",
            None,
            pat_maria_id,
            "m.santos@hospitality.com",
            "+1-555-1110",
        ),
    ]

    for un, pw, fn, rl, d_id, p_id, em, ph in demo_accounts:
        create_user(un, pw, fn, rl, d_id, p_id, em, ph, db_path=db_path)

    log_audit(
        "system",
        "SYSTEM_INIT",
        "Default demo RBAC accounts and security keys seeded.",
        db_path=db_path,
    )
