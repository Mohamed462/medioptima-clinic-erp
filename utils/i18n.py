"""
Bilingual Internationalization (i18n) & Localization Module (English / Arabic RTL).
Keeps backend/database canonical keys in English while translating 100% of the UI,
metrics, charts, statuses, clinical terms, and validation messages into natural Arabic
when Arabic mode is selected.
"""

from __future__ import annotations

import re

try:
    import streamlit as st
    from streamlit.runtime.scriptrunner import get_script_run_ctx
except ImportError:  # The ASGI product does not require Streamlit.
    st = None

    def get_script_run_ctx():
        return None

SUPPORTED_LANGS = ("ar", "en")

STATUS_AR = {
    "scheduled": "مجدول",
    "confirmed": "مؤكد",
    "arrived": "وصل",
    "completed": "مكتمل",
    "cancelled": "ملغي",
    "no-show": "لم يحضر",
}

RISK_AR = {
    "Low": "منخفض",
    "Medium": "متوسط",
    "High": "مرتفع",
    "Unrated": "غير مصنف",
}

DAY_AR = {
    "Monday": "الإثنين",
    "Tuesday": "الثلاثاء",
    "Wednesday": "الأربعاء",
    "Thursday": "الخميس",
    "Friday": "الجمعة",
    "Saturday": "السبت",
    "Sunday": "الأحد",
}

SPEC_AR = {
    "General Practice": "طب عام",
    "Cardiology": "طب القلب",
    "Pediatrics": "طب الأطفال",
    "Dermatology": "الأمراض الجلدية",
    "Orthopedics": "جراحة العظام",
    "Neurology": "طب الأعصاب",
    "Ophthalmology": "طب العيون",
    "Psychiatry": "الطب النفسي",
    "Endocrinology": "الغدد الصماء",
}

GENDER_AR = {
    "F": "أنثى",
    "M": "ذكر",
    "Female": "أنثى",
    "Male": "ذكر",
    "Other": "أخرى",
}

PRIORITY_AR = {
    "urgent": "عاجل",
    "normal": "عادي",
    "flexible": "مرن",
}

TOD_AR = {
    "any": "أي وقت",
    "morning": "صباحاً",
    "afternoon": "مساءً",
}

ROLE_AR = {
    "admin": "المدير الإداري (Admin)",
    "doctor": "الطبيب (Doctor)",
    "receptionist": "موظف الاستقبال (Receptionist)",
    "patient": "المريض (Patient)",
}


def is_in_streamlit() -> bool:
    """Returns True only when executing inside an active Streamlit ScriptRunContext."""
    return st is not None and get_script_run_ctx() is not None


def init_lang(default: str = "ar") -> str:
    """Initializes session language from query params or session state."""
    if not is_in_streamlit():
        return default
    qp_lang = st.query_params.get("lang")
    if "lang" not in st.session_state:
        st.session_state["lang"] = qp_lang if qp_lang in SUPPORTED_LANGS else default
    elif qp_lang and qp_lang in SUPPORTED_LANGS and qp_lang != st.session_state["lang"]:
        st.session_state["lang"] = qp_lang
    return st.session_state["lang"]


def get_lang() -> str:
    """Returns active UI language ('ar' or 'en'). Defaults to 'en' in bare unit tests."""
    if not is_in_streamlit():
        return "en"
    lang = st.session_state.get("lang")
    return lang if lang in SUPPORTED_LANGS else init_lang()


def is_rtl(lang: str | None = None) -> bool:
    """Returns True when active language uses right-to-left layout."""
    active = lang or get_lang()
    return active == "ar"


def tr(en: str, ar: str, lang: str | None = None) -> str:
    """Returns the localized text for the active language."""
    active = lang or get_lang()
    return ar if active == "ar" else en


def t_status(status: str | None, lang: str | None = None) -> str:
    raw = (status or "scheduled").strip().lower()
    if (lang or get_lang()) == "ar":
        return STATUS_AR.get(raw, raw)
    return raw.capitalize()


def t_risk(risk: str | None, lang: str | None = None) -> str:
    raw = risk or "Unrated"
    if (lang or get_lang()) == "ar":
        return RISK_AR.get(raw, raw)
    return raw


def t_day(day: str, lang: str | None = None) -> str:
    clean = day.strip()
    if (lang or get_lang()) == "ar":
        return DAY_AR.get(clean, clean)
    return clean


def t_days(days_csv: str, lang: str | None = None) -> str:
    parts = [d.strip() for d in days_csv.split(",") if d.strip()]
    if (lang or get_lang()) == "ar":
        return "، ".join(DAY_AR.get(d, d) for d in parts)
    return ", ".join(parts)


def t_spec(spec: str, lang: str | None = None) -> str:
    if (lang or get_lang()) == "ar":
        return SPEC_AR.get(spec, spec)
    return spec


def t_gender(gender: str, lang: str | None = None) -> str:
    if (lang or get_lang()) == "ar":
        return GENDER_AR.get(gender, gender)
    return gender


def t_priority(priority: str, lang: str | None = None) -> str:
    raw = (priority or "normal").strip().lower()
    if (lang or get_lang()) == "ar":
        return PRIORITY_AR.get(raw, raw)
    return raw.upper()


def t_tod(tod: str, lang: str | None = None) -> str:
    raw = (tod or "any").strip().lower()
    if (lang or get_lang()) == "ar":
        return TOD_AR.get(raw, raw)
    return raw.capitalize()


def t_role(role: str, lang: str | None = None) -> str:
    raw = (role or "patient").strip().lower()
    if (lang or get_lang()) == "ar":
        return ROLE_AR.get(raw, raw)
    return raw.capitalize()


