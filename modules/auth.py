"""
Enterprise Authentication, Self-Registration, and Role-Based Access Control (RBAC) Module.
Provides a glassmorphic luxury sign-in experience with 1-click demo role personas,
PBKDF2 authentication, patient self-registration, and strict route permissions.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    authenticate_user,
    create_patient,
    create_user,
    get_clinic_settings,
    get_doctors,
    log_audit,
)
from utils.i18n import get_lang, t_days, t_role, t_spec, tr
from utils.ui_components import render_semantic_table

HERO_IMAGE_PATH = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "images"
    / "med_hero_abstract.jpg"
)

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
    ],
    "doctor": [
        "dashboard",
        "appointments",
        "patients",
        "prediction",
        "waiting",
    ],
    "receptionist": [
        "dashboard",
        "appointments",
        "patients",
        "doctors",
        "waiting",
        "optimizer",
    ],
    "patient": [
        "patient_portal",
    ],
}


def get_allowed_routes(role: str | None) -> list[str]:
    """Returns permitted route keys for a given user role."""
    clean_role = (role or "patient").strip().lower()
    return ROLE_ROUTES.get(clean_role, ROLE_ROUTES["patient"])


def _hero_image_data_uri() -> str:
    """Encodes the generated hero image as a base64 data URI for seamless CSS embedding."""
    if not HERO_IMAGE_PATH.exists():
        return ""
    encoded = base64.b64encode(HERO_IMAGE_PATH.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def _complete_login(user: dict[str, Any], event_type: str = "LOGIN") -> None:
    """Stores authenticated user in session state, logs audit event, and redirects."""
    st.session_state["user"] = user
    allowed = get_allowed_routes(user.get("role"))
    st.session_state["nav_route"] = allowed[0]
    log_audit(
        user["username"],
        event_type,
        f"Authenticated as role '{user['role']}' ({user['full_name']}).",
        user_id=user.get("id"),
    )


def render_login_page() -> None:
    """Renders the luxury glassmorphic Enterprise Login & Registration screen."""
    lang = get_lang()
    is_ar = lang == "ar"
    settings = get_clinic_settings()
    clinic_title = (
        settings.get("clinic_name_ar") if is_ar else settings.get("clinic_name")
    ) or "MediOptima AI"
    clinic_tagline = (
        settings.get("clinic_tagline_ar") if is_ar else settings.get("clinic_tagline")
    ) or tr(
        "Enterprise Clinical Operations & Scheduling Cloud",
        "منظومة السحابة الذكية لإدارة وتحسين المواعيد الطبية",
        lang,
    )

    # Top bar: brand mark + quick bilingual language toggle
    top_l, top_r = st.columns([4, 1.4], gap="medium")
    with top_l:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:0.5rem;">
                <div class="sidebar-brand-icon" style="width:42px;height:42px;">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
                    </svg>
                </div>
                <div>
                    <div style="font-size:1.3rem;font-weight:800;color:#0f172a;line-height:1.15;">{clinic_title}</div>
                    <div style="font-size:0.78rem;font-weight:600;color:#0284c7;">
                        {clinic_tagline}
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with top_r:
        lc1, lc2 = st.columns(2)
        with lc1:
            if st.button(
                "العربية",
                key="login_lang_ar",
                type="primary" if is_ar else "secondary",
                width="stretch",
            ):
                st.session_state["lang"] = "ar"
                st.query_params["lang"] = "ar"
                st.rerun()
        with lc2:
            if st.button(
                "English",
                key="login_lang_en",
                type="primary" if not is_ar else "secondary",
                width="stretch",
            ):
                st.session_state["lang"] = "en"
                st.query_params["lang"] = "en"
                st.rerun()

    st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)

    col_hero, col_form = st.columns([1.22, 1], gap="large")

    with col_hero:
        hero_uri = _hero_image_data_uri()
        img_tag = (
            f'<img src="{hero_uri}" class="auth-hero-img" alt="MediOptima AI Clinical Scheduling & Prediction Platform" />'
            if hero_uri
            else ""
        )
        eyebrow = tr(
            "NEXT-GEN CLINICAL INTELLIGENCE",
            "الجيل الجديد من الذكاء التشغيلي للعيادات",
            lang,
        )
        hero_title = tr(
            "Zero-Overlap Scheduling & AI No-Show Prevention",
            "جدولة دقيقة بلا تعارض وتنبؤ ذكي للحد من الغياب",
            lang,
        )
        hero_sub = tr(
            "Outperforming legacy booking tools with real-time HistGradientBoosting risk scoring, "
            "automated waitlist backfilling, role-isolated workspaces, and instant patient digital passes.",
            "منصة طبية متكاملة تتفوق على الأنظمة التقليدية عبر التنبؤ اللحظي باحتمالية الغياب بالذكاء الاصطناعي، "
            "التعويض التلقائي لقائمة الانتظار، صلاحيات الأدوار الأربعة، وتذاكر الحضور الرقمية.",
            lang,
        )
        k1_v, k1_l = "81.3%", tr("AI Model Accuracy", "دقة نموذج التنبؤ", lang)
        k2_v, k2_l = "100%", tr("Overlap Prevention", "منع تضارب المواعيد", lang)
        k3_v, k3_l = (
            "4 Portals",
            tr("RBAC Access Control", "بوابات بصلاحيات مستقلة", lang),
        )

        st.markdown(
            f"""
            <div class="auth-hero-card">
                {img_tag}
                <div class="auth-hero-overlay">
                    <span class="auth-eyebrow">{eyebrow}</span>
                    <h1 class="auth-hero-title">{hero_title}</h1>
                    <p class="auth-hero-sub">{hero_sub}</p>
                    <div class="auth-kpi-strip">
                        <div class="auth-kpi-box">
                            <div class="auth-kpi-num">{k1_v}</div>
                            <div class="auth-kpi-lbl">{k1_l}</div>
                        </div>
                        <div class="auth-kpi-box">
                            <div class="auth-kpi-num">{k2_v}</div>
                            <div class="auth-kpi-lbl">{k2_l}</div>
                        </div>
                        <div class="auth-kpi-box">
                            <div class="auth-kpi-num">{k3_v}</div>
                            <div class="auth-kpi-lbl">{k3_l}</div>
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            f"#### {tr('⚡ Instant 1-Click Demo Role Access', '⚡ دخول تجريبي فوري بنقرة واحدة حسب الدور', lang)}"
        )
        st.caption(
            tr(
                "Evaluate each clinical workspace immediately with pre-seeded secure credentials.",
                "جرّب أي دور وظيفي فوراً بحسابات تجريبية مشفرة ومرتبطة ببيانات العيادة.",
                lang,
            )
        )

        d1, d2 = st.columns(2)
        with d1:
            if st.button(
                tr("🛡️ Medical Director (Admin)", "🛡️ المدير الإداري (Admin)", lang),
                key="demo_admin_btn",
                width="stretch",
                type="secondary",
            ):
                u = authenticate_user("admin", "admin123")
                if u:
                    _complete_login(u, "DEMO_LOGIN")
                    st.rerun()
            if st.button(
                tr("🗂️ Front Desk (Receptionist)", "🗂️ الاستقبال (Receptionist)", lang),
                key="demo_recep_btn",
                width="stretch",
                type="secondary",
            ):
                u = authenticate_user("receptionist", "recep123")
                if u:
                    _complete_login(u, "DEMO_LOGIN")
                    st.rerun()
        with d2:
            if st.button(
                tr(
                    "🩺 Attending Doctor (Dr. Sarah)",
                    "🩺 الطبيب (د. سارة جنكينز)",
                    lang,
                ),
                key="demo_doc_btn",
                width="stretch",
                type="secondary",
            ):
                u = authenticate_user("dr.sarah", "doctor123")
                if u:
                    _complete_login(u, "DEMO_LOGIN")
                    st.rerun()
            if st.button(
                tr(
                    "🏥 Patient Portal (Maria Santos)",
                    "🏥 بوابة المريض (ماريا سانتوس)",
                    lang,
                ),
                key="demo_pat_btn",
                width="stretch",
                type="secondary",
            ):
                u = authenticate_user("patient", "patient123")
                if u:
                    _complete_login(u, "DEMO_LOGIN")
                    st.rerun()

    with col_form:
        tab_signin, tab_register = st.tabs(
            [
                tr("🔐 Sign In", "🔐 تسجيل الدخول", lang),
                tr("✨ Patient Sign Up", "✨ إنشاء حساب مريض", lang),
            ]
        )

        with tab_signin:
            st.subheader(
                tr("Welcome Back to MediOptima", "مرحباً بعودتك إلى MediOptima", lang)
            )
            st.caption(
                tr(
                    "Enter your clinic credentials or use any 1-click demo persona on the left.",
                    "أدخل بيانات الدخول الخاصة بك أو استخدم أزرار التجربة الفورية لاختبار كل صلاحية.",
                    lang,
                )
            )
            with st.form("login_form"):
                username_in = st.text_input(
                    tr("Username", "اسم المستخدم", lang),
                    placeholder="admin / dr.sarah / receptionist / patient",
                )
                password_in = st.text_input(
                    tr("Password", "كلمة المرور", lang),
                    type="password",
                    placeholder="••••••••",
                )
                submit_login = st.form_submit_button(
                    tr("🚀 Sign In Securely", "🚀 تسجيل الدخول الآمن", lang),
                    type="primary",
                    width="stretch",
                )
                if submit_login:
                    user = authenticate_user(username_in, password_in)
                    if user:
                        _complete_login(user, "LOGIN")
                        st.rerun()
                    else:
                        log_audit(
                            username_in.strip() or "unknown",
                            "LOGIN_FAILED",
                            "Invalid username or password attempt.",
                        )
                        st.error(
                            tr(
                                "Invalid username or password, or account inactive.",
                                "اسم المستخدم أو كلمة المرور غير صحيحة، أو الحساب غير نشط.",
                                lang,
                            )
                        )

            st.markdown(
                f"""
                <div class="info-box" style="margin-top:0.85rem;">
                    <strong>{tr("Demo Account Reference:", "مرجع حسابات التجربة:", lang)}</strong><br>
                    • <code>admin</code> / <code>admin123</code> — {t_role("admin", lang)}<br>
                    • <code>dr.sarah</code> / <code>doctor123</code> — {t_role("doctor", lang)}<br>
                    • <code>receptionist</code> / <code>recep123</code> — {t_role("receptionist", lang)}<br>
                    • <code>patient</code> / <code>patient123</code> — {t_role("patient", lang)}
                </div>
                """,
                unsafe_allow_html=True,
            )

        with tab_register:
            st.subheader(
                tr(
                    "Register Patient Self-Service Account",
                    "إنشاء حساب مريض جديد",
                    lang,
                )
            )
            st.caption(
                tr(
                    "Automatically creates your clinical profile and unlocks instant slot self-booking.",
                    "يتم إنشاء ملفك الطبي تلقائياً وتفعيل بوابة الحجز الذكي وتذاكر المواعيد الرقمية فوراً.",
                    lang,
                )
            )
            with st.form("patient_signup_form"):
                rc1, rc2 = st.columns(2)
                with rc1:
                    reg_first = st.text_input(tr("First Name *", "الاسم الأول *", lang))
                    reg_age = st.number_input(
                        tr("Age *", "العمر *", lang),
                        min_value=1,
                        max_value=120,
                        value=30,
                    )
                    reg_phone = st.text_input(
                        tr("Phone *", "رقم الهاتف *", lang),
                        placeholder="+20-100-555-0199",
                    )
                with rc2:
                    reg_last = st.text_input(tr("Last Name *", "اسم العائلة *", lang))
                    reg_gender = st.selectbox(
                        tr("Gender *", "الجنس *", lang),
                        ["F", "M", "Other"],
                        format_func=lambda g: tr(
                            {"F": "Female", "M": "Male", "Other": "Other"}[g],
                            {"F": "أنثى", "M": "ذكر", "Other": "أخرى"}[g],
                            lang,
                        ),
                    )
                    reg_email = st.text_input(
                        tr("Email", "البريد الإلكتروني", lang),
                        placeholder="patient@example.com",
                    )
                reg_user = st.text_input(
                    tr("Desired Username *", "اسم المستخدم المطلوب *", lang),
                    placeholder="omar.ali",
                )
                reg_pass = st.text_input(
                    tr(
                        "Password (min 4 chars) *",
                        "كلمة المرور (4 أحرف على الأقل) *",
                        lang,
                    ),
                    type="password",
                )
                reg_submit = st.form_submit_button(
                    tr(
                        "✨ Create Account & Enter Portal",
                        "✨ إنشاء الحساب والدخول للبوابة",
                        lang,
                    ),
                    type="primary",
                    width="stretch",
                )

                if reg_submit:
                    if (
                        not reg_first.strip()
                        or not reg_last.strip()
                        or not reg_phone.strip()
                        or not reg_user.strip()
                        or len(reg_pass) < 4
                    ):
                        st.error(
                            tr(
                                "Please complete all required fields (*) with a valid password.",
                                "يرجى استكمال كافة الحقول الإلزامية (*) بكلمة مرور لا تقل عن 4 أحرف.",
                                lang,
                            )
                        )
                    else:
                        new_pat_id = create_patient(
                            {
                                "first_name": reg_first.strip(),
                                "last_name": reg_last.strip(),
                                "gender": reg_gender,
                                "age": int(reg_age),
                                "phone": reg_phone.strip(),
                                "email": reg_email.strip(),
                                "sms_reminder": 1,
                                "notes": "Registered via Patient Portal self-signup.",
                            }
                        )
                        full_name = f"{reg_first.strip()} {reg_last.strip()}"
                        ok, err, _ = create_user(
                            username=reg_user.strip(),
                            password=reg_pass,
                            full_name=full_name,
                            role="patient",
                            patient_id=new_pat_id,
                            email=reg_email.strip(),
                            phone=reg_phone.strip(),
                        )
                        if not ok:
                            st.error(err or "Registration failed.")
                        else:
                            new_user = authenticate_user(reg_user.strip(), reg_pass)
                            if new_user:
                                _complete_login(new_user, "SIGNUP")
                                st.rerun()

    # Public SEO-Indexable Clinic Overview, Doctors Directory & FAQ
    doctors = get_doctors()
    st.markdown(
        f"""
        <section class="seo-showcase-section" aria-label="{tr("Clinic Services & Physicians Directory", "خدمات العيادة ودليل الأطباء", lang)}">
            <h2 style="font-size:1.25rem;font-weight:800;color:#0f172a;margin:0 0 0.3rem 0;">
                {tr("Why Leading Clinics Choose MediOptima AI", "لماذا تختار العيادات المتطورة منظومة MediOptima AI؟", lang)}
            </h2>
            <p style="font-size:0.88rem;color:#475569;margin:0;">
                {tr("Search-indexed medical scheduling infrastructure engineered for accuracy, zero overlap, and instant patient access.", "بنية تحتية طبية متكاملة تضمن دقة المواعيد، صفر تضارب، ووصول فوري للمرضى عبر بوابة ذكية.", lang)}
            </p>
            <div class="seo-showcase-grid">
                <article class="seo-feature-card">
                    <h3>{tr("Predictive No-Show Shield", "درع التنبؤ الاستباقي بالغياب", lang)}</h3>
                    <p>{tr("HistGradientBoosting scoring flags high-risk bookings before clinic day so front desk teams lock in confirmations early.", "نموذج ذكاء اصطناعي يرصد المواعيد عالية احتمالية الغياب مسبقاً لتأكيدها عبر الرسائل والاتصال.", lang)}</p>
                </article>
                <article class="seo-feature-card">
                    <h3>{tr("Atomic Conflict Prevention", "منع التعارض الزمني الحتمي", lang)}</h3>
                    <p>{tr("Every slot strictly respects working shifts, configured doctor breaks, blocked unavailable hours, and overlap boundaries.", "تتحقق الخوارزمية لحظياً من ساعات العمل والاستراحات والفترات المحظورة لمنع أي حجز مزدوج.", lang)}</p>
                </article>
                <article class="seo-feature-card">
                    <h3>{tr("Instant Waitlist Backfill & Passes", "تعويض فوري وتذاكر رقمية", lang)}</h3>
                    <p>{tr("Cancelled visits rank urgent waiting-list patients automatically and issue printable tickets plus .ics calendar invites.", "عند إلغاء أي موعد، يرشح النظام أولوية قائمة الانتظار فوراً مع إصدار تذكرة حضور وملف تقويم.", lang)}</p>
                </article>
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )

    if doctors:
        st.markdown(
            f"<h2 style='font-size:1.12rem;font-weight:800;color:#0f172a;margin:0.4rem 0;'>{tr('Available Medical Specialties & Attending Physicians', 'التخصصات الطبية والأطباء المعتمدون', lang)}</h2>",
            unsafe_allow_html=True,
        )
        doc_rows = [
            {
                "name": d["name"],
                "specialty": t_spec(d["specialization"], lang),
                "days": t_days(d["working_days"], lang),
                "hours": f"{d['start_time']} - {d['end_time']}",
                "room": d.get("room_number") or "—",
            }
            for d in doctors
        ]
        render_semantic_table(
            doc_rows,
            columns=[
                ("name", tr("Physician", "الطبيب", lang)),
                ("specialty", tr("Specialty", "التخصص", lang)),
                ("days", tr("Clinic Days", "أيام العمل", lang)),
                ("hours", tr("Shift Hours", "ساعات الدوام", lang)),
                ("room", tr("Room", "العيادة", lang)),
            ],
            caption=tr("Clinic Physicians Directory", "دليل الأطباء بالعيادة", lang),
            ltr_columns={"hours", "room"},
            lang=lang,
        )

    st.markdown(
        f"""
        <section aria-label="{tr("Frequently Asked Questions", "الأسئلة الشائعة", lang)}" style="margin-top:0.85rem;">
            <h2 style="font-size:1.12rem;font-weight:800;color:#0f172a;margin:0 0 0.6rem 0;">
                {tr("Frequently Asked Questions", "الأسئلة الشائعة", lang)}
            </h2>
            <details class="seo-faq-item">
                <summary>{tr("How does the Patient Self-Service Portal handle appointment confirmation?", "كيف تعمل بوابة المريض الذكية لإصدار تذاكر الحضور؟", lang)}</summary>
                <p>{tr("Once booked, patients receive a verified Digital Appointment Pass with room number, doctor name, printable ticket download, and an .ics calendar file.", "بمجرد تأكيد الحجز يحصل المريض على تذكرة حضور رقمية موثقة برقم الغرفة وملف تقويم .ics جاهز للإضافة.", lang)}</p>
            </details>
            <details class="seo-faq-item">
                <summary>{tr("How is clinic access isolated across roles?", "كيف يتم عزل الصلاحيات بين الإدارة والأطباء والاستقبال والمرضى؟", lang)}</summary>
                <p>{tr("Every account uses PBKDF2-HMAC-SHA256 password hashing and strict RBAC route filtering with full audit trail logging.", "تعتمد المنصة تشفير PBKDF2 مع عزل كامل لمسارات كل دور وظيفي وتوثيق فوري في سجل التدقيق الأمني.", lang)}</p>
            </details>
        </section>
        """,
        unsafe_allow_html=True,
    )
