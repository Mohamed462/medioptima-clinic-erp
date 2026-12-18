"""
MediOptima AI — Pure HTML5/CSS3 + Starlette ASGI Web Application Server
Replaces Streamlit completely with server-rendered crawler-grade SEO HTML,
cookie-signed PBKDF2 authentication, strict RBAC, and JSON REST endpoints
powered by the clinic database, HistGradientBoosting AI model, queuing theory,
and constraint-aware slot optimization engines.
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    Response,
    StreamingResponse,
)
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from database.billing import (
    DuplicateInvoiceNumberError,
    add_payment,
    cash_collection_summary,
    create_invoice,
    get_invoice,
    list_invoices,
    reverse_payment,
    void_invoice,
)
from database.db import (
    DB_PATH,
    authenticate_user,
    calculate_end_time,
    create_appointment,
    create_blocked_slot,
    create_doctor,
    create_patient,
    create_user,
    create_waiting_entry,
    delete_appointment,
    delete_blocked_slot,
    delete_doctor,
    delete_patient,
    delete_user_account,
    delete_waiting_entry,
    find_patient_duplicate_candidates,
    get_appointment_by_id,
    get_appointment_history,
    get_appointments,
    get_audit_logs,
    get_blocked_slots,
    get_clinic_settings,
    get_doctor_by_id,
    get_doctors,
    get_patient_by_id,
    get_patients,
    get_user_by_id,
    get_users,
    get_waiting_list,
    has_active_appointments_for_doctor,
    has_active_appointments_for_patient,
    init_db,
    log_audit,
    mark_appointment_arrived,
    reset_demo_data,
    reset_user_password,
    seed_default_users_if_empty,
    seed_extended_demo_data_if_needed,
    seed_sample_data_if_empty,
    update_appointment,
    update_appointment_prediction_and_sms,
    update_appointment_status,
    update_clinic_settings,
    update_doctor,
    update_patient,
    update_user_account,
    update_waiting_status,
)
from modules.no_show_prediction import (
    ModelUnavailableError,
    load_model_and_metadata,
    predict_noshow,
)
from modules.slot_optimizer import (
    find_backfill_candidates_for_slot,
    get_candidate_slots_for_day,
    get_open_cancelled_slots,
    rank_slots,
)
from modules.waiting_time import calculate_waiting_time
from utils.i18n import (
    format_currency,
    t_audit_action,
    t_day,
    t_days,
    t_db_error,
    t_gender,
    t_plural_ar,
    t_priority,
    t_risk,
    t_role,
    t_spec,
    t_status,
    t_tod,
    tr,
)
from utils.ui_components import build_ics_invite, build_printable_pass_html

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(BASE_DIR / "templates"))

ROLE_ROUTES: dict[str, list[str]] = {
    "admin": [
        "dashboard",
        "patients",
        "doctors",
        "appointments",
        "prediction",
        "waiting",
        "optimizer",
        "admin_audit",
        "erp",
        "invoices",
    ],
    "doctor": [
        "dashboard",
        "appointments",
        "patients",
        "prediction",
        "waiting",
        "erp",
    ],
    "receptionist": [
        "dashboard",
        "appointments",
        "patients",
        "waiting",
        "optimizer",
        "erp",
        "invoices",
    ],
    "patient": [
        "patient_portal",
    ],
}

def _demo_mode_enabled() -> bool:
    configured = os.environ.get("MEDIOPTIMA_DEMO_MODE")
    if configured is not None:
        return configured.lower() in ("1", "true", "yes")
    return os.environ.get("PRODUCTION", "").lower() not in ("1", "true", "yes")


def _get_session_secret() -> str:
    env_secret = os.environ.get("MEDIOPTIMA_SESSION_SECRET")
    if env_secret:
        if len(env_secret) < 32:
            raise RuntimeError("MEDIOPTIMA_SESSION_SECRET must be at least 32 characters.")
        return env_secret
    if os.environ.get("PRODUCTION", "").lower() in ("1", "true", "yes"):
        raise RuntimeError("MEDIOPTIMA_SESSION_SECRET is required in production.")
    secret_file = BASE_DIR / "data" / ".session_secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored
    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    return generated


def _resolve_lang(request: Request) -> str:
    qp = request.query_params.get("lang")
    if qp in ("ar", "en"):
        request.session["lang"] = qp
        return qp
    sess_lang = request.session.get("lang")
    if sess_lang in ("ar", "en"):
        return sess_lang
    return "ar"


def _text_limit_errors(body: dict[str, Any], limits: dict[str, int]) -> dict[str, str]:
    errors: dict[str, str] = {}
    for field, limit in limits.items():
        value = body.get(field)
        if value is not None and len(str(value)) > limit:
            errors[field] = "too_long"
    return errors


def _email_error(body: dict[str, Any]) -> str | None:
    email = str(body.get("email") or "").strip()
    if not email:
        return None
    return None if re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) else "invalid_email"


def _field_validation_response(fields: dict[str, str], lang: str) -> JSONResponse:
    return JSONResponse(
        {
            "ok": False,
            "error": tr("Check the highlighted fields and try again.", "راجع الحقول المحددة وحاول مرة أخرى.", lang),
            "error_code": "VALIDATION_ERROR",
            "field_errors": fields,
        },
        status_code=400,
    )


def _validate_patient_fields(body: dict[str, Any], *, creating: bool) -> dict[str, str]:
    errors = _text_limit_errors(
        body,
        {
            "first_name": 80, "last_name": 80, "phone": 30, "email": 120,
            "notes": 1000, "date_of_birth": 10, "address": 250,
            "emergency_contact_name": 120, "emergency_contact_phone": 30,
        },
    )
    for field in (("first_name", "last_name", "phone") if creating else ("first_name", "phone")):
        if not str(body.get(field) or "").strip():
            errors[field] = "required"
    email_error = _email_error(body)
    if email_error:
        errors["email"] = email_error
    if str(body.get("gender") or "F").upper() not in {"F", "M", "OTHER"}:
        errors["gender"] = "invalid_choice"
    age_value = body.get("age", 35)
    try:
        if isinstance(age_value, bool) or int(age_value) != float(age_value) or not 0 <= int(age_value) <= 125:
            errors["age"] = "out_of_range"
    except (TypeError, ValueError, OverflowError):
        errors["age"] = "invalid_number"
    language = str(body.get("preferred_language") or "ar")
    if language not in {"ar", "en"}:
        errors["preferred_language"] = "invalid_choice"
    dob = str(body.get("date_of_birth") or "").strip()
    if dob:
        try:
            date.fromisoformat(dob)
        except ValueError:
            errors["date_of_birth"] = "invalid_date"
    return errors


def _validate_doctor_fields(body: dict[str, Any]) -> dict[str, str]:
    errors = _text_limit_errors(
        body,
        {"name": 120, "specialization": 100, "phone": 30, "email": 120, "room_number": 30, "working_days": 120},
    )
    for field in ("name", "phone"):
        if not str(body.get(field) or "").strip():
            errors[field] = "required"
    if "specialization" in body and not str(body.get("specialization") or "").strip():
        errors["specialization"] = "required"
    email_error = _email_error(body)
    if email_error:
        errors["email"] = email_error
    raw_days = str(body.get("working_days") or "Monday,Tuesday,Wednesday,Thursday,Friday")
    days = [day.strip() for day in raw_days.split(",") if day.strip()]
    valid_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}
    if not days or not set(days).issubset(valid_days) or len(days) != len(set(days)):
        errors["working_days"] = "invalid_choice"
    for field, minimum, maximum in (("slot_duration_minutes", 10, 120), ("current_delay_minutes", 0, 180)):
        if body.get(field) in (None, ""):
            continue
        try:
            if isinstance(body[field], bool) or not minimum <= int(body[field]) <= maximum or int(body[field]) != float(body[field]):
                errors[field] = "out_of_range"
        except (TypeError, ValueError, OverflowError):
            errors[field] = "invalid_number"
    return errors


def _current_user(request: Request) -> dict[str, Any] | None:
    uid = request.session.get("user_id")
    if not uid:
        return None
    user = get_user_by_id(int(uid))
    if not user or not user.get("is_active"):
        request.session.clear()
        return None
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    return safe_user


def _allowed_routes_for(role: str | None) -> list[str]:
    return ROLE_ROUTES.get((role or "").lower(), ["patient_portal"])


def _require_roles(
    request: Request, allowed_roles: set[str]
) -> tuple[dict[str, Any] | None, JSONResponse | None]:
    user = _current_user(request)
    lang = _resolve_lang(request)
    if not user:
        return None, JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Authentication required.", "يرجى تسجيل الدخول أولاً.", lang
                ),
            },
            status_code=401,
        )
    if user["role"] not in allowed_roles:
        return None, JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Insufficient role permissions.",
                    "ليس لديك صلاحية لهذا الإجراء.",
                    lang,
                ),
            },
            status_code=403,
        )
    # A role without its clinic record is not a valid patient/physician identity.
    # Treating a missing link as "no filter" can expose clinic-wide data.
    if user["role"] == "patient" and not user.get("patient_id"):
        return None, JSONResponse(
            {"ok": False, "error": tr(
                "This patient account is not linked to a clinic record.",
                "حساب المريض غير مربوط بملف مريض في العيادة.", lang
            )}, status_code=403
        )
    if user["role"] == "doctor" and not user.get("doctor_id"):
        return None, JSONResponse(
            {"ok": False, "error": tr(
                "This physician account is not linked to a clinic profile.",
                "حساب الطبيب غير مربوط بملف طبيب في العيادة.", lang
            )}, status_code=403
        )
    return user, None


def _doctor_can_access_patient(user: dict[str, Any], patient_id: int) -> bool:
    """Limit physician access to patients with an appointment on their track."""
    if user.get("role") != "doctor":
        return True
    doctor_id = int(user.get("doctor_id") or 0)
    return bool(doctor_id and get_appointments(doctor_id=doctor_id, patient_id=patient_id))


def _doctor_can_access_appointment(user: dict[str, Any], appointment: dict[str, Any]) -> bool:
    return user.get("role") != "doctor" or int(appointment.get("doctor_id") or 0) == int(user.get("doctor_id") or 0)


async def _read_json(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
        return data if isinstance(data, dict) else {}
    except (ValueError, TypeError):
        return {}


def _csv_response(rows: list[dict[str, Any]], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    payload = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return StreamingResponse(
        iter([payload]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _minutes_between(t1: str, t2: str) -> int:
    dt1 = datetime.strptime(t1, "%H:%M")
    dt2 = datetime.strptime(t2, "%H:%M")
    return max(0, int((dt2 - dt1).total_seconds() // 60))


_RATE_LIMIT_STORE: dict[str, list[float]] = {}


def _check_rate_limit(
    client_ip: str,
    route_key: str,
    max_requests: int = 40,
    window_seconds: float = 60.0,
) -> bool:
    """Sliding-window in-memory IP rate limiter. Returns True if request is allowed."""
    now = datetime.now().timestamp()
    cutoff = now - window_seconds
    bucket_key = f"{client_ip}:{route_key}"
    timestamps = [ts for ts in _RATE_LIMIT_STORE.get(bucket_key, []) if ts > cutoff]
    if len(timestamps) >= max_requests:
        _RATE_LIMIT_STORE[bucket_key] = timestamps
        return False
    timestamps.append(now)
    _RATE_LIMIT_STORE[bucket_key] = timestamps
    return True


@asynccontextmanager
async def lifespan(_app: Starlette):
    init_db()
    if _demo_mode_enabled():
        seed_sample_data_if_empty()
        seed_default_users_if_empty()
        seed_extended_demo_data_if_needed()
    load_model_and_metadata()
    yield


# ---------------------------------------------------------------------------
# SSR Pages & Crawler SEO Routes
# ---------------------------------------------------------------------------


async def page_index(request: Request) -> HTMLResponse:
    lang = _resolve_lang(request)
    is_ar = lang == "ar"
    settings = get_clinic_settings()
    doctors = get_doctors()
    _, model_meta = load_model_and_metadata()

    clinic_name = settings.get(
        "clinic_name_ar" if is_ar else "clinic_name", "MediOptima AI"
    )
    tagline = settings.get("clinic_tagline_ar" if is_ar else "clinic_tagline", "")
    description = tr(
        f"{clinic_name} — AI-Driven Medical Appointment Optimization, HistGradientBoosting No-Show Prediction, Queuing Wait-Time Analytics, and Zero-Conflict Scheduling.",
        f"{clinic_name} — {tagline}. نظام سحابي ذكي لحجز وتنسيق المواعيد الطبية والتنبؤ بالغياب وتقليل فترات الانتظار.",
        lang,
    )
    base_url = str(request.base_url).rstrip("/")
    canonical = f"{base_url}/?lang={lang}"

    physician_ld = [
        {
            "@type": "Physician",
            "name": d["name"],
            "medicalSpecialty": d["specialization"],
        }
        for d in doctors
    ]
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "MedicalClinic",
                    "name": clinic_name,
                    "description": description,
                    "url": canonical,
                    "telephone": settings.get("clinic_phone", "+1-555-0100"),
                    "address": {
                        "@type": "PostalAddress",
                        "streetAddress": settings.get("clinic_address", ""),
                    },
                    "availableService": sorted({d["specialization"] for d in doctors}),
                    "employee": physician_ld,
                },
                {
                    "@type": "SoftwareApplication",
                    "name": "MediOptima AI",
                    "applicationCategory": "MedicalApplication",
                    "operatingSystem": "Web",
                    "inLanguage": ["ar", "en"],
                    "description": description,
                },
            ],
        },
        ensure_ascii=False,
    )

    public_docs_view = [
        {
            "name": d["name"],
            "specialty": t_spec(d["specialization"], lang),
            "days": t_days(d["working_days"], lang),
            "hours": f"{d['start_time']} - {d['end_time']}",
            "room": d.get("room_number") or "—",
        }
        for d in doctors
    ]

    return TEMPLATES.TemplateResponse(
        request,
        "index.html",
        {
            "lang": lang,
            "dir": "rtl" if is_ar else "ltr",
            "title": tr(
                f"{clinic_name} | AI Medical Appointment Optimization SaaS",
                f"{clinic_name} | منظومة تحسين المواعيد الطبية بالذكاء الاصطناعي",
                lang,
            ),
            "description": description,
            "keywords": settings.get("seo_keywords", ""),
            "canonical_url": canonical,
            "og_image": f"{base_url}/static/og-banner.jpg",
            "og_locale": "ar_SA" if is_ar else "en_US",
            "json_ld": json_ld,
            "clinic_name": clinic_name,
            "tagline": tagline,
            "settings": settings,
            "public_doctors": public_docs_view,
            "model_accuracy": (
                f"{(model_meta['test_metrics']['balanced_accuracy'] * 100):.1f}%"
                if model_meta and model_meta.get("test_metrics", {}).get("balanced_accuracy") is not None
                else "—"
            ),
            "model_auc": (
                f"{model_meta['test_metrics']['roc_auc']:.3f}"
                if model_meta and model_meta.get("test_metrics", {}).get("roc_auc") is not None
                else "—"
            ),
        },
    )


async def root_robots(request: Request) -> Response:
    base_url = str(request.base_url).rstrip("/")
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Allow: /?lang=ar\n"
        "Allow: /?lang=en\n\n"
        f"Sitemap: {base_url}/sitemap.xml\n"
    )
    return Response(body, media_type="text/plain; charset=utf-8")


async def root_sitemap(_request: Request) -> FileResponse:
    return FileResponse(
        BASE_DIR / "static" / "sitemap.xml", media_type="application/xml"
    )


# ---------------------------------------------------------------------------
# Bootstrap & Auth Endpoints
# ---------------------------------------------------------------------------


async def api_bootstrap(request: Request) -> JSONResponse:
    lang = _resolve_lang(request)
    settings = get_clinic_settings()
    user = _current_user(request)
    doctors = get_doctors()
    _, model_meta = load_model_and_metadata()

    public_doctors = [
        {
            "id": d["id"],
            "name": d["name"],
            "specialization": d["specialization"],
            "specialization_label": t_spec(d["specialization"], lang),
            "days": d["working_days"],
            "days_label": t_days(d["working_days"], lang),
            "hours": f"{d['start_time']} - {d['end_time']}",
            "room": d.get("room_number") or "—",
            "slot_duration": int(d.get("slot_duration_minutes") or 30),
        }
        for d in doctors
    ]

    return JSONResponse(
        {
            "ok": True,
            "lang": lang,
            "dir": "rtl" if lang == "ar" else "ltr",
            "settings": settings,
            "user": (
                {**user, "role_label": t_role(user["role"], lang)} if user else None
            ),
            "allowed_routes": _allowed_routes_for(user["role"]) if user else [],
            "local_workspace_enabled": _demo_mode_enabled(),
            "public_doctors": public_doctors,
            "model_meta": model_meta or {},
        }
    )


async def api_set_lang(request: Request) -> JSONResponse:
    body = await _read_json(request)
    lang = body.get("lang", "ar")
    if lang not in ("ar", "en"):
        lang = "ar"
    request.session["lang"] = lang
    return JSONResponse(
        {"ok": True, "lang": lang, "dir": "rtl" if lang == "ar" else "ltr"}
    )


async def api_login(request: Request) -> JSONResponse:
    lang = _resolve_lang(request)
    client_ip = request.client.host if request.client else "127.0.0.1"
    if not _check_rate_limit(
        client_ip, "auth_login", max_requests=20, window_seconds=60.0
    ):
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Too many login attempts. Please wait a minute and try again.",
                    "تجاوزت الحد المسموح من محاولات الدخول. يرجى الانتظار دقيقة والمحاولة لاحقاً.",
                    lang,
                ),
            },
            status_code=429,
        )
    body = await _read_json(request)
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    user = authenticate_user(username, password)
    if not user:
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Invalid username, password, or suspended account.",
                    "بيانات الدخول غير صحيحة أو الحساب موقوف.",
                    lang,
                ),
            },
            status_code=401,
        )
    request.session["user_id"] = user["id"]
    log_audit(
        user["username"],
        "LOGIN",
        f"Signed in via web portal ({user['role']}).",
        user_id=user["id"],
    )
    return JSONResponse(
        {"ok": True, "user": {**user, "role_label": t_role(user["role"], lang)}}
    )


async def api_demo_login(request: Request) -> JSONResponse:
    lang = _resolve_lang(request)
    if not _demo_mode_enabled():
        return JSONResponse({"ok": False, "error": tr("Demo access is disabled.", "تم إيقاف حسابات العرض.", lang)}, status_code=404)
    client_ip = request.client.host if request.client else "127.0.0.1"
    if not _check_rate_limit(client_ip, "demo_login", max_requests=20):
        return JSONResponse({"ok": False, "error": tr("Too many demo sign-ins. Please wait a minute.", "محاولات دخول كثيرة. يرجى الانتظار دقيقة.", lang)}, status_code=429)
    body = await _read_json(request)
    username = str(body.get("username") or "").strip()
    local_workspace = body.get("local_workspace") is True and username == "admin"
    demo_passwords = {
        "admin": "admin123",
        "dr.sarah": "doctor123",
        "dr.marcus": "doctor123",
        "receptionist": "recep123",
        "patient": "patient123",
    }
    if username not in demo_passwords:
        return JSONResponse(
            {
                "ok": False,
                "error": tr("Invalid demo persona.", "حساب العرض غير صالح.", lang),
            },
            status_code=400,
        )
    user = authenticate_user(username, demo_passwords[username])
    if not user:
        return JSONResponse(
            {
                "ok": False,
                "error": tr("Demo account unavailable.", "حساب العرض غير متاح.", lang),
            },
            status_code=404,
        )
    request.session["user_id"] = user["id"]
    log_audit(
        user["username"],
        "LOGIN" if local_workspace else "DEMO_LOGIN",
        "Opened local clinic workspace." if local_workspace else f"Demo login as {user['role']}.",
        user_id=user["id"],
    )
    return JSONResponse(
        {"ok": True, "user": {**user, "role_label": t_role(user["role"], lang)}}
    )


async def api_signup(request: Request) -> JSONResponse:
    lang = _resolve_lang(request)
    if os.environ.get("MEDIOPTIMA_ALLOW_SIGNUP", "").lower() not in ("1", "true", "yes"):
        return JSONResponse({"ok": False, "error": tr("Patient registration is disabled for this demo.", "تسجيل المرضى مغلق في النسخة التجريبية.", lang)}, status_code=403)
    client_ip = request.client.host if request.client else "127.0.0.1"
    if not _check_rate_limit(
        client_ip, "auth_signup", max_requests=10, window_seconds=60.0
    ):
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Too many registrations from this address. Please wait a minute.",
                    "تجاوزت الحد المسموح لإنشاء الحسابات. يرجى الانتظار دقيقة والمحاولة مجدداً.",
                    lang,
                ),
            },
            status_code=429,
        )
    body = await _read_json(request)
    full_name = str(body.get("full_name") or "").strip()
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    phone = str(body.get("phone") or "").strip()
    email = str(body.get("email") or "").strip()
    gender = str(body.get("gender") or "F").upper()
    try:
        age = int(body.get("age") or 30)
    except (ValueError, TypeError):
        age = 30

    if not full_name or not username or len(password) < 4 or not phone:
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Full name, username, phone, and password (min 4 chars) are required.",
                    "الاسم الكامل واسم المستخدم ورقم الهاتف وكلمة المرور (4 أحرف فأكثر) مطلوبة.",
                    lang,
                ),
            },
            status_code=400,
        )

    parts = full_name.split(None, 1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else "Patient"
    pat_id = create_patient(
        {
            "first_name": first_name,
            "last_name": last_name,
            "gender": gender if gender in ("M", "F") else "F",
            "age": max(1, min(115, age)),
            "phone": phone,
            "email": email,
            "sms_reminder": 1,
        }
    )
    ok, err, uid = create_user(
        username=username,
        password=password,
        full_name=full_name,
        role="patient",
        patient_id=pat_id,
        email=email,
        phone=phone,
    )
    if not ok or not uid:
        delete_patient(pat_id)
        return JSONResponse(
            {"ok": False, "error": t_db_error(err or "Registration failed", lang)},
            status_code=400,
        )
    user = get_user_by_id(uid)
    request.session["user_id"] = uid
    log_audit(
        username, "SELF_SIGNUP", f"Patient self-registered ({full_name}).", user_id=uid
    )
    safe = {k: v for k, v in (user or {}).items() if k != "password_hash"}
    return JSONResponse({"ok": True, "user": safe})


async def api_logout(request: Request) -> JSONResponse:
    user = _current_user(request)
    if user:
        log_audit(user["username"], "LOGOUT", "User signed out.", user_id=user["id"])
    request.session.clear()
    return JSONResponse({"ok": True})


# ---------------------------------------------------------------------------
# Executive Dashboard & Live Ops Endpoints
# ---------------------------------------------------------------------------


async def api_dashboard(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    settings = get_clinic_settings()
    currency = settings.get("currency", "USD")
    fee = float(settings.get("consultation_fee") or 85.0)

    patients = get_patients()
    doctors = get_doctors()
    appointments = get_appointments()
    if user and user["role"] == "doctor" and user.get("doctor_id"):
        appointments = [a for a in appointments if a["doctor_id"] == user["doctor_id"]]
    waiting_entries = get_waiting_list(status="waiting")
    if user and user["role"] == "doctor":
        assigned_patient_ids = {int(a["patient_id"]) for a in appointments}
        patients = [p for p in patients if int(p["id"]) in assigned_patient_ids]
        waiting_entries = [
            w for w in waiting_entries
            if w.get("doctor_id") in (None, user["doctor_id"])
            and int(w["patient_id"]) in assigned_patient_ids
        ]
        doctors = [d for d in doctors if int(d["id"]) == int(user["doctor_id"])]

    today_dt = datetime.now()
    today_str = today_dt.strftime("%Y-%m-%d")
    today_day_name = today_dt.strftime("%A")

    today_appts = [a for a in appointments if a["appointment_date"] == today_str]
    active_today = [a for a in today_appts if a["status"] in ("scheduled", "confirmed")]
    today_waits = [
        calculate_waiting_time(
            a["doctor_id"],
            today_str,
            a["appointment_time"],
            appointment_id=a["id"],
            lang=lang,
        )["estimated_wait_minutes"]
        for a in active_today
    ]
    avg_wait = round(sum(today_waits) / len(today_waits)) if today_waits else 0

    avail_shift_mins = 0
    for d in doctors:
        working = [w.strip() for w in d["working_days"].split(",")]
        if today_day_name not in working:
            continue
        shift = _minutes_between(d["start_time"], d["end_time"])
        b_s = (d.get("break_start") or "12:30").strip()
        b_e = (d.get("break_end") or "13:30").strip()
        brk = _minutes_between(b_s, b_e) if (b_s and b_e and b_s < b_e) else 0
        blk = sum(
            _minutes_between(b["start_time"], b["end_time"])
            for b in get_blocked_slots(doctor_id=d["id"], blocked_date=today_str)
        )
        avail_shift_mins += max(0, shift - brk - blk)

    used_today_mins = sum(
        int(a.get("duration_minutes") or 0)
        for a in today_appts
        if a["status"] in ("scheduled", "confirmed", "completed")
    )
    utilization_pct = (
        round(min(100.0, (used_today_mins / avail_shift_mins) * 100.0), 1)
        if avail_shift_mins > 0
        else 0.0
    )

    finished = [a for a in appointments if a["status"] in ("completed", "no-show")]
    noshow_cnt = sum(1 for a in finished if a["status"] == "no-show")
    noshow_rate = round((noshow_cnt / len(finished)) * 100.0, 1) if finished else 0.0
    completed_cnt = sum(1 for a in appointments if a["status"] == "completed")
    estimated_saved = round(completed_cnt * fee * 0.25)

    # Intervention alerts
    open_cancelled = get_open_cancelled_slots()
    first_open_info = None
    if open_cancelled:
        first_open = open_cancelled[0]
        matches = find_backfill_candidates_for_slot(
            first_open["doctor_id"],
            first_open["appointment_date"],
            first_open["appointment_time"],
        )
        first_open_info = {
            "doctor_name": first_open["doctor_name"],
            "date": first_open["appointment_date"],
            "time": first_open["appointment_time"],
            "top_match": (
                {
                    "name": f"{matches[0]['patient_first_name']} {matches[0]['patient_last_name']}",
                    "priority": t_priority(matches[0]["priority"], lang),
                    "score": matches[0]["match_score"],
                }
                if matches
                else None
            ),
        }

    unnotified_high_risk = [
        a
        for a in appointments
        if a["appointment_date"] >= today_str
        and a["status"] in ("scheduled", "confirmed")
        and a.get("risk_category") == "High"
        and int(a.get("sms_sent") or 0) == 0
    ]

    delayed_docs = [
        {
            "id": d["id"],
            "name": d["name"],
            "delay": int(d["current_delay_minutes"]),
            "delay_label": t_plural_ar(
                int(d["current_delay_minutes"]),
                "دقيقة",
                "دقيقتان",
                "دقائق",
                "min",
                "mins",
                lang,
            ),
        }
        for d in doctors
        if int(d.get("current_delay_minutes") or 0) > 0
    ]

    # Chart series
    status_order = ["scheduled", "confirmed", "completed", "cancelled", "no-show"]
    status_colors = {
        "scheduled": "#38bdf8",
        "confirmed": "#0284c7",
        "completed": "#10b981",
        "cancelled": "#94a3b8",
        "no-show": "#ef4444",
    }
    status_counts: dict[str, int] = {}
    for a in appointments:
        s = str(a.get("status") or "scheduled")
        status_counts[s] = status_counts.get(s, 0) + 1
    status_chart = [
        {
            "key": s,
            "label": t_status(s, lang),
            "value": status_counts[s],
            "color": status_colors[s],
        }
        for s in status_order
        if status_counts.get(s, 0) > 0
    ]

    risk_order = ["Low", "Medium", "High"]
    risk_colors = {"Low": "#10b981", "Medium": "#f59e0b", "High": "#ef4444"}
    risk_counts: dict[str, int] = {}
    for a in appointments:
        rc = a.get("risk_category") or "Low"
        risk_counts[rc] = risk_counts.get(rc, 0) + 1
    risk_chart = [
        {
            "key": r,
            "label": t_risk(r, lang),
            "value": risk_counts.get(r, 0),
            "color": risk_colors[r],
        }
        for r in risk_order
    ]

    doc_counts: dict[str, int] = {}
    for a in appointments:
        dn = str(a.get("doctor_name") or "Doctor")
        doc_counts[dn] = doc_counts.get(dn, 0) + 1
    doctor_workload = sorted(
        [{"label": k, "value": v} for k, v in doc_counts.items()],
        key=lambda x: x["value"],
        reverse=True,
    )

    daily_counts: dict[str, int] = {}
    for a in appointments:
        dt = str(a["appointment_date"])
        daily_counts[dt] = daily_counts.get(dt, 0) + 1
    daily_volume = [
        {"label": d_k, "value": daily_counts[d_k]}
        for d_k in sorted(daily_counts.keys())
    ]

    doctor_wait_profile = []
    for d in doctors:
        d_today = [a for a in active_today if a["doctor_id"] == d["id"]]
        d_waits = [
            calculate_waiting_time(
                d["id"],
                today_str,
                a["appointment_time"],
                appointment_id=a["id"],
                lang=lang,
            )["estimated_wait_minutes"]
            for a in d_today
        ]
        doctor_wait_profile.append(
            {
                "doctor": d["name"],
                "delay": int(d.get("current_delay_minutes") or 0),
                "est_wait": round(sum(d_waits) / len(d_waits), 1)
                if d_waits
                else float(d.get("current_delay_minutes") or 0),
            }
        )

    return JSONResponse(
        {
            "ok": True,
            "kpis": {
                "total_patients": len(patients),
                "total_doctors": len(doctors),
                "today_total": len(today_appts),
                "active_today": len(active_today),
                "active_visits_label": t_plural_ar(
                    len(active_today),
                    "زيارة نشطة",
                    "زيارتان نشطتان",
                    "زيارات نشطة",
                    "active visit",
                    "active visits",
                    lang,
                ),
                "utilization_pct": utilization_pct,
                "avg_wait": avg_wait,
                "avg_wait_label": t_plural_ar(
                    avg_wait, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang
                ),
                "waitlist_count": len(waiting_entries),
                "noshow_rate": noshow_rate,
                "estimated_saved": format_currency(estimated_saved, currency, lang),
            },
            "alerts": {
                "open_cancelled_count": len(open_cancelled),
                "first_open": first_open_info,
                "unnotified_high_risk_count": len(unnotified_high_risk),
                "delayed_docs": delayed_docs,
            },
            "charts": {
                "status_chart": status_chart,
                "risk_chart": risk_chart,
                "doctor_workload": doctor_workload,
                "daily_volume": daily_volume,
                "doctor_wait_profile": doctor_wait_profile,
            },
        }
    )


async def api_dashboard_bulk_sms(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    return JSONResponse(
        {"ok": False, "error": "SMS delivery is not configured; no messages were sent."},
        status_code=501,
    )


# ---------------------------------------------------------------------------
# Patients Endpoints
# ---------------------------------------------------------------------------


async def api_patients_list(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    q = str(request.query_params.get("q") or "").strip()
    rows = get_patients(search_term=q)
    if user and user["role"] == "doctor":
        visible_ids = {
            int(a["patient_id"])
            for a in get_appointments(doctor_id=int(user["doctor_id"]))
        }
        rows = [p for p in rows if int(p["id"]) in visible_ids]
    formatted = []
    for p in rows:
        tags = []
        if p["hypertension"]:
            tags.append(tr("HTN", "ضغط", lang))
        if p["diabetes"]:
            tags.append(tr("DIAB", "سكري", lang))
        if p["alcoholism"]:
            tags.append(tr("ALC", "كحول", lang))
        if p["disability"]:
            tags.append(tr("DIS", "إعاقة", lang))
        if p["scholarship"]:
            tags.append(tr("SCHOLAR", "دعم اجتماعي", lang))
        formatted.append(
            {
                **p,
                "full_name": f"{p['first_name']} {p['last_name']}",
                "gender_label": t_gender(p["gender"], lang),
                "conditions_label": ("، " if lang == "ar" else ", ").join(tags)
                if tags
                else tr("None", "لا يوجد", lang),
            }
        )
    return JSONResponse({"ok": True, "patients": formatted})


async def api_patients_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    body = await _read_json(request)
    field_errors = _validate_patient_fields(body, creating=True)
    if field_errors:
        return _field_validation_response(field_errors, lang)
    first_name = str(body.get("first_name") or "").strip()
    last_name = str(body.get("last_name") or "").strip()
    phone = str(body.get("phone") or "").strip()
    if not first_name or not last_name or not phone:
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "First name, last name, and phone are required.",
                    "الاسم الأول واسم العائلة ورقم الهاتف مطلوبة.",
                    lang,
                ),
            },
            status_code=400,
        )
    pid = create_patient(
        {
            "first_name": first_name,
            "last_name": last_name,
            "gender": "Other" if str(body.get("gender") or "F").lower() == "other" else str(body.get("gender") or "F").upper(),
            "age": max(0, min(120, int(body.get("age") or 35))),
            "phone": phone,
            "email": str(body.get("email") or "").strip(),
            "hypertension": 1 if body.get("hypertension") else 0,
            "diabetes": 1 if body.get("diabetes") else 0,
            "alcoholism": 1 if body.get("alcoholism") else 0,
            "disability": 1 if body.get("disability") else 0,
            "scholarship": 1 if body.get("scholarship") else 0,
            "sms_reminder": 1 if body.get("sms_reminder", True) else 0,
            "notes": str(body.get("notes") or "").strip(),
            "date_of_birth": str(body.get("date_of_birth") or "").strip(),
            "address": str(body.get("address") or "").strip(),
            "emergency_contact_name": str(body.get("emergency_contact_name") or "").strip(),
            "emergency_contact_phone": str(body.get("emergency_contact_phone") or "").strip(),
            "preferred_language": str(body.get("preferred_language") or "ar"),
        }
    )
    if user:
        log_audit(
            user["username"],
            "CREATE_PATIENT",
            f"Registered patient #{pid} ({first_name} {last_name}).",
            user_id=user["id"],
        )
    return JSONResponse({"ok": True, "id": pid})


async def api_patients_possible_duplicates(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    body = await _read_json(request)
    candidates = find_patient_duplicate_candidates({
        "first_name": str(body.get("first_name") or "").strip(),
        "last_name": str(body.get("last_name") or "").strip(),
        "phone": str(body.get("phone") or "").strip(),
        "email": str(body.get("email") or "").strip(),
    })
    return JSONResponse({"ok": True, "candidates": candidates})


async def api_patients_update(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "doctor"})
    if err:
        return err
    lang = _resolve_lang(request)
    pid = int(request.path_params["patient_id"])
    if user and not _doctor_can_access_patient(user, pid):
        return JSONResponse({"ok": False, "error": "Forbidden patient record."}, status_code=403)
    body = await _read_json(request)
    field_errors = _validate_patient_fields(body, creating=False)
    if field_errors:
        return _field_validation_response(field_errors, lang)
    fn = str(body.get("first_name") or "").strip()
    ln = str(body.get("last_name") or "").strip()
    ph = str(body.get("phone") or "").strip()
    if not fn or not ph:
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "First name and phone number cannot be empty.",
                    "الاسم الأول ورقم الهاتف لا يمكن تركهما فارغين.",
                    lang,
                ),
            },
            status_code=400,
        )
    ok = update_patient(
        pid,
        {
            "first_name": fn,
            "last_name": ln,
            "gender": "Other" if str(body.get("gender") or "F").lower() == "other" else str(body.get("gender") or "F").upper(),
            "age": max(0, min(120, int(body.get("age") or 35))),
            "phone": ph,
            "email": str(body.get("email") or "").strip(),
            "hypertension": 1 if body.get("hypertension") else 0,
            "diabetes": 1 if body.get("diabetes") else 0,
            "alcoholism": 1 if body.get("alcoholism") else 0,
            "disability": 1 if body.get("disability") else 0,
            "scholarship": 1 if body.get("scholarship") else 0,
            "sms_reminder": 1 if body.get("sms_reminder") else 0,
            "notes": str(body.get("notes") or "").strip(),
            "date_of_birth": str(body.get("date_of_birth") or "").strip(),
            "address": str(body.get("address") or "").strip(),
            "emergency_contact_name": str(body.get("emergency_contact_name") or "").strip(),
            "emergency_contact_phone": str(body.get("emergency_contact_phone") or "").strip(),
            "preferred_language": str(body.get("preferred_language") or "ar"),
        },
    )
    if not ok:
        return JSONResponse(
            {
                "ok": False,
                "error": tr("Patient not found.", "لم يتم العثور على المريض.", lang),
            },
            status_code=404,
        )
    if user:
        log_audit(
            user["username"],
            "UPDATE_PATIENT",
            f"Updated patient #{pid}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": True})


async def api_patient_profile(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "doctor", "patient"})
    if err:
        return err
    patient_id = int(request.path_params["patient_id"])
    if user["role"] == "patient" and int(user.get("patient_id") or 0) != patient_id:
        return JSONResponse({"ok": False, "error": "Forbidden patient record."}, status_code=403)
    if user["role"] == "doctor" and not _doctor_can_access_patient(user, patient_id):
        return JSONResponse({"ok": False, "error": "Forbidden patient record."}, status_code=403)
    patient = get_patient_by_id(patient_id)
    if not patient:
        return JSONResponse({"ok": False, "error": "Patient not found."}, status_code=404)
    appointments = get_appointments(patient_id=patient_id)
    if user["role"] == "patient":
        patient = {key: value for key, value in patient.items() if key != "notes"}
        for appointment in appointments:
            for internal_field in ("notes", "predicted_noshow_prob", "risk_category"):
                appointment.pop(internal_field, None)
    invoices = [inv for inv in list_invoices() if inv["patient_id"] == patient_id] if user["role"] in {"admin", "receptionist"} else []
    return JSONResponse({"ok": True, "patient": patient, "appointments": appointments, "invoices": invoices})


async def api_doctor_profile(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "doctor"})
    if err:
        return err
    doctor_id = int(request.path_params["doctor_id"])
    if user["role"] == "doctor" and int(user.get("doctor_id") or 0) != doctor_id:
        return JSONResponse({"ok": False, "error": "Forbidden physician record."}, status_code=403)
    doctor = get_doctor_by_id(doctor_id)
    if not doctor:
        return JSONResponse({"ok": False, "error": "Physician not found."}, status_code=404)
    appointments = get_appointments(doctor_id=doctor_id)
    patients = {int(a["patient_id"]) for a in appointments}
    return JSONResponse({"ok": True, "doctor": doctor, "appointments": appointments, "patient_count": len(patients), "appointment_count": len(appointments)})


async def api_invoices_list(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    return JSONResponse({"ok": True, "invoices": list_invoices()})


async def api_cash_collection_summary(request: Request) -> JSONResponse:
    _user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    day = str(request.query_params.get("date") or date.today().isoformat())
    try:
        date.fromisoformat(day)
        rows = cash_collection_summary(day)
    except ValueError:
        return JSONResponse({"ok": False, "error_code": "INVALID_DATE", "error": "Date must use YYYY-MM-DD."}, status_code=400)
    return JSONResponse({"ok": True, "date": day, "collections": rows})


async def api_invoice_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    body = await _read_json(request)
    try:
        patient_id, doctor_id = int(body.get("patient_id")), int(body.get("doctor_id"))
        appointment_id = int(body["appointment_id"]) if body.get("appointment_id") else None
        if not get_patient_by_id(patient_id) or not get_doctor_by_id(doctor_id):
            raise ValueError("Select an existing patient and physician.")
        if appointment_id:
            appointment = get_appointment_by_id(appointment_id)
            if not appointment or int(appointment["patient_id"]) != patient_id or int(appointment["doctor_id"]) != doctor_id:
                raise ValueError("The selected appointment must belong to this patient and physician.")
        invoice = create_invoice(patient_id=patient_id, doctor_id=doctor_id, appointment_id=appointment_id,
            items=body.get("items") or [], discount=body.get("discount", 0), tax_rate=body.get("tax_rate", 0),
            issue_date=body.get("issue_date"), due_date=body.get("due_date"), currency=body.get("currency", "EGP"),
            notes=body.get("notes", ""), invoice_prefix=get_clinic_settings().get("invoice_number_prefix", "MO"), created_by=user["id"])
    except DuplicateInvoiceNumberError as exc:
        return JSONResponse(
            {"ok": False, "error_code": "DUPLICATE_INVOICE_NUMBER", "error": str(exc)},
            status_code=409,
        )
    except (ValueError, TypeError, KeyError) as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    log_audit(user["username"], "CREATE_INVOICE", f"Created invoice {invoice['invoice_number']}.", user_id=user["id"])
    return JSONResponse({"ok": True, "invoice": invoice}, status_code=201)


async def api_invoice_detail(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    invoice = get_invoice(int(request.path_params["invoice_id"]))
    return JSONResponse({"ok": bool(invoice), "invoice": invoice}, status_code=200 if invoice else 404)


async def api_invoice_payment(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    body = await _read_json(request)
    try:
        invoice = add_payment(int(request.path_params["invoice_id"]), amount=body.get("amount"),
            method=str(body.get("method") or ""), reference=str(body.get("reference") or ""), created_by=user["id"])
    except (ValueError, TypeError) as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    if not invoice:
        return JSONResponse({"ok": False, "error": "Invoice not found."}, status_code=404)
    log_audit(user["username"], "RECORD_INVOICE_PAYMENT", f"Recorded payment for {invoice['invoice_number']}.", user_id=user["id"])
    return JSONResponse({"ok": True, "invoice": invoice})


async def api_invoice_void(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    try:
        invoice = void_invoice(int(request.path_params["invoice_id"]))
    except ValueError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    if not invoice:
        return JSONResponse({"ok": False, "error": "Invoice not found."}, status_code=404)
    log_audit(user["username"], "VOID_INVOICE", f"Voided invoice {invoice['invoice_number']}.", user_id=user["id"])
    return JSONResponse({"ok": True, "invoice": invoice})


async def api_invoice_payment_reverse(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    invoice_id = int(request.path_params["invoice_id"])
    payment_id = int(request.path_params["payment_id"])
    invoice = get_invoice(invoice_id)
    if not invoice or not any(int(p["id"]) == payment_id for p in invoice["payments"]):
        return JSONResponse({"ok": False, "error": "Payment not found for this invoice."}, status_code=404)
    body = await _read_json(request)
    try:
        corrected = reverse_payment(payment_id, reason=str(body.get("reason") or ""), created_by=user["id"])
    except ValueError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    if not corrected:
        return JSONResponse({"ok": False, "error": "Payment not found."}, status_code=404)
    log_audit(user["username"], "REVERSE_INVOICE_PAYMENT", f"Reversed payment #{payment_id} on {corrected['invoice_number']}: {str(body.get('reason') or '').strip()[:250]}", user_id=user["id"])
    return JSONResponse({"ok": True, "invoice": corrected})


async def api_patients_delete(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    lang = _resolve_lang(request)
    pid = int(request.path_params["patient_id"])
    if has_active_appointments_for_patient(pid):
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Cannot delete patient with active upcoming appointments. Please reassign or cancel them first.",
                    "لا يمكن حذف مريض لديه مواعيد نشطة قادمة. يرجى إلغاء المواعيد أو إعادة جدولتها أولاً.",
                    lang,
                ),
            },
            status_code=400,
        )
    ok = delete_patient(pid)
    if ok and user:
        log_audit(
            user["username"],
            "DELETE_PATIENT",
            f"Deleted patient #{pid}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok})


async def api_patients_history(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    pid = int(request.path_params["patient_id"])
    if user and not _doctor_can_access_patient(user, pid):
        return JSONResponse({"ok": False, "error": "Forbidden patient record."}, status_code=403)
    pat = get_patient_by_id(pid)
    appts = get_appointments(patient_id=pid)
    if user and user["role"] == "doctor":
        appts = [a for a in appts if int(a["doctor_id"]) == int(user["doctor_id"])]
    history = [
        {
            "id": a["id"],
            "date": a["appointment_date"],
            "time": f"{a['appointment_time']} - {a['end_time']}",
            "doctor_name": a["doctor_name"],
            "specialty": t_spec(a["doctor_specialization"], lang),
            "status": a["status"],
            "status_label": t_status(a["status"], lang),
            "risk_category": a.get("risk_category") or "Low",
            "risk_label": t_risk(a.get("risk_category"), lang),
            "reason": a.get("reason_for_visit") or "—",
        }
        for a in appts
    ]
    return JSONResponse({"ok": True, "patient": pat, "appointments": history})


async def api_patients_export(request: Request) -> Response:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    rows = get_patients()
    if user and user["role"] == "doctor":
        visible_ids = {
            int(a["patient_id"])
            for a in get_appointments(doctor_id=int(user["doctor_id"]))
        }
        rows = [p for p in rows if int(p["id"]) in visible_ids]
    export_rows = [
        {
            "ID": p["id"],
            "First Name": p["first_name"],
            "Last Name": p["last_name"],
            "Gender": p["gender"],
            "Age": p["age"],
            "Phone": p["phone"],
            "Email": p.get("email") or "",
            "SMS Enabled": bool(p["sms_reminder"]),
        }
        for p in rows
    ]
    return _csv_response(export_rows, "clinic_patients.csv")


# ---------------------------------------------------------------------------
# Doctors & Blocked Slots Endpoints
# ---------------------------------------------------------------------------


async def api_doctors_list(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    docs = get_doctors()
    if user and user["role"] == "doctor":
        docs = [d for d in docs if int(d["id"]) == int(user["doctor_id"])]
    blocked = get_blocked_slots()
    formatted = [
        {
            **d,
            "specialization_label": t_spec(d["specialization"], lang),
            "days_label": t_days(d["working_days"], lang),
            "slot_label": t_plural_ar(
                int(d["slot_duration_minutes"]),
                "دقيقة",
                "دقيقتان",
                "دقائق",
                "min",
                "mins",
                lang,
            ),
            "delay_label": t_plural_ar(
                int(d["current_delay_minutes"]),
                "دقيقة",
                "دقيقتان",
                "دقائق",
                "min",
                "mins",
                lang,
            ),
        }
        for d in docs
    ]
    avg_slot = (
        round(sum(d["slot_duration_minutes"] for d in docs) / len(docs)) if docs else 30
    )
    return JSONResponse(
        {
            "ok": True,
            "doctors": formatted,
            "blocked_slots": blocked,
            "summary": {
                "total": len(docs),
                "specialties": len({d["specialization"] for d in docs}),
                "avg_slot_label": t_plural_ar(
                    avg_slot, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang
                ),
            },
        }
    )


async def api_doctors_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    lang = _resolve_lang(request)
    body = await _read_json(request)
    field_errors = _validate_doctor_fields({"specialization": body.get("specialization") or "General Practice", **body})
    if field_errors:
        return _field_validation_response(field_errors, lang)
    name = str(body.get("name") or "").strip()
    phone = str(body.get("phone") or "").strip()
    if not name or not phone:
        return JSONResponse(
            {
                "ok": False,
                "error": tr("Doctor name and phone are required.", "اسم الطبيب ورقم هاتفه مطلوبان.", lang),
            },
            status_code=400,
        )
    try:
        slot_duration = int(body.get("slot_duration_minutes") or 30)
    except (ValueError, TypeError):
        return JSONResponse({"ok": False, "error": tr("Slot duration is invalid.", "مدة الموعد غير صالحة.", lang)}, status_code=400)
    if not 10 <= slot_duration <= 120:
        return JSONResponse({"ok": False, "error": tr("Slot duration must be between 10 and 120 minutes.", "يجب أن تتراوح مدة الموعد بين 10 و120 دقيقة.", lang)}, status_code=400)
    start_time = str(body.get("start_time") or "09:00")
    end_time = str(body.get("end_time") or "17:00")
    break_start = str(body.get("break_start") or "12:30")
    break_end = str(body.get("break_end") or "13:30")
    try:
        start_minutes = _minutes_between("00:00", start_time)
        end_minutes = _minutes_between("00:00", end_time)
        break_start_minutes = _minutes_between("00:00", break_start)
        break_end_minutes = _minutes_between("00:00", break_end)
    except ValueError:
        return JSONResponse({"ok": False, "error": tr("Clinic times are invalid.", "أوقات العيادة غير صالحة.", lang)}, status_code=400)
    if not start_minutes < end_minutes or not start_minutes <= break_start_minutes < break_end_minutes <= end_minutes:
        return JSONResponse({"ok": False, "error": tr("Break time must fall within working hours.", "يجب أن تقع الاستراحة داخل ساعات العمل.", lang)}, status_code=400)
    working_days = str(body.get("working_days") or "Monday,Tuesday,Wednesday,Thursday,Friday")
    valid_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}
    if not set(filter(None, working_days.split(","))).issubset(valid_days) or not set(filter(None, working_days.split(","))):
        return JSONResponse({"ok": False, "error": tr("Choose at least one valid working day.", "اختر يوم عمل صالحًا واحدًا على الأقل.", lang)}, status_code=400)
    did = create_doctor(
        {
            "name": name,
            "specialization": str(body.get("specialization") or "General Practice"),
            "phone": phone,
            "email": str(body.get("email") or "").strip(),
            "working_days": working_days,
            "start_time": start_time,
            "end_time": end_time,
            "break_start": break_start,
            "break_end": break_end,
            "slot_duration_minutes": slot_duration,
            "room_number": str(body.get("room_number") or "A-101"),
            "current_delay_minutes": max(
                0, int(body.get("current_delay_minutes") or 0)
            ),
        }
    )
    if user:
        log_audit(
            user["username"],
            "CREATE_DOCTOR",
            f"Added doctor #{did} ({name}).",
            user_id=user["id"],
        )
    return JSONResponse({"ok": True, "id": did})


async def api_doctors_update(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    did = int(request.path_params["doctor_id"])
    doc = get_doctor_by_id(did)
    if not doc:
        return JSONResponse(
            {"ok": False, "error": "Doctor not found."}, status_code=404
        )
    body = await _read_json(request)
    merged = {**doc, **body}
    lang = _resolve_lang(request)
    field_errors = _validate_doctor_fields(merged)
    if field_errors:
        return _field_validation_response(field_errors, lang)
    if not str(merged.get("name") or "").strip() or not str(merged.get("phone") or "").strip() or not str(merged.get("specialization") or "").strip():
        return JSONResponse({"ok": False, "error": tr("Physician name, specialty, and phone are required.", "اسم الطبيب والتخصص والهاتف مطلوبة.", lang)}, status_code=400)
    try:
        slot_duration = int(merged.get("slot_duration_minutes") or 30)
        start = _minutes_between("00:00", str(merged.get("start_time") or ""))
        end = _minutes_between("00:00", str(merged.get("end_time") or ""))
        break_start = _minutes_between("00:00", str(merged.get("break_start") or ""))
        break_end = _minutes_between("00:00", str(merged.get("break_end") or ""))
    except (TypeError, ValueError):
        return JSONResponse({"ok": False, "error": tr("Clinic times or slot duration are invalid.", "أوقات العيادة أو مدة الموعد غير صالحة.", lang)}, status_code=400)
    if not 10 <= slot_duration <= 120 or not start < end or not start <= break_start < break_end <= end:
        return JSONResponse({"ok": False, "error": tr("Slot duration must be 10–120 minutes and the break must fall within working hours.", "يجب أن تكون مدة الموعد بين 10 و120 دقيقة وأن تقع الاستراحة ضمن ساعات العمل.", lang)}, status_code=400)
    valid_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}
    days = set(filter(None, str(merged.get("working_days") or "").split(",")))
    if not days or not days.issubset(valid_days):
        return JSONResponse({"ok": False, "error": tr("Choose at least one valid working day.", "اختر يوم عمل صالحًا واحدًا على الأقل.", lang)}, status_code=400)
    ok = update_doctor(did, merged)
    if ok and user:
        log_audit(
            user["username"],
            "UPDATE_DOCTOR",
            f"Updated doctor #{did}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok})


async def api_doctors_delay(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    assert user is not None
    did = int(request.path_params["doctor_id"])
    if user["role"] == "doctor" and user.get("doctor_id") != did:
        lang = _resolve_lang(request)
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "You can only adjust delay for your own clinic track.",
                    "يمكنك تعديل وقت التأخير لعيادتك الخاصة فقط.",
                    lang,
                ),
            },
            status_code=403,
        )
    doc = get_doctor_by_id(did)
    if not doc:
        return JSONResponse(
            {"ok": False, "error": "Doctor not found."}, status_code=404
        )
    body = await _read_json(request)
    delay = max(0, min(180, int(body.get("delay_minutes") or 0)))
    doc["current_delay_minutes"] = delay
    ok = update_doctor(did, doc)
    if ok and user:
        log_audit(
            user["username"],
            "UPDATE_DELAY",
            f"Adjusted {doc['name']} clinic delay to +{delay} min.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok, "delay_minutes": delay})


async def api_doctors_delete(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    lang = _resolve_lang(request)
    did = int(request.path_params["doctor_id"])
    if has_active_appointments_for_doctor(did):
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Cannot delete physician with active upcoming appointments. Please reassign or cancel them first.",
                    "لا يمكن حذف طبيب لديه مواعيد نشطة قادمة. يرجى إعادة تعيين المواعيد أو إلغاؤها أولاً.",
                    lang,
                ),
            },
            status_code=400,
        )
    ok = delete_doctor(did)
    if ok and user:
        log_audit(
            user["username"],
            "DELETE_DOCTOR",
            f"Deleted doctor #{did}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok})


async def api_blocked_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "doctor"})
    if err:
        return err
    lang = _resolve_lang(request)
    body = await _read_json(request)
    requested_doctor = int(body.get("doctor_id") or 0)
    if user and user["role"] == "doctor" and requested_doctor != int(user["doctor_id"]):
        return JSONResponse({"ok": False, "error": "A physician can only block their own schedule."}, status_code=403)
    bid, msg = create_blocked_slot(
        {
            "doctor_id": requested_doctor,
            "blocked_date": str(body.get("blocked_date") or ""),
            "start_time": str(body.get("start_time") or ""),
            "end_time": str(body.get("end_time") or ""),
            "reason": str(body.get("reason") or "Blocked"),
        }
    )
    if not bid:
        return JSONResponse(
            {"ok": False, "error": t_db_error(msg or "Invalid block", lang)},
            status_code=400,
        )
    if user:
        log_audit(
            user["username"],
            "BLOCK_SLOT",
            f"Created blocked slot #{bid}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": True, "id": bid})


async def api_blocked_delete(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "doctor"})
    if err:
        return err
    assert user is not None
    bid = int(request.path_params["slot_id"])
    if user["role"] == "doctor":
        own_slots = get_blocked_slots(doctor_id=int(user["doctor_id"]))
        if not any(int(slot["id"]) == bid for slot in own_slots):
            return JSONResponse({"ok": False, "error": "Forbidden blocked slot."}, status_code=403)
    ok = delete_blocked_slot(bid)
    if ok and user:
        log_audit(
            user["username"],
            "UNBLOCK_SLOT",
            f"Removed blocked slot #{bid}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok})


# ---------------------------------------------------------------------------
# Appointments, Gantt Schedule, Digital Pass & ICS Endpoints
# ---------------------------------------------------------------------------


def _enrich_appointment(a: dict[str, Any], lang: str) -> dict[str, Any]:
    prob = a.get("predicted_noshow_prob")
    return {
        **a,
        "patient_name": f"{a['patient_first_name']} {a['patient_last_name']}",
        "specialty_label": t_spec(a["doctor_specialization"], lang),
        "status_label": t_status(a["status"], lang),
        "risk_label": t_risk(a.get("risk_category"), lang),
        "prob_pct": f"{prob * 100:.0f}%" if prob is not None else "—",
    }


def _filtered_appointments(
    request: Request, user: dict[str, Any]
) -> list[dict[str, Any]]:
    qp = request.query_params
    doctor_id_param = qp.get("doctor_id")
    doctor_id = (
        int(doctor_id_param) if doctor_id_param and doctor_id_param.isdigit() else None
    )
    patient_id = None

    if user["role"] == "doctor" and user.get("doctor_id"):
        doctor_id = int(user["doctor_id"])
    elif user["role"] == "patient":
        patient_id = int(user.get("patient_id") or 0) or None

    appts = get_appointments(
        status=qp.get("status") or None,
        doctor_id=doctor_id,
        patient_id=patient_id,
        risk_category=qp.get("risk") or None,
    )
    query = str(qp.get("q") or "").strip().casefold()
    if query:
        searchable_fields = (
            "id", "patient_first_name", "patient_last_name", "patient_phone",
            "doctor_name", "appointment_date", "appointment_time", "status",
        )
        appts = [
            row for row in appts
            if query in " ".join(str(row.get(key) or "") for key in searchable_fields).casefold()
        ]
    date_from = qp.get("date_from")
    date_to = qp.get("date_to")
    if date_from:
        appts = [a for a in appts if str(a["appointment_date"]) >= date_from]
    if date_to:
        appts = [a for a in appts if str(a["appointment_date"]) <= date_to]
    search = str(qp.get("q") or "").strip().lower()
    if search:
        appts = [
            a
            for a in appts
            if search
            in f"{a['patient_first_name']} {a['patient_last_name']} {a['doctor_name']} {a['patient_phone']} {a.get('reason_for_visit', '')}".lower()
        ]
    return appts


async def api_appointments_list(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist", "patient"})
    if err:
        return err
    lang = _resolve_lang(request)
    assert user is not None
    rows = [_enrich_appointment(a, lang) for a in _filtered_appointments(request, user)]
    if user["role"] == "patient":
        for row in rows:
            for internal_field in ("notes", "predicted_noshow_prob", "risk_category", "risk_label", "prob_pct", "factors"):
                row.pop(internal_field, None)
    return JSONResponse({"ok": True, "appointments": rows})


async def api_appointments_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    body = await _read_json(request)

    patient_id = (
        int(user["patient_id"])
        if user["role"] == "patient" and user.get("patient_id")
        else int(body.get("patient_id") or 0)
    )
    doctor_id = int(body.get("doctor_id") or 0)
    if user["role"] == "doctor" and doctor_id != int(user["doctor_id"]):
        return JSONResponse({"ok": False, "error": "A physician can only book on their own schedule."}, status_code=403)
    requested_status = str(body.get("status") or "")
    if user["role"] == "patient":
        appointment_status = "confirmed"
    else:
        appointment_status = requested_status or "scheduled"
        if appointment_status not in {"scheduled", "confirmed"}:
            return JSONResponse({"ok": False, "error": "New appointments must be scheduled or confirmed."}, status_code=400)
    appt_date = str(body.get("appointment_date") or "")
    appt_time = str(body.get("appointment_time") or "")
    pat = get_patient_by_id(patient_id)
    doc = get_doctor_by_id(doctor_id)
    if not pat or not doc:
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Valid patient and doctor are required.",
                    "يرجى اختيار المريض والطبيب.",
                    lang,
                ),
            },
            status_code=400,
        )

    duration = int(
        body.get("duration_minutes") or doc.get("slot_duration_minutes") or 30
    )
    # No SMS provider is configured, so new bookings must never claim that a
    # reminder was sent, even if an older client submits sms_sent=true.
    sms_sent = 0
    try:
        pred = predict_noshow(
            patient=pat, appointment_date=appt_date, sms_received=sms_sent, lang=lang
        )
    except ModelUnavailableError:
        pred = {"probability": None, "risk_category": None}

    appt_id, err_msg = create_appointment(
        {
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "appointment_date": appt_date,
            "appointment_time": appt_time,
            "end_time": calculate_end_time(appt_time, duration),
            "duration_minutes": duration,
            "status": appointment_status,
            "predicted_noshow_prob": pred["probability"],
            "risk_category": pred["risk_category"],
            "reason_for_visit": str(body.get("reason_for_visit") or "").strip(),
            "sms_sent": sms_sent,
            "notes": str(body.get("notes") or "").strip(),
        }
    )
    if not appt_id:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Booking error", lang)},
            status_code=400,
        )
    action_code = "PATIENT_BOOK" if user["role"] == "patient" else "BOOK_APPT"
    log_audit(
        user["username"],
        action_code,
        f"Booked appointment #{appt_id} for {pat['first_name']} {pat['last_name']} with {doc['name']} on {appt_date} {appt_time}.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True, "id": appt_id, "prediction": pred})


async def api_appointments_update(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    aid = int(request.path_params["appt_id"])
    existing = get_appointment_by_id(aid)
    if not existing:
        return JSONResponse(
            {"ok": False, "error": "Appointment not found."}, status_code=404
        )
    if not _doctor_can_access_appointment(user, existing):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    body = await _read_json(request)
    patient_id = int(body.get("patient_id") or existing["patient_id"])
    doctor_id = int(body.get("doctor_id") or existing["doctor_id"])
    if user["role"] == "doctor" and doctor_id != int(user["doctor_id"]):
        return JSONResponse({"ok": False, "error": "A physician can only book on their own schedule."}, status_code=403)
    if user["role"] == "doctor" and not _doctor_can_access_patient(user, patient_id):
        return JSONResponse({"ok": False, "error": "Forbidden patient record."}, status_code=403)
    appt_date = str(body.get("appointment_date") or existing["appointment_date"])
    appt_time = str(body.get("appointment_time") or existing["appointment_time"])
    doc = get_doctor_by_id(doctor_id)
    pat = get_patient_by_id(patient_id)
    duration = int(
        body.get("duration_minutes") or (doc or {}).get("slot_duration_minutes") or 30
    )
    sms_sent = 1 if body.get("sms_sent", existing.get("sms_sent", 1)) else 0
    try:
        pred = (
            predict_noshow(
                patient=pat, appointment_date=appt_date, sms_received=sms_sent, lang=lang
            )
            if pat
            else {
                "probability": existing.get("predicted_noshow_prob"),
                "risk_category": existing.get("risk_category"),
            }
        )
    except ModelUnavailableError:
        pred = {
            "probability": existing.get("predicted_noshow_prob"),
            "risk_category": existing.get("risk_category"),
        }

    ok, err_msg = update_appointment(
        aid,
        {
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "appointment_date": appt_date,
            "appointment_time": appt_time,
            "end_time": calculate_end_time(appt_time, duration),
            "duration_minutes": duration,
            "status": str(body.get("status") or existing["status"]),
            "predicted_noshow_prob": pred["probability"],
            "risk_category": pred["risk_category"],
            "reason_for_visit": str(
                body.get("reason_for_visit") or existing.get("reason_for_visit") or ""
            ),
            "sms_sent": sms_sent,
            "notes": str(body.get("notes") or existing.get("notes") or ""),
        },
    )
    if not ok:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Update error", lang)},
            status_code=400,
        )
    log_audit(
        user["username"],
        "UPDATE_APPT",
        f"Rescheduled/edited appointment #{aid}.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True})


async def api_appointments_reschedule(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    assert user is not None
    aid = int(request.path_params["appt_id"])
    existing = get_appointment_by_id(aid)
    if not existing:
        return JSONResponse({"ok": False, "error": "Appointment not found."}, status_code=404)
    if not _doctor_can_access_appointment(user, existing):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    if existing["status"] not in {"scheduled", "confirmed"}:
        return JSONResponse({"ok": False, "error": "Only active appointments can be rescheduled."}, status_code=409)
    body = await _read_json(request)
    target_date = str(body.get("appointment_date") or "").strip()
    target_time = str(body.get("appointment_time") or "").strip()
    try:
        parsed_date = date.fromisoformat(target_date)
        _minutes_between("00:00", target_time)
    except ValueError:
        return JSONResponse({"ok": False, "error_code": "INVALID_RESCHEDULE_SLOT", "error": "Enter a valid appointment date and time."}, status_code=400)
    if parsed_date < date.today():
        return JSONResponse({"ok": False, "error_code": "PAST_APPOINTMENT_DATE", "error": "Appointments cannot be moved to a past date."}, status_code=400)
    duration = int(existing.get("duration_minutes") or 30)
    ok, error = update_appointment(aid, {
        "patient_id": existing["patient_id"], "doctor_id": existing["doctor_id"],
        "appointment_date": target_date, "appointment_time": target_time,
        "end_time": calculate_end_time(target_time, duration), "duration_minutes": duration,
        "status": existing["status"], "reason_for_visit": existing.get("reason_for_visit"),
        "sms_sent": existing.get("sms_sent", 0), "notes": existing.get("notes"),
        "predicted_noshow_prob": existing.get("predicted_noshow_prob"),
        "risk_category": existing.get("risk_category"),
    })
    if not ok:
        return JSONResponse({"ok": False, "error_code": "RESCHEDULE_CONFLICT", "error": t_db_error(error or "Unable to reschedule", _resolve_lang(request))}, status_code=409)
    log_audit(user["username"], "RESCHEDULE_APPT", f"Rescheduled appointment #{aid} to {target_date} {target_time}.", user_id=user["id"])
    return JSONResponse({"ok": True, "appointment": get_appointment_by_id(aid)})


async def api_appointment_reschedule_request(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"patient"})
    if err:
        return err
    assert user is not None
    appointment_id = int(request.path_params["appt_id"])
    appointment = get_appointment_by_id(appointment_id)
    if not appointment:
        return JSONResponse({"ok": False, "error": "Appointment not found."}, status_code=404)
    if not user.get("patient_id") or int(appointment["patient_id"]) != int(user["patient_id"]):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    if appointment["status"] not in {"scheduled", "confirmed"} or appointment["appointment_date"] < date.today().isoformat():
        return JSONResponse({"ok": False, "error": "Only upcoming active appointments can be changed."}, status_code=409)
    body = await _read_json(request)
    preferred_date = str(body.get("preferred_date") or "").strip() or None
    if preferred_date:
        try:
            parsed = date.fromisoformat(preferred_date)
        except ValueError:
            return JSONResponse({"ok": False, "error_code": "INVALID_PREFERRED_DATE", "error": "Enter a valid preferred date."}, status_code=400)
        if parsed < date.today():
            return JSONResponse({"ok": False, "error_code": "PAST_PREFERRED_DATE", "error": "The preferred date must be today or later."}, status_code=400)
    time_window = str(body.get("preferred_time_of_day") or "any").strip().lower()
    if time_window not in {"any", "morning", "afternoon"}:
        return JSONResponse({"ok": False, "error_code": "INVALID_TIME_WINDOW", "error": "Choose a valid time window."}, status_code=400)
    active_requests = get_waiting_list(status="waiting")
    if any(int(row.get("source_appointment_id") or 0) == appointment_id for row in active_requests):
        return JSONResponse({"ok": False, "error_code": "REQUEST_ALREADY_OPEN", "error": "A reschedule request is already open for this appointment."}, status_code=409)
    try:
        request_id = create_waiting_entry({
            "patient_id": int(user["patient_id"]),
            "doctor_id": int(appointment["doctor_id"]),
            "preferred_specialization": appointment.get("doctor_specialization"),
            "preferred_date": preferred_date,
            "preferred_time_of_day": time_window,
            "priority": "normal",
            "status": "waiting",
            "notes": f"Patient requested to reschedule appointment #{appointment_id}.",
            "source_appointment_id": appointment_id,
        })
    except sqlite3.IntegrityError:
        return JSONResponse({"ok": False, "error_code": "REQUEST_ALREADY_OPEN", "error": "A reschedule request is already open for this appointment."}, status_code=409)
    log_audit(user["username"], "REQUEST_RESCHEDULE", f"Created reschedule request #{request_id} for appointment #{appointment_id}.", user_id=user["id"])
    return JSONResponse({"ok": True, "request_id": request_id}, status_code=201)


async def api_appointments_status(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    aid = int(request.path_params["appt_id"])
    appt = get_appointment_by_id(aid)
    if not appt:
        return JSONResponse(
            {"ok": False, "error": "Appointment not found."}, status_code=404
        )
    if not _doctor_can_access_appointment(user, appt):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)

    body = await _read_json(request)
    new_status = str(body.get("status") or "")
    if new_status not in (
        "scheduled",
        "confirmed",
        "completed",
        "cancelled",
        "no-show",
    ):
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Invalid appointment status.", "حالة الموعد غير صالحة.", lang
                ),
            },
            status_code=400,
        )
    reason = str(body.get("reason") or "Status updated")
    if user["role"] == "patient":
        if appt["patient_id"] != user.get("patient_id") or new_status != "cancelled":
            return JSONResponse(
                {"ok": False, "error": "Forbidden action."}, status_code=403
            )
        try:
            cancel_window = int(get_clinic_settings().get("patient_cancellation_hours", "24"))
            visit_at = datetime.combine(
                date.fromisoformat(appt["appointment_date"]),
                datetime.strptime(appt["appointment_time"], "%H:%M").time(),
            )
        except (TypeError, ValueError):
            return JSONResponse({"ok": False, "error": "Appointment time is invalid; contact the clinic."}, status_code=409)
        if (visit_at - datetime.now()).total_seconds() < cancel_window * 3600:
            return JSONResponse({
                "ok": False, "error_code": "CANCELLATION_WINDOW_CLOSED",
                "error": tr(
                    f"Online cancellation closes {cancel_window} hours before the visit. Contact the clinic for help.",
                    f"يُغلق الإلغاء الإلكتروني قبل الموعد بـ {cancel_window} ساعة. تواصل مع العيادة للمساعدة.", lang,
                ),
            }, status_code=409)
        reason = "Cancelled via Patient Self-Service Portal"
    elif new_status == "cancelled":
        reason = str(body.get("reason") or "").strip()
        if not reason:
            return JSONResponse({"ok": False, "error": tr("A cancellation reason is required.", "سبب الإلغاء مطلوب.", lang)}, status_code=400)
        reason = reason[:250]

    ok = update_appointment_status(aid, new_status, reason)
    if not ok:
        return JSONResponse(
            {
                "ok": False,
                "error": tr("Invalid status transition.", "حالة غير صالحة.", lang),
            },
            status_code=400,
        )
    log_audit(
        user["username"],
        "PATIENT_CANCEL" if user["role"] == "patient" else "STATUS_CHANGE",
        f"Appointment #{aid} -> {new_status} ({reason}).",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True})


async def api_appointment_check_in(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    assert user is not None
    appointment_id = int(request.path_params["appt_id"])
    result, checked_in_at = mark_appointment_arrived(appointment_id, user["id"])
    if result == "not_found":
        return JSONResponse({"ok": False, "error": "Appointment not found."}, status_code=404)
    if result == "already_checked_in":
        return JSONResponse(
            {"ok": False, "error_code": "ALREADY_CHECKED_IN", "checked_in_at": checked_in_at},
            status_code=409,
        )
    if result == "ineligible":
        return JSONResponse(
            {"ok": False, "error_code": "APPOINTMENT_NOT_ACTIVE", "error": "Only scheduled or confirmed appointments can be checked in."},
            status_code=409,
        )
    log_audit(
        user["username"],
        "APPOINTMENT_CHECK_IN",
        f"Checked in appointment #{appointment_id}.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True, "checked_in_at": checked_in_at})


async def api_appointments_delete(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    assert user is not None
    aid = int(request.path_params["appt_id"])
    ok = delete_appointment(aid)
    if ok:
        log_audit(
            user["username"],
            "DELETE_APPT",
            f"Deleted appointment #{aid}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok})


async def api_appointments_history(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist", "patient"})
    if err:
        return err
    lang = _resolve_lang(request)
    aid = int(request.path_params["appt_id"])
    appt = get_appointment_by_id(aid)
    if not appt:
        return JSONResponse({"ok": False, "error": "Appointment not found."}, status_code=404)
    assert user is not None
    if user["role"] == "patient" and int(appt["patient_id"]) != int(user.get("patient_id") or 0):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    if not _doctor_can_access_appointment(user, appt):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    hist = get_appointment_history(aid)
    if appt.get("checked_in_at"):
        hist.append(
            {
                "id": f"checkin-{aid}",
                "appointment_id": aid,
                "old_status": None,
                "new_status": "arrived",
                "changed_at": appt["checked_in_at"],
                "reason": "Patient checked in.",
                "event_type": "check-in",
            }
        )
        hist.sort(key=lambda item: str(item.get("changed_at") or ""), reverse=True)
    if user["role"] == "patient":
        # Patients may see lifecycle changes, but internal staff notes remain private.
        hist = [{key: value for key, value in item.items() if key != "reason"} for item in hist]
    formatted = [
        {
            **h,
            "old_status_label": t_status(h["old_status"], lang)
            if h.get("old_status")
            else "—",
            "new_status_label": t_status(h["new_status"], lang),
        }
        for h in hist
    ]
    return JSONResponse({"ok": True, "history": formatted})


async def api_appointments_pass(request: Request) -> Response:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    aid = int(request.path_params["appt_id"])
    appt = get_appointment_by_id(aid)
    if not appt:
        return JSONResponse({"ok": False, "error": "Not found"}, status_code=404)
    if user["role"] == "patient" and appt["patient_id"] != user.get("patient_id"):
        return JSONResponse({"ok": False, "error": "Forbidden"}, status_code=403)
    if not _doctor_can_access_appointment(user, appt):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    settings = get_clinic_settings()
    html_bytes = build_printable_pass_html(
        appt,
        lang=lang,
        clinic_name=settings.get("clinic_name", "MediOptima Medical Center"),
        clinic_address=settings.get("clinic_address", "1200 Medical Innovation Blvd"),
    )
    return Response(
        html_bytes,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="medioptima_pass_{aid}.html"'
        },
    )


async def api_appointments_ics(request: Request) -> Response:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    aid = int(request.path_params["appt_id"])
    appt = get_appointment_by_id(aid)
    if not appt:
        return JSONResponse({"ok": False, "error": "Not found"}, status_code=404)
    if user["role"] == "patient" and appt["patient_id"] != user.get("patient_id"):
        return JSONResponse({"ok": False, "error": "Forbidden"}, status_code=403)
    if not _doctor_can_access_appointment(user, appt):
        return JSONResponse({"ok": False, "error": "Forbidden appointment."}, status_code=403)
    settings = get_clinic_settings()
    ics_bytes = build_ics_invite(
        appt,
        clinic_name=settings.get("clinic_name", "MediOptima Medical Center"),
        clinic_address=settings.get("clinic_address", "1200 Medical Innovation Blvd"),
    )
    return Response(
        ics_bytes,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="appointment_{aid}.ics"'
        },
    )


async def api_appointments_export(request: Request) -> Response:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    assert user is not None
    rows = _filtered_appointments(request, user)
    export_rows = [
        {
            "ID": a["id"],
            "Date": a["appointment_date"],
            "Time": f"{a['appointment_time']}-{a['end_time']}",
            "Patient": f"{a['patient_first_name']} {a['patient_last_name']}",
            "Phone": a["patient_phone"],
            "Doctor": a["doctor_name"],
            "Specialty": a["doctor_specialization"],
            "Status": a["status"],
            "Risk": a.get("risk_category") or "",
            "Reason": a.get("reason_for_visit") or "",
        }
        for a in rows
    ]
    return _csv_response(
        export_rows, f"clinic_appointments_{datetime.now().strftime('%Y%m%d')}.csv"
    )


async def api_schedule_grid(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    target_str = str(
        request.query_params.get("date") or date.today().strftime("%Y-%m-%d")
    )
    try:
        target_dt = datetime.strptime(target_str, "%Y-%m-%d").date()
    except ValueError:
        target_dt = date.today()
        target_str = target_dt.strftime("%Y-%m-%d")

    day_name = target_dt.strftime("%A")
    doctors = get_doctors()
    day_appts = get_appointments(appointment_date=target_str)
    if user and user["role"] == "doctor":
        doctors = [d for d in doctors if int(d["id"]) == int(user["doctor_id"])]
        day_appts = [a for a in day_appts if int(a["doctor_id"]) == int(user["doctor_id"])]

    lanes = []
    for d in doctors:
        working = [w.strip() for w in d["working_days"].split(",")]
        if day_name not in working:
            continue
        blocks: list[dict[str, Any]] = []
        b_s = (d.get("break_start") or "12:30").strip()
        b_e = (d.get("break_end") or "13:30").strip()
        if b_s and b_e and b_s < b_e:
            blocks.append(
                {
                    "start": b_s,
                    "end": b_e,
                    "type": "break",
                    "label": tr("Break Window", "فترة استراحة", lang),
                }
            )
        for blk in get_blocked_slots(doctor_id=d["id"], blocked_date=target_str):
            blocks.append(
                {
                    "start": blk["start_time"],
                    "end": blk["end_time"],
                    "type": "blocked",
                    "label": blk.get("reason") or tr("Blocked", "محظور", lang),
                }
            )
        for a in day_appts:
            if a["doctor_id"] != d["id"]:
                continue
            blocks.append(
                {
                    "start": a["appointment_time"],
                    "end": a["end_time"],
                    "type": a["status"],
                    "label": f"#{a['id']} {a['patient_first_name']} {a['patient_last_name']} ({t_status(a['status'], lang)})",
                }
            )
        for slot in get_candidate_slots_for_day(d, target_dt):
            blocks.append(
                {
                    "start": slot["start_time"],
                    "end": slot["end_time"],
                    "type": "open",
                    "label": tr("Open Slot", "فترة متاحة", lang),
                }
            )
        lanes.append(
            {
                "doctor_id": d["id"],
                "doctor_name": d["name"],
                "specialty": t_spec(d["specialization"], lang),
                "room_number": d.get("room_number") or "",
                "shift_start": d["start_time"],
                "shift_end": d["end_time"],
                "blocks": blocks,
            }
        )
    return JSONResponse(
        {
            "ok": True,
            "date": target_str,
            "day_label": t_day(day_name, lang),
            "lanes": lanes,
        }
    )


# ---------------------------------------------------------------------------
# AI No-Show Prediction & Audit Endpoints
# ---------------------------------------------------------------------------


async def api_ai_predict(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    if load_model_and_metadata()[0] is None:
        return JSONResponse(
            {"ok": False, "error": tr("The no-show model is unavailable; no prediction was generated.", "نموذج توقع الغياب غير متاح؛ لم يتم إنشاء توقع.", lang)},
            status_code=503,
        )
    client_ip = request.client.host if request.client else "127.0.0.1"
    if not _check_rate_limit(
        client_ip, "ai_predict", max_requests=60, window_seconds=60.0
    ):
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "AI prediction rate limit exceeded. Please wait a moment.",
                    "تجاوزت معدل طلبات التنبؤ بالذكاء الاصطناعي. يرجى الانتظار لحظات.",
                    lang,
                ),
            },
            status_code=429,
        )
    body = await _read_json(request)
    mode = body.get("mode", "existing")
    # SMS is not wired to a delivery provider. The default is therefore no
    # reminder; an explicit value is only a what-if assumption supplied by staff.
    sms = 1 if body.get("sms_received", False) else 0
    appt_date = str(
        body.get("appointment_date")
        or (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    )

    if mode == "existing" and body.get("patient_id"):
        pat = get_patient_by_id(int(body["patient_id"]))
        if not pat:
            return JSONResponse(
                {"ok": False, "error": "Patient not found."}, status_code=404
            )
        if user and not _doctor_can_access_patient(user, int(pat["id"])):
            return JSONResponse({"ok": False, "error": "Forbidden patient record."}, status_code=403)
    else:
        pat = {
            "age": int(body.get("age") or 38),
            "gender": str(body.get("gender") or "F").upper(),
            "hypertension": 1 if body.get("hypertension") else 0,
            "diabetes": 1 if body.get("diabetes") else 0,
            "alcoholism": 1 if body.get("alcoholism") else 0,
            "disability": 1 if body.get("disability") else 0,
            "scholarship": 1 if body.get("scholarship") else 0,
        }

    result = predict_noshow(
        patient=pat, appointment_date=appt_date, sms_received=sms, lang=lang
    )

    # Generate What-If sensitivity across lead days (0, 2, 7, 14, 21, 30)
    today_dt = date.today()
    curve = []
    for d_off in (0, 2, 7, 14, 21, 30):
        sim_date = (today_dt + timedelta(days=d_off)).strftime("%Y-%m-%d")
        sim = predict_noshow(
            patient=pat, appointment_date=sim_date, sms_received=sms, lang=lang
        )
        curve.append(
            {"lead_days": d_off, "prob_pct": round(sim["probability"] * 100, 1)}
        )

    return JSONResponse(
        {
            "ok": True,
            "prediction": {
                **result,
                "prob_pct": round(result["probability"] * 100, 1),
                "risk_label": t_risk(result["risk_category"], lang),
            },
            "curve": curve,
        }
    )


async def api_ai_audit_upcoming(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    if load_model_and_metadata()[0] is None:
        return JSONResponse(
            {"ok": False, "error": tr("The no-show model is unavailable; no predictions were generated.", "نموذج توقع الغياب غير متاح؛ لم يتم إنشاء توقعات.", lang)},
            status_code=503,
        )
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    try:
        days = max(1, min(90, int(payload.get("days", 30)))) if isinstance(payload, dict) else 30
    except (TypeError, ValueError):
        days = 30
    today_str = datetime.now().strftime("%Y-%m-%d")
    end_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    appts = get_appointments()
    if user and user["role"] == "doctor":
        appts = [a for a in appts if int(a["doctor_id"]) == int(user["doctor_id"])]
    upcoming = [
        a
        for a in appts
        if today_str <= str(a["appointment_date"]) <= end_date
        and a["status"] in ("scheduled", "confirmed")
    ]

    def _run_batch() -> list[dict[str, Any]]:
        rows = []
        for a in upcoming:
            pat = get_patient_by_id(a["patient_id"])
            if not pat:
                continue
            res = predict_noshow(
                patient=pat,
                appointment_date=a["appointment_date"],
                scheduled_date=today_str,
                sms_received=int(a.get("sms_sent") or 0),
                lang=lang,
            )
            update_appointment_prediction_and_sms(
                a["id"],
                predicted_noshow_prob=res["probability"],
                risk_category=res["risk_category"],
                sms_sent=int(a.get("sms_sent") or 0),
            )
            rows.append(
                {
                    "id": a["id"],
                    "date": a["appointment_date"],
                    "time": a["appointment_time"],
                    "status": a["status"],
                    "patient": f"{a['patient_first_name']} {a['patient_last_name']}",
                    "patient_phone": pat.get("phone", ""),
                    "doctor": a["doctor_name"],
                    "sms_sent": int(a.get("sms_sent") or 0),
                    "risk_category": res["risk_category"],
                    "risk_label": t_risk(res["risk_category"], lang),
                    "probability": res["probability"],
                    "prob_pct": f"{res['probability'] * 100:.0f}%",
                    "factors": res["factors"],
                    "contributions": res["contributions"],
                }
            )
        return sorted(
            rows, key=lambda r: float(r["prob_pct"].rstrip("%")), reverse=True
        )

    rows = await run_in_threadpool(_run_batch)
    _, metadata = load_model_and_metadata()
    settings = get_clinic_settings()
    try:
        high_risk_threshold = float(settings.get("high_risk_threshold", "0.55") or 0.55)
    except (TypeError, ValueError):
        high_risk_threshold = 0.55
    return JSONResponse(
        {
            "ok": True,
            "audit": rows,
            "days": days,
            "high_risk_threshold": high_risk_threshold,
            "model_evidence": {
                "model_type": (metadata or {}).get("model_type"),
                "model_artifact_sha256": (metadata or {}).get("model_sha256"),
                "dataset_name": (metadata or {}).get("dataset_name"),
                "training_timestamp": (metadata or {}).get("training_timestamp"),
                "total_samples": (metadata or {}).get("total_samples"),
                "split_method": (metadata or {}).get("split_method"),
                "patient_group_overlap": (metadata or {}).get("patient_group_overlap"),
                "classification_threshold": (metadata or {}).get("classification_threshold"),
                "test_metrics": (metadata or {}).get("test_metrics", {}),
                "no_show_base_rate": (metadata or {}).get("no_show_base_rate"),
                "subgroup_metrics": (metadata or {}).get("subgroup_metrics", {}),
            },
        }
    )


async def api_ai_send_sms(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    return JSONResponse(
        {"ok": False, "error": "SMS delivery is not configured; no message was sent."},
        status_code=501,
    )


# ---------------------------------------------------------------------------
# Waiting Time & Live Queue Endpoints
# ---------------------------------------------------------------------------


async def api_waiting_estimate(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    body = await _read_json(request)
    did = int(body.get("doctor_id") or 0)
    if user and user["role"] == "doctor":
        did = int(user["doctor_id"])
    appt_date = str(body.get("appointment_date") or date.today().strftime("%Y-%m-%d"))
    appt_time = str(body.get("appointment_time") or "10:00")
    aid = int(body["appointment_id"]) if body.get("appointment_id") else None
    est = calculate_waiting_time(
        did, appt_date, appt_time, appointment_id=aid, lang=lang
    )
    return JSONResponse(
        {
            "ok": True,
            "estimate": {
                **est,
                "wait_label": t_plural_ar(
                    est["estimated_wait_minutes"],
                    "دقيقة",
                    "دقيقتان",
                    "دقائق",
                    "min",
                    "mins",
                    lang,
                ),
            },
        }
    )


async def api_waiting_queue(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "doctor", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    did = int(request.query_params.get("doctor_id") or 0) or None
    if user and user["role"] == "doctor":
        did = int(user["doctor_id"])
    q_date = str(request.query_params.get("date") or date.today().strftime("%Y-%m-%d"))
    appts = get_appointments(appointment_date=q_date, doctor_id=did)
    active = [a for a in appts if a["status"] in ("scheduled", "confirmed")]
    queue = []
    for a in active:
        est = calculate_waiting_time(
            a["doctor_id"],
            q_date,
            a["appointment_time"],
            appointment_id=a["id"],
            lang=lang,
        )
        queue.append(
            {
                "id": a["id"],
                "patient": f"{a['patient_first_name']} {a['patient_last_name']}",
                "doctor": a["doctor_name"],
                "time": a["appointment_time"],
                "status": a["status"],
                "status_label": t_status(a["status"], lang),
                "patients_ahead": est["patients_ahead"],
                "est_wait": est["estimated_wait_minutes"],
                "est_wait_label": t_plural_ar(
                    est["estimated_wait_minutes"],
                    "دقيقة",
                    "دقيقتان",
                    "دقائق",
                    "min",
                    "mins",
                    lang,
                ),
                "expected_call": est["expected_call_time"],
            }
        )
    return JSONResponse({"ok": True, "queue": queue})


# ---------------------------------------------------------------------------
# Slot Optimizer, Cancellation Backfill & Waiting List Endpoints
# ---------------------------------------------------------------------------


async def api_optimizer_recommend(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    body = await _read_json(request)
    doctor_id = int(body.get("doctor_id") or 0)
    doc = get_doctor_by_id(doctor_id)
    if not doc:
        return JSONResponse(
            {"ok": False, "error": "Doctor not found."}, status_code=404
        )

    patient_id = (
        int(user["patient_id"])
        if user["role"] == "patient" and user.get("patient_id")
        else int(body.get("patient_id") or 0)
    )
    pat = get_patient_by_id(patient_id) if patient_id else None
    pref_date_str = str(
        body.get("preferred_date")
        or (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
    )
    pref_date = datetime.strptime(pref_date_str, "%Y-%m-%d").date()
    pref_tod = str(body.get("preferred_time_of_day") or "any")
    pref_time = str(body.get("preferred_time") or "").strip() or None
    horizon = max(1, min(14, int(body.get("horizon_days") or 5)))

    all_slots: list[dict[str, Any]] = []
    for offset in range(horizon):
        chk_date = pref_date + timedelta(days=offset)
        if chk_date < date.today():
            continue
        day_slots = get_candidate_slots_for_day(doc, chk_date)
        existing_day = get_appointments(
            appointment_date=chk_date.strftime("%Y-%m-%d"), doctor_id=doctor_id
        )
        ranked = rank_slots(
            day_slots,
            preferred_date=pref_date,
            preferred_time_of_day=pref_tod,
            existing_day_appointments=existing_day,
            preferred_time=pref_time,
            lang=lang,
        )
        all_slots.extend(ranked)

    # Keep a modest shortlist for personalization so the patient-specific model
    # can refine ranking without evaluating every possible slot in the horizon.
    all_slots.sort(key=lambda x: x["score"], reverse=True)
    top_slots = []
    for s in all_slots[:40]:
        try:
            risk_info = (
                predict_noshow(
                    patient=pat, appointment_date=s["date"], sms_received=0, lang=lang
                )
                if pat
                else {"probability": None, "risk_category": None}
            )
        except ModelUnavailableError:
            risk_info = {"probability": None, "risk_category": None}
        # A bounded, explainable nudge: prefer slots where this patient's
        # estimated attendance probability is higher. Staff/patients still
        # choose and confirm the appointment; this never takes an action.
        probability = risk_info["probability"]
        risk_adjustment = round((1 - probability) * 10) if probability is not None else 0
        top_slots.append(
            {
                **s,
                "base_score": s["score"],
                "risk_adjustment": risk_adjustment,
                "score": s["score"] + risk_adjustment,
                "score_explanation": (
                    "Availability and preference fit, with a small attendance-likelihood adjustment"
                    if probability is not None
                    else "Availability and preference fit; patient-specific estimate unavailable"
                ),
                "tod_label": t_tod(s.get("time_of_day") or "morning", lang),
                "risk_category": risk_info["risk_category"],
                "risk_label": t_risk(risk_info["risk_category"], lang),
                "noshow_pct": (
                    f"{risk_info['probability'] * 100:.0f}%"
                    if risk_info["probability"] is not None
                    else "—"
                ),
            }
        )
    top_slots.sort(key=lambda x: x["score"], reverse=True)
    top_slots = top_slots[:12]
    return JSONResponse({"ok": True, "slots": top_slots})


async def api_optimizer_backfill(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    lang = _resolve_lang(request)
    open_slots = get_open_cancelled_slots()
    enriched = []
    for slot in open_slots:
        cands = find_backfill_candidates_for_slot(
            slot["doctor_id"], slot["appointment_date"], slot["appointment_time"]
        )
        enriched.append(
            {
                **slot,
                "specialty_label": t_spec(slot["doctor_specialization"], lang),
                "candidates": [
                    {
                        **c,
                        "patient_name": f"{c['patient_first_name']} {c['patient_last_name']}",
                        "priority_label": t_priority(c["priority"], lang),
                    }
                    for c in cands[:5]
                ],
            }
        )
    return JSONResponse({"ok": True, "open_slots": enriched})


async def api_optimizer_allocate(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    body = await _read_json(request)
    doc_id = int(body.get("doctor_id") or 0)
    pat_id = int(body.get("patient_id") or 0)
    wait_id = int(body.get("waiting_id") or body.get("waitlist_id") or 0)
    appt_date = str(body.get("appointment_date") or "")
    appt_time = str(body.get("appointment_time") or "")
    duration = int(body.get("duration_minutes") or 30)

    pat = get_patient_by_id(pat_id)
    doc = get_doctor_by_id(doc_id)
    if not pat or not doc:
        return JSONResponse(
            {"ok": False, "error": "Invalid patient or doctor."}, status_code=400
        )

    try:
        pred = predict_noshow(
            patient=pat, appointment_date=appt_date, sms_received=0, lang=lang
        )
    except ModelUnavailableError:
        pred = {"probability": None, "risk_category": None}
    new_id, err_msg = create_appointment(
        {
            "patient_id": pat_id,
            "doctor_id": doc_id,
            "appointment_date": appt_date,
            "appointment_time": appt_time,
            "end_time": calculate_end_time(appt_time, duration),
            "duration_minutes": duration,
            "status": "confirmed",
            "predicted_noshow_prob": pred["probability"],
            "risk_category": pred["risk_category"],
            "reason_for_visit": tr(
                "Waitlist Cancellation Backfill", "تسكين تعويضي من قائمة الانتظار", lang
            ),
            "sms_sent": 0,
            "notes": f"Backfilled from waitlist #{wait_id}",
        }
    )
    if not new_id:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Allocation failed", lang)},
            status_code=400,
        )
    if wait_id:
        update_waiting_status(wait_id, "matched")
    log_audit(
        user["username"],
        "BACKFILL_SLOT",
        f"Allocated cancelled slot {appt_date} {appt_time} with {doc['name']} to {pat['first_name']} {pat['last_name']} (Appt #{new_id}).",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True, "appointment_id": new_id})


async def api_waitlist_list(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    status_filter = request.query_params.get("status", "waiting")
    rows = get_waiting_list(status=status_filter)
    if user["role"] == "patient" and user.get("patient_id"):
        rows = [w for w in rows if w["patient_id"] == user["patient_id"]]
        private_patient_fields = {"scholarship", "hypertension", "diabetes", "alcoholism", "disability"}
        rows = [{key: value for key, value in row.items() if key not in private_patient_fields} for row in rows]
    formatted = [
        {
            **w,
            "patient_name": f"{w['patient_first_name']} {w['patient_last_name']}",
            "priority_label": t_priority(w["priority"], lang),
            "status_label": t_status(w["status"], lang),
            "specialty_label": t_spec(w.get("preferred_specialization") or "Any", lang)
            if w.get("preferred_specialization")
            else tr("Any Specialty", "أي تخصص", lang),
        }
        for w in rows
    ]
    return JSONResponse({"ok": True, "waitlist": formatted})


async def api_waitlist_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    body = await _read_json(request)
    patient_id = (
        int(user["patient_id"])
        if user["role"] == "patient" and user.get("patient_id")
        else int(body.get("patient_id") or 0)
    )
    if not patient_id:
        return JSONResponse(
            {"ok": False, "error": "Patient is required."}, status_code=400
        )

    wid = create_waiting_entry(
        {
            "patient_id": patient_id,
            "doctor_id": int(body["doctor_id"])
            if body.get("doctor_id")
            else (
                int(body["preferred_doctor_id"])
                if body.get("preferred_doctor_id")
                else None
            ),
            "preferred_doctor_id": int(body["preferred_doctor_id"])
            if body.get("preferred_doctor_id")
            else (int(body["doctor_id"]) if body.get("doctor_id") else None),
            "preferred_specialization": str(
                body.get("preferred_specialization") or ""
            ).strip()
            or None,
            "preferred_date": str(body.get("preferred_date") or "").strip() or None,
            "preferred_time_of_day": str(body.get("preferred_time_of_day") or "any"),
            "priority": str(body.get("priority") or "normal"),
            "notes": str(body.get("notes") or "").strip(),
        }
    )
    log_audit(
        user["username"],
        "JOIN_WAITLIST",
        f"Added waiting list entry #{wid}.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True, "id": wid})


async def api_waitlist_delete(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin", "receptionist", "patient"})
    if err:
        return err
    assert user is not None
    wid = int(request.path_params["waiting_id"])
    if user["role"] == "patient":
        entry = next(
            (row for row in get_waiting_list(status="All") if int(row["id"]) == wid),
            None,
        )
        if not entry or int(entry["patient_id"]) != int(user["patient_id"]):
            return JSONResponse(
                {"ok": False, "error": "Forbidden waiting-list entry."},
                status_code=403,
            )
    ok = delete_waiting_entry(wid)
    if ok:
        log_audit(
            user["username"],
            "DELETE_WAITLIST",
            f"Removed waitlist entry #{wid}.",
            user_id=user["id"],
        )
    return JSONResponse({"ok": ok})


# ---------------------------------------------------------------------------
# Admin Governance, RBAC Lifecycle, Audit, Clinic Policy & Backup Endpoints
# ---------------------------------------------------------------------------


async def api_admin_users_list(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin"})
    if err:
        return err
    lang = _resolve_lang(request)
    users = [{**u, "role_label": t_role(u["role"], lang)} for u in get_users()]
    return JSONResponse({"ok": True, "users": users})


async def api_admin_users_create(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    body = await _read_json(request)
    ok, err_msg, uid = create_user(
        username=str(body.get("username") or "").strip(),
        password=str(body.get("password") or ""),
        full_name=str(body.get("full_name") or "").strip(),
        role=str(body.get("role") or "receptionist"),
        doctor_id=int(body["doctor_id"]) if body.get("doctor_id") else None,
        patient_id=int(body["patient_id"]) if body.get("patient_id") else None,
        email=str(body.get("email") or "").strip(),
        phone=str(body.get("phone") or "").strip(),
    )
    if not ok:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Create user failed", lang)},
            status_code=400,
        )
    log_audit(
        user["username"],
        "CREATE_USER",
        f"Created account '{body.get('username')}'.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True, "id": uid})


async def api_admin_users_patch(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    target_id = int(request.path_params["user_id"])
    body = await _read_json(request)
    if target_id == user["id"]:
        if body.get("is_active") is False:
            return JSONResponse(
                {
                    "ok": False,
                    "error": tr(
                        "Cannot suspend your own active admin account.",
                        "لا يمكنك إيقاف حسابك الإداري الحالي.",
                        lang,
                    ),
                },
                status_code=400,
            )
        if body.get("role") and body.get("role") != "admin":
            return JSONResponse(
                {
                    "ok": False,
                    "error": tr(
                        "Cannot demote your own active admin account.",
                        "لا يمكنك تغيير دور حسابك الإداري الحالي.",
                        lang,
                    ),
                },
                status_code=400,
            )
    ok, err_msg = update_user_account(
        target_id,
        role=body.get("role"),
        is_active=body.get("is_active"),
        full_name=body.get("full_name"),
    )
    if not ok:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Failed", lang)},
            status_code=400,
        )
    log_audit(
        user["username"],
        "UPDATE_USER",
        f"Updated account #{target_id} permissions/status.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True})


async def api_admin_users_reset_pw(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    target_id = int(request.path_params["user_id"])
    body = await _read_json(request)
    ok, err_msg = reset_user_password(target_id, str(body.get("new_password") or ""))
    if not ok:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Reset failed", lang)},
            status_code=400,
        )
    log_audit(
        user["username"],
        "RESET_PASSWORD",
        f"Reset password for user #{target_id}.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True})


async def api_admin_users_delete(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    target_id = int(request.path_params["user_id"])
    if target_id == user["id"]:
        return JSONResponse(
            {
                "ok": False,
                "error": tr(
                    "Cannot delete your own active session account.",
                    "لا يمكنك حذف حسابك أثناء تسجيل الدخول.",
                    lang,
                ),
            },
            status_code=400,
        )
    ok, err_msg = delete_user_account(target_id)
    if not ok:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Delete failed", lang)},
            status_code=400,
        )
    log_audit(
        user["username"],
        "DELETE_USER",
        f"Deleted user account #{target_id}.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True})


async def api_admin_audit_logs(request: Request) -> JSONResponse:
    _, err = _require_roles(request, {"admin"})
    if err:
        return err
    lang = _resolve_lang(request)
    action_filter = str(request.query_params.get("action") or "").strip() or None
    q = str(request.query_params.get("q") or "").strip() or None
    logs = get_audit_logs(limit=150, action_filter=action_filter, search_term=q)
    formatted = [
        {**entry, "action_label": t_audit_action(entry["action"], lang)}
        for entry in logs
    ]
    return JSONResponse({"ok": True, "logs": formatted})


async def api_admin_audit_export(request: Request) -> Response:
    _, err = _require_roles(request, {"admin"})
    if err:
        return err
    action_filter = str(request.query_params.get("action") or "").strip() or None
    q = str(request.query_params.get("q") or "").strip() or None
    rows = get_audit_logs(limit=1000, action_filter=action_filter, search_term=q)
    export_rows = [
        {
            "created_at": entry.get("created_at", ""),
            "username": entry.get("username", ""),
            "action": entry.get("action", ""),
            "details": entry.get("details", ""),
        }
        for entry in rows
    ]
    return _csv_response(export_rows, "clinic_audit_log.csv")


async def api_admin_settings_update(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    lang = _resolve_lang(request)
    body = await _read_json(request)
    allowed_keys = {
        "clinic_name",
        "clinic_name_ar",
        "clinic_tagline",
        "clinic_tagline_ar",
        "clinic_phone",
        "clinic_address",
        "currency",
        "consultation_fee",
        "patient_cancellation_hours",
        "invoice_number_prefix",
        "high_risk_threshold",
        "auto_sms_enabled",
        "seo_keywords",
    }
    updates = {k: str(v) for k, v in body.items() if k in allowed_keys}
    if "high_risk_threshold" in updates:
        try:
            threshold = float(updates["high_risk_threshold"])
        except (TypeError, ValueError):
            threshold = float("nan")
        if not math.isfinite(threshold) or not 0.05 <= threshold <= 0.95:
            return JSONResponse(
                {"ok": False, "error": tr(
                    "The risk threshold must be between 0.05 and 0.95.",
                    "يجب أن تكون عتبة المخاطر بين 0.05 و0.95.", lang
                )}, status_code=400
            )
    if "consultation_fee" in updates:
        try:
            fee_value = float(updates["consultation_fee"])
        except (TypeError, ValueError):
            fee_value = float("nan")
        if not math.isfinite(fee_value) or fee_value < 0:
            return JSONResponse(
                {"ok": False, "error": tr(
                    "The consultation fee must be a non-negative number.",
                    "يجب أن تكون رسوم الاستشارة رقمًا غير سالب.", lang
                )}, status_code=400
            )
    if "patient_cancellation_hours" in updates:
        try:
            cancellation_hours = int(updates["patient_cancellation_hours"])
        except (TypeError, ValueError):
            cancellation_hours = -1
        if not 0 <= cancellation_hours <= 720:
            return JSONResponse({"ok": False, "error_code": "INVALID_CANCELLATION_WINDOW", "error": tr(
                "The patient cancellation window must be between 0 and 720 hours.",
                "يجب أن تكون مهلة إلغاء المريض بين صفر و720 ساعة.", lang
            )}, status_code=400)
        updates["patient_cancellation_hours"] = str(cancellation_hours)
    if "invoice_number_prefix" in updates:
        prefix = updates["invoice_number_prefix"].strip().upper()
        if not 1 <= len(prefix) <= 12 or not prefix.replace("-", "").isalnum():
            return JSONResponse({"ok": False, "error_code": "INVALID_INVOICE_PREFIX", "error": tr(
                "Invoice prefix must contain 1 to 12 letters, numbers, or hyphens.",
                "يجب أن تتكون بادئة الفاتورة من 1 إلى 12 حرفًا أو رقمًا أو شرطة.", lang
            )}, status_code=400)
        updates["invoice_number_prefix"] = prefix
    if "currency" in updates:
        updates["currency"] = updates["currency"].upper()
        if updates["currency"] not in {"EGP", "USD", "SAR"}:
            return JSONResponse({"ok": False, "error": tr("Choose EGP, USD, or SAR as the clinic currency.", "اختر الجنيه المصري أو الدولار أو الريال كعملة للعيادة.", lang)}, status_code=400)
    if str(body.get("auto_sms_enabled", "0")).lower() in ("1", "true", "yes"):
        return JSONResponse(
            {"ok": False, "error": tr(
                "SMS delivery cannot be enabled until a provider is configured.",
                "لا يمكن تفعيل الرسائل النصية قبل إعداد مزود إرسال.", lang
            )}, status_code=501
        )
    ok, err_msg = update_clinic_settings(updates)
    if not ok:
        return JSONResponse(
            {"ok": False, "error": t_db_error(err_msg or "Save error", lang)},
            status_code=400,
        )
    log_audit(
        user["username"],
        "UPDATE_SETTINGS",
        "Updated clinic policy, SEO & billing settings.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True, "settings": get_clinic_settings()})


async def api_admin_backup_db(request: Request) -> Response:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    log_audit(
        user["username"],
        "DB_BACKUP",
        "Downloaded full SQLite clinic backup.",
        user_id=user["id"],
    )
    return FileResponse(
        DB_PATH,
        media_type="application/octet-stream",
        filename=f"medioptima_clinic_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.db",
    )


async def api_admin_reset_demo(request: Request) -> JSONResponse:
    user, err = _require_roles(request, {"admin"})
    if err:
        return err
    assert user is not None
    reset_demo_data()
    seed_default_users_if_empty()
    log_audit(
        user["username"],
        "RESET_DEMO",
        "Reset clinic database to clean baseline demo state.",
        user_id=user["id"],
    )
    return JSONResponse({"ok": True})


# ---------------------------------------------------------------------------
# ASGI Routes & Middleware Assembly
# ---------------------------------------------------------------------------

routes = [
    Route("/healthz", lambda request: JSONResponse({"ok": True}), methods=["GET"]),
    Route("/", page_index, methods=["GET"]),
    Route("/robots.txt", root_robots, methods=["GET"]),
    Route("/sitemap.xml", root_sitemap, methods=["GET"]),
    Route("/api/bootstrap", api_bootstrap, methods=["GET"]),
    Route("/api/lang", api_set_lang, methods=["POST"]),
    Route("/api/auth/login", api_login, methods=["POST"]),
    Route("/api/auth/demo-login", api_demo_login, methods=["POST"]),
    Route("/api/auth/local-workspace", api_demo_login, methods=["POST"]),
    Route("/api/auth/signup", api_signup, methods=["POST"]),
    Route("/api/auth/logout", api_logout, methods=["POST"]),
    Route("/api/dashboard", api_dashboard, methods=["GET"]),
    Route("/api/dashboard/bulk-sms", api_dashboard_bulk_sms, methods=["POST"]),
    Route("/api/patients", api_patients_list, methods=["GET"]),
    Route("/api/patients", api_patients_create, methods=["POST"]),
    Route("/api/patients/possible-duplicates", api_patients_possible_duplicates, methods=["POST"]),
    Route("/api/patients/{patient_id:int}/profile", api_patient_profile, methods=["GET"]),
    Route("/api/patients/export.csv", api_patients_export, methods=["GET"]),
    Route("/api/patients/{patient_id:int}", api_patients_update, methods=["PUT"]),
    Route("/api/patients/{patient_id:int}", api_patients_delete, methods=["DELETE"]),
    Route(
        "/api/patients/{patient_id:int}/history", api_patients_history, methods=["GET"]
    ),
    Route("/api/doctors", api_doctors_list, methods=["GET"]),
    Route("/api/doctors", api_doctors_create, methods=["POST"]),
    Route("/api/doctors/{doctor_id:int}/profile", api_doctor_profile, methods=["GET"]),
    Route("/api/doctors/{doctor_id:int}", api_doctors_update, methods=["PUT"]),
    Route("/api/doctors/{doctor_id:int}", api_doctors_delete, methods=["DELETE"]),
    Route("/api/doctors/{doctor_id:int}/delay", api_doctors_delay, methods=["PATCH"]),
    Route("/api/doctors/blocked-slots", api_blocked_create, methods=["POST"]),
    Route(
        "/api/doctors/blocked-slots/{slot_id:int}",
        api_blocked_delete,
        methods=["DELETE"],
    ),
    Route("/api/appointments", api_appointments_list, methods=["GET"]),
    Route("/api/appointments", api_appointments_create, methods=["POST"]),
    Route("/api/appointments/{appt_id:int}/check-in", api_appointment_check_in, methods=["POST"]),
    Route("/api/invoices", api_invoices_list, methods=["GET"]),
    Route("/api/billing/cash-summary", api_cash_collection_summary, methods=["GET"]),
    Route("/api/invoices", api_invoice_create, methods=["POST"]),
    Route("/api/invoices/{invoice_id:int}", api_invoice_detail, methods=["GET"]),
    Route("/api/invoices/{invoice_id:int}/payments", api_invoice_payment, methods=["POST"]),
    Route("/api/invoices/{invoice_id:int}/payments/{payment_id:int}/reverse", api_invoice_payment_reverse, methods=["POST"]),
    Route("/api/invoices/{invoice_id:int}/void", api_invoice_void, methods=["POST"]),
    Route("/api/appointments/export.csv", api_appointments_export, methods=["GET"]),
    Route("/api/appointments/schedule-grid", api_schedule_grid, methods=["GET"]),
    Route("/api/appointments/{appt_id:int}", api_appointments_update, methods=["PUT"]),
    Route(
        "/api/appointments/{appt_id:int}", api_appointments_delete, methods=["DELETE"]
    ),
    Route(
        "/api/appointments/{appt_id:int}/status",
        api_appointments_status,
        methods=["PATCH"],
    ),
    Route("/api/appointments/{appt_id:int}/reschedule", api_appointments_reschedule, methods=["POST"]),
    Route("/api/appointments/{appt_id:int}/reschedule-request", api_appointment_reschedule_request, methods=["POST"]),
    Route(
        "/api/appointments/{appt_id:int}/history",
        api_appointments_history,
        methods=["GET"],
    ),
    Route(
        "/api/appointments/{appt_id:int}/pass.html",
        api_appointments_pass,
        methods=["GET"],
    ),
    Route(
        "/api/appointments/{appt_id:int}/invite.ics",
        api_appointments_ics,
        methods=["GET"],
    ),
    Route("/api/ai/predict", api_ai_predict, methods=["POST"]),
    Route("/api/ai/audit-upcoming", api_ai_audit_upcoming, methods=["POST"]),
    Route("/api/ai/send-sms/{appt_id:int}", api_ai_send_sms, methods=["POST"]),
    Route("/api/waiting/estimate", api_waiting_estimate, methods=["POST"]),
    Route("/api/waiting/queue", api_waiting_queue, methods=["GET"]),
    Route("/api/optimizer/recommend", api_optimizer_recommend, methods=["POST"]),
    Route("/api/optimizer/backfill", api_optimizer_backfill, methods=["GET"]),
    Route("/api/optimizer/backfill/allocate", api_optimizer_allocate, methods=["POST"]),
    Route("/api/waitlist", api_waitlist_list, methods=["GET"]),
    Route("/api/waitlist", api_waitlist_create, methods=["POST"]),
    Route("/api/waitlist/{waiting_id:int}", api_waitlist_delete, methods=["DELETE"]),
    Route("/api/admin/users", api_admin_users_list, methods=["GET"]),
    Route("/api/admin/users", api_admin_users_create, methods=["POST"]),
    Route("/api/admin/users/{user_id:int}", api_admin_users_patch, methods=["PATCH"]),
    Route("/api/admin/users/{user_id:int}", api_admin_users_delete, methods=["DELETE"]),
    Route(
        "/api/admin/users/{user_id:int}/reset-password",
        api_admin_users_reset_pw,
        methods=["POST"],
    ),
    Route("/api/admin/audit-logs", api_admin_audit_logs, methods=["GET"]),
    Route("/api/admin/audit-logs/export.csv", api_admin_audit_export, methods=["GET"]),
    Route("/api/admin/settings", api_admin_settings_update, methods=["PUT"]),
    Route("/api/admin/backup.db", api_admin_backup_db, methods=["GET"]),
    Route("/api/admin/reset-demo", api_admin_reset_demo, methods=["POST"]),
    Mount(
        "/static", app=StaticFiles(directory=str(BASE_DIR / "static")), name="static"
    ),
]


class SecurityHeadersMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: Any) -> None:
            if message["type"] == "http.response.start":
                headers = dict(message.get("headers", []))
                extra_headers = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"x-xss-protection", b"1; mode=block"),
                    (
                        b"permissions-policy",
                        b"camera=(), microphone=(), geolocation=()",
                    ),
                ]
                for k, v in extra_headers:
                    if k not in headers:
                        message["headers"].append((k, v))
            await send(message)

        await self.app(scope, receive, send_wrapper)


class SameSiteOriginMiddleware:
    """Reject cross-origin browser mutations to cookie-authenticated API routes."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.allowed_origins = {
            item.strip().rstrip("/")
            for item in os.environ.get("MEDIOPTIMA_ALLOWED_ORIGINS", "").split(",")
            if item.strip()
        }

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http" and scope.get("path", "").startswith("/api/") and scope.get("method") in {"POST", "PUT", "PATCH", "DELETE"}:
            headers = {key.decode("latin1").lower(): value.decode("latin1") for key, value in scope.get("headers", [])}
            origin = headers.get("origin", "").rstrip("/")
            if origin and self.allowed_origins and origin not in self.allowed_origins:
                response = JSONResponse({"ok": False, "error": "Cross-origin request blocked."}, status_code=403)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


class RequestIdMiddleware:
    """Echo a bounded request correlation ID without logging request contents."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {
            key.decode("latin1").lower(): value.decode("latin1")
            for key, value in scope.get("headers", [])
        }
        supplied = headers.get("x-request-id", "")
        request_id = supplied if re.fullmatch(r"[A-Za-z0-9._-]{1,80}", supplied) else secrets.token_hex(12)
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_request_id(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                response_headers = list(message.get("headers", []))
                response_headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": response_headers}
            await send(message)

        await self.app(scope, receive, send_with_request_id)


app = Starlette(debug=False, routes=routes, lifespan=lifespan)
is_prod = os.environ.get("PRODUCTION", "").lower() in ("1", "true", "yes")
if is_prod and not os.environ.get("MEDIOPTIMA_ALLOWED_ORIGINS", "").strip():
    raise RuntimeError("MEDIOPTIMA_ALLOWED_ORIGINS must be configured in production.")
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(SameSiteOriginMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=_get_session_secret(),
    session_cookie="medioptima_session",
    max_age=60 * 60 * 24 * 7,
    same_site="lax",
    https_only=is_prod,
)
app.add_middleware(RequestIdMiddleware)