AUDIT_ACTION_AR: dict[str, str] = {
    "SYSTEM_INIT": "تهيئة النظام",
    "LOGIN": "تسجيل دخول",
    "DEMO_LOGIN": "دخول تجريبي",
    "LOGOUT": "تسجيل خروج",
    "SELF_SIGNUP": "تسجيل مريض جديد",
    "BOOK_APPT": "حجز موعد",
    "PATIENT_BOOK": "حجز ذاتي للمريض",
    "PATIENT_CANCEL": "إلغاء ذاتي للمريض",
    "STATUS_CHANGE": "تحديث حالة موعد",
    "TRIGGER_SMS": "إرسال تذكير SMS",
    "UPDATE_DELAY": "تحديث تأخير طبيب",
    "DELETE_DOCTOR": "حذف طبيب",
    "CREATE_USER": "إنشاء حساب",
    "UPDATE_USER": "تحديث حساب",
    "RESET_PASSWORD": "إعادة تعيين كلمة مرور",
    "DELETE_USER": "حذف حساب",
    "UPDATE_SETTINGS": "تحديث إعدادات العيادة",
    "RESET_DEMO": "إعادة ضبط بيانات العرض",
}


def t_audit_action(action: str, lang: str | None = None) -> str:
    raw = (action or "").strip().upper()
    if (lang or get_lang()) == "ar":
        return AUDIT_ACTION_AR.get(raw, raw)
    return raw.replace("_", " ").title()


def t_plural_ar(
    count: float,
    singular: str,
    dual: str,
    plural: str,
    en_singular: str,
    en_plural: str,
    lang: str | None = None,
) -> str:
    """Formats Arabic numeric noun agreement accurately (singular/dual/3-10 plural/11+ singular)."""
    active = lang or get_lang()
    n = round(count)
    if active != "ar":
        unit = en_singular if n == 1 else en_plural
        return f"{n} {unit}"
    if n == 2:
        return dual
    if 3 <= (n % 100) <= 10:
        return f"{n} {plural}"
    return f"{n} {singular}"


def format_currency(
    amount: float, currency: str = "USD", lang: str | None = None
) -> str:
    """Formats monetary values consistently in LTR/RTL without reversed symbols."""
    active = lang or get_lang()
    curr = (currency or "USD").upper()
    val = f"{float(amount):,.0f}"
    symbols = {
        "USD": "$",
        "EUR": "€",
        "SAR": "ر.س" if active == "ar" else "SAR",
        "EGP": "ج.م" if active == "ar" else "EGP",
        "AED": "د.إ" if active == "ar" else "AED",
    }
    sym = symbols.get(curr, curr)
    if curr in ("USD", "EUR"):
        return f"{sym}{val}"
    return f"{val} {sym}"


def t_db_error(err: str, lang: str | None = None) -> str:
    """Translates deterministic database/validation error strings cleanly into Arabic."""
    if not err or (lang or get_lang()) != "ar":
        return err

    exact = {
        "Invalid date or time format. Expected YYYY-MM-DD and HH:MM.": "صيغة التاريخ أو الوقت غير صحيحة. المتوقع YYYY-MM-DD و HH:MM.",
        "Blocked period end time must be after start time.": "يجب أن يكون وقت نهاية فترة الحظر بعد وقت البداية.",
        "Appointment end time must be after start time.": "يجب أن يكون وقت انتهاء الموعد بعد وقت البداية.",
        "Cannot schedule appointments in the past.": "لا يمكن جدولة مواعيد في تاريخ ماضٍ.",
    }
    if err in exact:
        return exact[err]

    m = re.match(
        r"^Conflict with active appointment #(\d+) \(([^)]+)\)$",
        err,
    )
    if m:
        return f"تعارض حجز مزدوج مع الموعد النشط #{m.group(1)} ({m.group(2)})."

    m = re.match(
        r"^Cannot schedule an appointment at (\S+) today because that time has already passed\.$",
        err,
    )
    if m:
        return f"لا يمكن حجز موعد في الساعة {m.group(1)} اليوم لأن هذا الوقت قد مضى بالفعل."

    m = re.match(
        r"^Doctor (.+) does not work on (\w+)s \(Working days: (.+)\)\.$",
        err,
    )
    if m:
        doc_name, day_en, wd_csv = m.groups()
        return f"الطبيب {doc_name} لا يعمل يوم {t_day(day_en, 'ar')} (أيام العمل: {t_days(wd_csv, 'ar')})."

    m = re.match(
        r"^Time slot (\S+) is outside doctor's shift \(([^)]+)\)\.$",
        err,
    )
    if m:
        return f"الفترة {m.group(1)} خارج ساعات دوام الطبيب ({m.group(2)})."

    m = re.match(
        r"^Time slot (\S+) overlaps with doctor's break period \(([^)]+)\)\.$",
        err,
    )
    if m:
        return f"الفترة {m.group(1)} تتعارض مع فترة استراحة الطبيب ({m.group(2)})."

    m = re.match(
        r"^Time slot (\S+) falls during an unavailable period \((.+)\)\.$",
        err,
    )
    if m:
        return f"الفترة {m.group(1)} تقع ضمن فترة غير متاحة للطبيب ({m.group(2)})."

    m = re.match(r"^Doctor #(\d+) not found\.$", err)
    if m:
        return f"لم يتم العثور على الطبيب رقم #{m.group(1)}."

    m = re.match(r"^Appointment #(\d+) not found\.$", err)
    if m:
        return f"لم يتم العثور على الموعد رقم #{m.group(1)}."

    return err
