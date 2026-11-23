"""
AI-Based Medical Appointment Optimization Platform
Main Application Entry Point (Streamlit)
Run with: streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

# Page Configuration MUST be the first Streamlit command
st.set_page_config(
    page_title="MediOptima AI | منصة تحسين المواعيد الطبية",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

from database.db import (
    get_appointments,
    get_clinic_settings,
    get_doctors,
    get_patients,
    get_waiting_list,
    log_audit,
    reset_demo_data,
    seed_sample_data_if_empty,
)
from modules.admin_audit import render_admin_audit_page
from modules.appointments import render_appointments_page
from modules.auth import get_allowed_routes, render_login_page
from modules.dashboard import render_dashboard_page
from modules.doctors import render_doctors_page
from modules.no_show_prediction import load_model_and_metadata, render_prediction_page
from modules.patient_portal import render_patient_portal_page
from modules.patients import render_patients_page
from modules.slot_optimizer import render_slot_optimizer_page
from modules.waiting_time import render_waiting_time_page
from utils.i18n import format_currency, init_lang, t_role, tr
from utils.ui_components import inject_seo_and_dom

# Load Custom CSS Styling
CSS_PATH = Path(__file__).resolve().parent / "assets" / "styles.css"
if CSS_PATH.exists():
    with open(CSS_PATH, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Auto-initialize and seed sample database on first boot
seed_sample_data_if_empty()

RTL_CSS = """
<style>
html, body, [class*="css"] {
    font-family: 'Cairo', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
}
[data-testid="stSidebarContent"],
[data-testid="stMainBlockContainer"],
[data-testid="stHorizontalBlock"],
[data-testid="stForm"],
[data-testid="stExpander"],
[data-testid="stMetric"],
[role="tablist"],
.metric-card,
.op-card,
.rec-card,
.info-box,
.sidebar-brand-card,
.sidebar-ml-pill,
.sidebar-stats-grid {
    direction: rtl !important;
    text-align: right !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] label[data-testid="stRadioOption"]:hover {
    transform: translateX(-2px) !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] label[data-testid="stRadioOption"][data-selected="true"],
[data-testid="stSidebar"] div[role="radiogroup"] label[data-testid="stRadioOption"]:has(input:checked) {
    box-shadow: inset -3px 0 0 #38bdf8, 0 4px 14px rgba(2, 132, 199, 0.22) !important;
}
.rec-card {
    border-left: 1px solid #dbe4f0 !important;
    border-right: 5px solid #0284c7 !important;
}
.op-card {
    border-left: 1px solid #e2e8f0 !important;
    border-right: 4px solid #0284c7 !important;
}
.op-card-warn {
    border-right-color: #f59e0b !important;
}
.op-card-danger {
    border-right-color: #ef4444 !important;
}
.op-card-ok {
    border-right-color: #10b981 !important;
}
.sidebar-section-label {
    margin: 0.35rem 0.35rem 0.45rem 0 !important;
    letter-spacing: 0 !important;
}
.metric-title,
.op-card-title,
.pass-label {
    letter-spacing: 0 !important;
}
[data-testid="stPlotlyChart"] {
    direction: ltr !important;
}
input, textarea {
    text-align: right;
}
.portal-appt-card,
.appointment-pass {
    border-left: 1px solid #dbe4f0 !important;
    border-right: 5px solid #0284c7 !important;
}
.auth-hero-card,
.sidebar-user-card {
    text-align: right !important;
}
.page-hero-header,
.saas-table {
    text-align: right;
}
</style>
"""

NAV_ROUTES = [
    "dashboard",
    "patients",
    "doctors",
    "appointments",
    "prediction",
    "waiting",
    "optimizer",
    "admin_audit",
    "patient_portal",
]


def _nav_label(route: str, lang: str) -> str:
    labels = {
        "dashboard": tr("Dashboard & Analytics", "لوحة التحكم والتحليلات", lang),
        "patients": tr("Patients Directory", "إدارة المرضى", lang),
        "doctors": tr("Clinicians & Shifts", "إدارة الأطباء", lang),
        "appointments": tr("Appointment Ledger", "جدولة المواعيد", lang),
        "prediction": tr("AI No-Show Risk", "التنبؤ بالغياب (AI)", lang),
        "waiting": tr("Wait-Time Estimator", "حاسبة وقت الانتظار", lang),
        "optimizer": tr("Slot Optimizer & Backfill", "مُحسِّن المواعيد والتعويض", lang),
        "admin_audit": tr("Governance & Policy Center", "حوكمة النظام والتحكم", lang),
        "patient_portal": tr("My Patient Portal", "بوابة المريض الخاصة بي", lang),
    }
    return labels[route]


def _route_seo_meta(route: str, lang: str, settings: dict[str, str]) -> tuple[str, str]:
    clinic_name = (
        settings.get("clinic_name_ar") if lang == "ar" else settings.get("clinic_name")
    ) or "MediOptima AI"
    tagline = (
        settings.get("clinic_tagline_ar")
        if lang == "ar"
        else settings.get("clinic_tagline")
    ) or ""
    if route == "login":
        title = (
            f"{clinic_name} | منظومة جدولة المواعيد الطبية والتنبؤ بالغياب بالذكاء الاصطناعي"
            if lang == "ar"
            else f"{clinic_name} | AI Medical Appointment Optimization & No-Show Prevention"
        )
        return title, tagline
    route_name = _nav_label(route, lang)
    return f"{route_name} — {clinic_name}", f"{route_name}: {tagline}"


def main() -> None:
    """Main routing and navigation controller."""
    lang = init_lang(default="ar")
    settings = get_clinic_settings()
    if lang == "ar":
        st.markdown(RTL_CSS, unsafe_allow_html=True)

    clinic_brand = (
        settings.get("clinic_name_ar") if lang == "ar" else settings.get("clinic_name")
    ) or "MediOptima AI"

    st.sidebar.markdown(
        f"""
        <div class="sidebar-brand-card">
            <div class="sidebar-brand-icon">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
                </svg>
            </div>
            <div>
                <h2 class="sidebar-brand-title">MediOptima AI</h2>
                <p class="sidebar-brand-sub">{tr("Clinical Operations Suite", "منظومة العمليات السريرية الذكية", lang)}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.markdown(
        f'<div class="sidebar-section-label">{tr("Language / اللغة", "اللغة / Language", lang)}</div>',
        unsafe_allow_html=True,
    )
    l_col1, l_col2 = st.sidebar.columns(2)
    with l_col1:
        if st.button(
            "العربية",
            key="lang_btn_ar",
            type="primary" if lang == "ar" else "secondary",
            width="stretch",
        ):
            st.session_state["lang"] = "ar"
            st.query_params["lang"] = "ar"
            st.rerun()
    with l_col2:
        if st.button(
            "English",
            key="lang_btn_en",
            type="primary" if lang == "en" else "secondary",
            width="stretch",
        ):
            st.session_state["lang"] = "en"
            st.query_params["lang"] = "en"
            st.rerun()

    user = st.session_state.get("user")
    if not user:
        seo_t, seo_d = _route_seo_meta("login", lang, settings)
        inject_seo_and_dom(lang, "login", settings, seo_t, seo_d)
        st.sidebar.markdown(
            f"""
            <div class="sidebar-user-card" style="margin-top:0.5rem;">
                <div class="sidebar-user-name">{
                tr("Protected Portal", "بوابة دخول محمية", lang)
            }</div>
                <div style="font-size:0.78rem;color:#cbd5e1;line-height:1.45;margin-top:0.25rem;">
                    {
                tr(
                    "Sign in or pick a 1-click demo persona to enter your role-scoped workspace.",
                    "سجّل الدخول أو اختر أحد الحسابات التجريبية الفورية للدخول إلى بوابتك.",
                    lang,
                )
            }
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.sidebar.markdown(
            f'<div class="sidebar-footer">{tr("MediOptima AI • Enterprise RBAC • PBKDF2", "MediOptima AI • صلاحيات المؤسسات • PBKDF2", lang)}</div>',
            unsafe_allow_html=True,
        )
        render_login_page()
        return

    role_key = str(user.get("role", "patient")).strip().lower()
    role_label = t_role(role_key, lang)
    full_name = str(user.get("full_name") or user.get("username") or "")
    username_val = str(user.get("username") or "")
    st.sidebar.markdown(
        f"""
        <div class="sidebar-user-card">
            <div class="sidebar-user-name" title="{full_name}">{full_name}</div>
            <div class="sidebar-user-meta">
                <span class="role-badge role-{role_key}">{role_label}</span>
                <span dir="ltr" class="sidebar-user-handle">@{username_val}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.sidebar.button(
        tr("Sign Out", "تسجيل الخروج", lang),
        key="logout_btn",
        width="stretch",
        type="secondary",
    ):
        log_audit(
            username_val,
            "LOGOUT",
            f"User '{username_val}' signed out.",
            user_id=user.get("id"),
        )
        st.session_state.pop("user", None)
        st.session_state.pop("nav_route", None)
        st.rerun()

    allowed_routes = get_allowed_routes(role_key)
    if st.session_state.get("nav_route") not in allowed_routes:
        st.session_state["nav_route"] = allowed_routes[0]

    st.sidebar.markdown(
        f'<div class="sidebar-section-label">{tr("Clinic Workspace", "مساحة عمل العيادة", lang)}</div>',
        unsafe_allow_html=True,
    )

    nav_selection = st.sidebar.radio(
        "Navigation Menu",
        allowed_routes,
        key="nav_route",
        format_func=lambda r: _nav_label(r, lang),
        label_visibility="collapsed",
    )

    seo_t, seo_d = _route_seo_meta(nav_selection, lang, settings)
    inject_seo_and_dom(lang, nav_selection, settings, seo_t, seo_d)

    fee_str = format_currency(
        float(settings.get("consultation_fee", "85") or 85),
        settings.get("currency", "USD"),
        lang,
    )
    st.markdown(
        f"""
        <div class="top-status-bar" dir="{"rtl" if lang == "ar" else "ltr"}">
            <div class="top-status-left">
                <span class="live-dot"></span>
                <span class="top-clinic-name">{clinic_brand}</span>
                <span class="top-status-pill">{tr("System Live", "النظام يعمل بكفاءة", lang)}</span>
            </div>
            <div class="top-status-right">
                <span class="top-status-pill">{role_label}</span>
                <span class="top-status-pill" dir="ltr">{tr("Avg Visit", "الكشف", lang)}: {fee_str}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if role_key != "patient":
        st.sidebar.markdown("---")
        st.sidebar.markdown(
            f'<div class="sidebar-section-label">{tr("System Intelligence", "ذكاء النظام", lang)}</div>',
            unsafe_allow_html=True,
        )

        model, metadata = load_model_and_metadata()
        if model is not None and metadata is not None:
            short_model = metadata["model_type"].replace("Classifier", "")
            auc_val = metadata["test_metrics"]["roc_auc"]
            st.sidebar.markdown(
                f"""
                <div class="sidebar-ml-pill">
                    <span class="sidebar-ml-dot"></span>
                    <span class="sidebar-ml-text"><strong>{short_model}</strong> • AUC {auc_val:.3f}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.sidebar.markdown(
                f"""
                <div class="sidebar-ml-pill sidebar-ml-warn">
                    <span class="sidebar-ml-dot"></span>
                    <span class="sidebar-ml-text">{tr("Model training required", "يلزم تدريب نموذج الذكاء الاصطناعي", lang)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        patients_count = len(get_patients())
        doctors_count = len(get_doctors())
        appts_count = len(get_appointments())
        waiting_count = len(get_waiting_list(status="waiting"))

        st.sidebar.markdown(
            f"""
            <div class="sidebar-stats-grid">
                <div class="sidebar-stat-tile">
                    <div class="sidebar-stat-val">{patients_count}</div>
                    <div class="sidebar-stat-lbl">{tr("Patients", "المرضى", lang)}</div>
                </div>
                <div class="sidebar-stat-tile">
                    <div class="sidebar-stat-val">{doctors_count}</div>
                    <div class="sidebar-stat-lbl">{tr("Clinicians", "الأطباء", lang)}</div>
                </div>
                <div class="sidebar-stat-tile">
                    <div class="sidebar-stat-val">{appts_count}</div>
                    <div class="sidebar-stat-lbl">{tr("Bookings", "الحجوزات", lang)}</div>
                </div>
                <div class="sidebar-stat-tile">
                    <div class="sidebar-stat-val">{waiting_count}</div>
                    <div class="sidebar-stat-lbl">{tr("Waitlist", "قائمة الانتظار", lang)}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if role_key == "admin":
        with st.sidebar.expander(
            tr("🛠️ Demo Utilities", "🛠️ أدوات العرض التجريبي", lang)
        ):
            st.caption(
                tr(
                    "Reset and anchor demo schedules, blocked slots, and waiting list to today's date.",
                    "إعادة ضبط المواعيد التجريبية والفترات المحظورة وقائمة الانتظار لتتوافق مع تاريخ اليوم.",
                    lang,
                )
            )
            if st.button(
                tr(
                    "🔄 Refresh Demo Schedule to Today",
                    "🔄 تحديث الجدول التجريبي لليوم",
                    lang,
                ),
                width="stretch",
                type="secondary",
            ):
                reset_demo_data()
                log_audit(
                    username_val,
                    "RESET_DEMO",
                    "Reset demo clinic data and schedule to today.",
                    user_id=user.get("id"),
                )
                st.toast(
                    tr(
                        "Demo clinic data refreshed to today!",
                        "تم تحديث بيانات العيادة التجريبية إلى تاريخ اليوم!",
                        lang,
                    ),
                    icon="✅",
                )
                st.rerun()

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        f'<div class="sidebar-footer">{tr("MediOptima AI • Python • SQLite • Scikit-Learn", "MediOptima AI • بايثون • SQLite • Scikit-Learn", lang)}</div>',
        unsafe_allow_html=True,
    )

    if nav_selection == "dashboard":
        render_dashboard_page()
    elif nav_selection == "patients":
        render_patients_page()
    elif nav_selection == "doctors":
        render_doctors_page()
    elif nav_selection == "appointments":
        render_appointments_page()
    elif nav_selection == "prediction":
        patients = get_patients()
        render_prediction_page(patients)
    elif nav_selection == "waiting":
        render_waiting_time_page()
    elif nav_selection == "optimizer":
        render_slot_optimizer_page()
    elif nav_selection == "admin_audit":
        render_admin_audit_page()
    elif nav_selection == "patient_portal":
        render_patient_portal_page()


if __name__ == "__main__":
    main()
