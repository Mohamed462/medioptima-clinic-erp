"""
Enterprise System Governance, RBAC Lifecycle Control, Clinic Policy/SEO Settings,
Competitive Benchmarking & Audit Trail. Accessible strictly to Admin role.
"""

from __future__ import annotations

import html
from datetime import datetime

import pandas as pd
try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    DB_PATH,
    create_user,
    delete_user_account,
    get_appointments,
    get_audit_logs,
    get_clinic_settings,
    get_doctors,
    get_patients,
    get_users,
    log_audit,
    reset_user_password,
    update_clinic_settings,
    update_user_account,
)
from utils.i18n import format_currency, get_lang, t_audit_action, t_role, tr
from utils.ui_components import render_page_header, render_semantic_table


def render_admin_audit_page() -> None:
    """Renders the Enterprise Audit Trail, RBAC Lifecycle, Policy & SEO Center."""
    lang = get_lang()
    user = st.session_state.get("user") or {}
    if user.get("role") != "admin":
        st.error(
            tr(
                "Access Denied: Administrator privileges are required to view system governance.",
                "تم رفض الوصول: يتطلب عرض حوكمة النظام وسجلات التدقيق صلاحيات المدير الإداري.",
                lang,
            )
        )
        return

    settings = get_clinic_settings()
    currency = settings.get("currency", "USD")
    consult_fee = float(settings.get("consultation_fee", "85") or 85)

    render_page_header(
        title=tr(
            "System Governance, RBAC Control & Policy Center",
            "حوكمة النظام، التحكم بالصلاحيات، وإعدادات العيادة",
            lang,
        ),
        subtitle=tr(
            "Manage account lifecycles, configure clinical/SEO policies, audit operational logs, and track protected revenue.",
            "إدارة دورة حياة الحسابات والصلاحيات، ضبط سياسات العيادة وبيانات محركات البحث (SEO)، ومراجعة سجل التدقيق الأمني.",
            lang,
        ),
        icon_key="governance",
        eyebrow=tr("Admin Command Center", "مركز القيادة الإدارية", lang),
        badge_text=t_role("admin", lang),
        lang=lang,
    )

    users = get_users()
    all_logs = get_audit_logs(limit=250)
    appts = get_appointments()
    doctors = get_doctors()
    patients = get_patients()

    protected_visits = [
        a
        for a in appts
        if int(a.get("sms_sent") or 0) == 1
        and a.get("status") in ("scheduled", "confirmed", "completed")
        and a.get("risk_category") in ("High", "Medium")
    ]
    est_savings = len(protected_visits) * consult_fee
    fee_str = format_currency(consult_fee, currency, lang)
    savings_str = format_currency(est_savings, currency, lang)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("RBAC Accounts", "حسابات النظام", lang)}</div>
                <div class="metric-value">{len(users)}</div>
                <div class="metric-caption">{tr("4 role tiers enforced", "4 مستويات صلاحيات نشطة", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Audit Events", "أحداث التدقيق", lang)}</div>
                <div class="metric-value" style="color:#0284c7;">{len(all_logs)}</div>
                <div class="metric-caption">{tr("Real-time DB traceability", "تتبع فوري في قاعدة البيانات", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Protected Consults", "زيارات محمية بالتدخل", lang)}</div>
                <div class="metric-value" style="color:#10b981;">{len(protected_visits)}</div>
                <div class="metric-caption">{tr("SMS + AI risk interventions", "تدخلات SMS + تنبؤ ذكي", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Estimated Saved Value", "العائد التقديري المحفوظ", lang)}</div>
                <div class="metric-value" style="color:#0f172a;" dir="ltr">{savings_str}</div>
                <div class="metric-caption">{tr("Based on avg visit:", "على أساس متوسط الكشف:")} <span dir="ltr">{fee_str}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    tab_logs, tab_users, tab_policy, tab_bench = st.tabs(
        [
            tr("Live Audit Trail", "سجل التدقيق والمراقبة", lang),
            tr("RBAC Users & Lifecycle", "إدارة المستخدمين والصلاحيات", lang),
            tr(
                "Clinic Policy, SEO & Backup",
                "سياسات العيادة وSEO والنسخ الاحتياطي",
                lang,
            ),
            tr("Competitor Benchmark", "المقارنة مع المنافسين", lang),
        ]
    )

    with tab_logs:
        st.subheader(
            tr(
                "Immutable Operational & Security Audit Log",
                "سجل العمليات الأمنية والتشغيلية الموثّق",
                lang,
            )
        )
        af1, af2 = st.columns([1.2, 1.8])
        actions = sorted({row["action"] for row in all_logs}) if all_logs else []
        with af1:
            action_filter = st.selectbox(
                tr("Filter by Event Type:", "فلترة حسب نوع الحدث:", lang),
                ["ALL"] + actions,
                format_func=lambda x: (
                    tr("All Events", "كافة الأحداث", lang)
                    if x == "ALL"
                    else t_audit_action(x, lang)
                ),
            )
        with af2:
            log_search = st.text_input(
                tr(
                    "Search Logs (User / Details):",
                    "بحث في السجل (المستخدم / التفاصيل):",
                    lang,
                ),
                placeholder=tr(
                    "e.g. admin, LOGIN, BOOK_APPT", "مثال: admin أو LOGIN", lang
                ),
            )

        filtered_logs = get_audit_logs(
            limit=250,
            action_filter=action_filter,
            search_term=log_search,
        )

        if not filtered_logs:
            st.info(
                tr(
                    "No matching audit events found.",
                    "لا توجد أحداث تدقيق مطابقة للبحث.",
                    lang,
                )
            )
        else:
            table_rows = []
            csv_rows = []
            for r in filtered_logs:
                act_lbl = t_audit_action(r["action"], lang)
                pill_cls = (
                    "tbl-pill-danger"
                    if "FAIL" in r["action"]
                    or "DELETE" in r["action"]
                    or "CANCEL" in r["action"]
                    else "tbl-pill-ok"
                    if "LOGIN" in r["action"]
                    or "CREATE" in r["action"]
                    or "BOOK" in r["action"]
                    else "tbl-pill-info"
                )
                table_rows.append(
                    {
                        "id": f"#{r['id']}",
                        "timestamp": r["created_at"],
                        "username": r["username"],
                        "action_badge": f'<span class="tbl-pill {pill_cls}">{html.escape(act_lbl)}</span>',
                        "details": r["details"],
                    }
                )
                csv_rows.append(
                    {
                        "Event ID": r["id"],
                        "Timestamp": r["created_at"],
                        "Username": r["username"],
                        "Action": r["action"],
                        "Details": r["details"],
                    }
                )

            render_semantic_table(
                table_rows,
                columns=[
                    ("id", tr("ID", "رقم الحدث", lang)),
                    ("timestamp", tr("Timestamp", "التوقيت", lang)),
                    ("username", tr("Username", "المستخدم", lang)),
                    ("action_badge", tr("Action", "الإجراء", lang)),
                    ("details", tr("Details", "التفاصيل", lang)),
                ],
                caption=tr("System Audit Trail", "سجل التدقيق الأمني", lang),
                badge_columns={"action_badge"},
                ltr_columns={"id", "timestamp", "username"},
                lang=lang,
            )

            csv_logs = pd.DataFrame(csv_rows).to_csv(index=False).encode("utf-8")
            st.download_button(
                label=tr("Export Audit Trail (CSV)", "تصدير سجل التدقيق (CSV)", lang),
                data=csv_logs,
                file_name=f"medioptima_audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
            )

    with tab_users:
        st.subheader(
            tr("Active Platform Accounts", "الحسابات المسجلة على المنصة", lang)
        )
        user_rows = []
        for u in users:
            is_act = bool(u["is_active"])
            status_html = (
                f'<span class="tbl-pill tbl-pill-ok">{tr("Active", "نشط", lang)}</span>'
                if is_act
                else f'<span class="tbl-pill tbl-pill-danger">{tr("Suspended", "موقوف", lang)}</span>'
            )
            role_html = f'<span class="tbl-pill tbl-pill-info">{html.escape(t_role(u["role"], lang))}</span>'
            user_rows.append(
                {
                    "id": f"#{u['id']}",
                    "username": u["username"],
                    "full_name": u["full_name"],
                    "role": role_html,
                    "email": u.get("email") or "—",
                    "status": status_html,
                }
            )

        render_semantic_table(
            user_rows,
            columns=[
                ("id", tr("ID", "المعرف", lang)),
                ("username", tr("Username", "اسم المستخدم", lang)),
                ("full_name", tr("Full Name", "الاسم الكامل", lang)),
                ("role", tr("Role", "الدور الوظيفي", lang)),
                ("email", tr("Email", "البريد الإلكتروني", lang)),
                ("status", tr("Status", "الحالة", lang)),
            ],
            caption=tr("RBAC Platform Accounts", "حسابات المنصة", lang),
            badge_columns={"role", "status"},
            ltr_columns={"id", "username", "email"},
            lang=lang,
        )

        col_u1, col_u2 = st.columns(2, gap="large")
        with col_u1:
            st.subheader(
                tr(
                    "Manage Existing Account",
                    "تعديل / تعطيل / تعيين كلمة مرور حساب",
                    lang,
                )
            )
            if users:
                user_map = {
                    f"#{u['id']} - @{u['username']} ({u['full_name']})": u
                    for u in users
                }
                sel_u_label = st.selectbox(
                    tr(
                        "Select Account to Manage:", "اختر الحساب المطلوب إدارته:", lang
                    ),
                    list(user_map.keys()),
                    key="admin_manage_user_sel",
                )
                target_u = user_map[sel_u_label]
                is_self = int(target_u["id"]) == int(user.get("id") or -1)

                with st.form("admin_edit_user_form"):
                    role_choices = ["admin", "doctor", "receptionist", "patient"]
                    cur_role_idx = (
                        role_choices.index(target_u["role"])
                        if target_u["role"] in role_choices
                        else 0
                    )
                    edit_full = st.text_input(
                        tr("Full Name", "الاسم الكامل", lang),
                        value=target_u["full_name"],
                    )
                    edit_role = st.selectbox(
                        tr("RBAC Role", "الدور الوظيفي", lang),
                        role_choices,
                        index=cur_role_idx,
                        format_func=lambda r: t_role(r, lang),
                    )
                    edit_active = st.checkbox(
                        tr(
                            "Account Active (Allow Login)",
                            "الحساب نشط (السماح بالدخول)",
                            lang,
                        ),
                        value=bool(target_u["is_active"]),
                        disabled=is_self,
                    )
                    new_pw_reset = st.text_input(
                        tr(
                            "Reset Password (leave empty to keep unchanged)",
                            "تعيين كلمة مرور جديدة (اتركه فارغاً للإبقاء على الحالية)",
                            lang,
                        ),
                        type="password",
                    )
                    sub_upd = st.form_submit_button(
                        tr("Save Account Changes", "حفظ تعديلات الحساب", lang),
                        type="primary",
                        width="stretch",
                    )
                    if sub_upd:
                        ok_u, err_u = update_user_account(
                            target_u["id"],
                            role=edit_role,
                            is_active=True if is_self else edit_active,
                            full_name=edit_full,
                        )
                        if not ok_u:
                            st.error(err_u or "Failed to update account.")
                        else:
                            if new_pw_reset.strip():
                                ok_p, err_p = reset_user_password(
                                    target_u["id"], new_pw_reset.strip()
                                )
                                if not ok_p:
                                    st.error(err_p or "Password reset failed.")
                                    st.stop()
                                log_audit(
                                    user["username"],
                                    "RESET_PASSWORD",
                                    f"Reset password for user '@{target_u['username']}'.",
                                    user_id=user.get("id"),
                                )
                            log_audit(
                                user["username"],
                                "UPDATE_USER",
                                f"Updated user '@{target_u['username']}' -> role='{edit_role}', active={True if is_self else edit_active}.",
                                user_id=user.get("id"),
                            )
                            st.success(
                                tr(
                                    f"Account '@{target_u['username']}' updated.",
                                    f"تم تحديث بيانات وصلاحيات الحساب '@{target_u['username']}' بنجاح.",
                                    lang,
                                )
                            )
                            st.rerun()

                if not is_self:
                    if st.button(
                        tr(
                            f"Delete Account @{target_u['username']}",
                            f"حذف الحساب @{target_u['username']}",
                            lang,
                        ),
                        key=f"del_user_{target_u['id']}",
                        type="secondary",
                        width="stretch",
                    ):
                        ok_d, err_d = delete_user_account(target_u["id"])
                        if ok_d:
                            log_audit(
                                user["username"],
                                "DELETE_USER",
                                f"Deleted user account '@{target_u['username']}'.",
                                user_id=user.get("id"),
                            )
                            st.success(
                                tr(
                                    "Account deleted.",
                                    "تم حذف الحساب بنجاح.",
                                    lang,
                                )
                            )
                            st.rerun()
                        else:
                            st.error(err_d or "Delete failed.")
                else:
                    st.caption(
                        tr(
                            "Safety lock: You cannot suspend or delete your active administrator session.",
                            "حماية أمنية: لا يمكنك إيقاف أو حذف حساب المدير المسجل حالياً.",
                            lang,
                        )
                    )

        with col_u2:
            st.subheader(
                tr("Provision New User Account", "إنشاء حساب مستخدم / طبيب جديد", lang)
            )
            with st.form("admin_create_user_form", clear_on_submit=True):
                new_un = st.text_input(
                    tr("Username *", "اسم المستخدم *", lang), placeholder="dr.ahmed"
                )
                new_fn = st.text_input(
                    tr("Full Name *", "الاسم الكامل *", lang),
                    placeholder=tr("Dr. Ahmed Hassan", "د. أحمد حسن", lang),
                )
                new_pw = st.text_input(
                    tr("Initial Password *", "كلمة المرور المبدئية *", lang),
                    type="password",
                )
                new_role = st.selectbox(
                    tr("Assigned Role *", "الدور الوظيفي *", lang),
                    ["doctor", "receptionist", "admin", "patient"],
                    format_func=lambda r: t_role(r, lang),
                )

                doc_opts = {0: tr("None / Not Linked", "غير مرتبط بطبيب", lang)}
                for d in doctors:
                    doc_opts[d["id"]] = f"#{d['id']} - {d['name']}"
                linked_doc_id = st.selectbox(
                    tr(
                        "Link Clinician Record (if Doctor):",
                        "ربط بملف طبيب (لدور الطبيب):",
                        lang,
                    ),
                    list(doc_opts.keys()),
                    format_func=lambda k: doc_opts[k],
                )

                pat_opts = {0: tr("None / Not Linked", "غير مرتبط بمريض", lang)}
                for p in patients:
                    pat_opts[p["id"]] = (
                        f"#{p['id']} - {p['first_name']} {p['last_name']}"
                    )
                linked_pat_id = st.selectbox(
                    tr(
                        "Link Patient Record (if Patient):",
                        "ربط بملف مريض (لدور المريض):",
                        lang,
                    ),
                    list(pat_opts.keys()),
                    format_func=lambda k: pat_opts[k],
                )

                new_email = st.text_input(tr("Email", "البريد الإلكتروني", lang))
                sub_create = st.form_submit_button(
                    tr(
                        "Create RBAC Account",
                        "إنشاء الحساب وتفعيل الصلاحيات",
                        lang,
                    ),
                    type="primary",
                    width="stretch",
                )
                if sub_create:
                    ok, err, uid = create_user(
                        username=new_un,
                        password=new_pw,
                        full_name=new_fn,
                        role=new_role,
                        doctor_id=linked_doc_id if linked_doc_id != 0 else None,
                        patient_id=linked_pat_id if linked_pat_id != 0 else None,
                        email=new_email.strip() or None,
                    )
                    if ok:
                        log_audit(
                            user["username"],
                            "CREATE_USER",
                            f"Provisioned account '{new_un.strip().lower()}' with role '{new_role}'.",
                            user_id=user.get("id"),
                        )
                        st.success(
                            tr(
                                f"Account '{new_un}' (#{uid}) provisioned successfully!",
                                f"تم إنشاء الحساب '{new_un}' (#{uid}) بنجاح!",
                                lang,
                            )
                        )
                        st.rerun()
                    else:
                        st.error(err or "Could not create user.")

    with tab_policy:
        st.subheader(
            tr(
                "Clinic Identity, Clinical Thresholds & SEO Control",
                "هوية العيادة، ضوابط الذكاء الاصطناعي، وإعدادات SEO",
                lang,
            )
        )
        with st.form("clinic_policy_settings_form"):
            p1, p2 = st.columns(2)
            with p1:
                c_name_en = st.text_input(
                    tr("Clinic Name (English)", "اسم العيادة (بالإنجليزية)", lang),
                    value=settings.get("clinic_name", "MediOptima Medical Center"),
                )
                c_tag_en = st.text_input(
                    tr("SEO Tagline (English)", "الوصف المختصر لـ SEO (إنجليزي)", lang),
                    value=settings.get("clinic_tagline", ""),
                )
                c_phone = st.text_input(
                    tr("Clinic Phone (Schema.org)", "هاتف العيادة (Schema.org)", lang),
                    value=settings.get("clinic_phone", "+1-555-0100"),
                )
                curr_list = ["USD", "SAR", "EGP", "AED", "EUR"]
                cur_curr = settings.get("currency", "USD")
                c_curr = st.selectbox(
                    tr("Billing Currency", "العملة المعتمدة", lang),
                    curr_list,
                    index=curr_list.index(cur_curr) if cur_curr in curr_list else 0,
                )
            with p2:
                c_name_ar = st.text_input(
                    tr("Clinic Name (Arabic)", "اسم العيادة (بالعربية)", lang),
                    value=settings.get("clinic_name_ar", "مركز MediOptima الطبي الذكي"),
                )
                c_tag_ar = st.text_input(
                    tr("SEO Tagline (Arabic)", "الوصف المختصر لـ SEO (عربي)", lang),
                    value=settings.get("clinic_tagline_ar", ""),
                )
                c_addr = st.text_input(
                    tr("Clinic Address", "عنوان العيادة", lang),
                    value=settings.get("clinic_address", ""),
                )
                c_fee = st.number_input(
                    tr("Average Visit Fee", "متوسط قيمة الكشف", lang),
                    min_value=1,
                    max_value=50000,
                    value=int(float(settings.get("consultation_fee", "85") or 85)),
                )

            p3, p4 = st.columns(2)
            with p3:
                c_thresh = st.slider(
                    tr(
                        "High No-Show Alert Threshold",
                        "عتبة تنبيه مخاطرة الغياب المرتفعة",
                        lang,
                    ),
                    min_value=0.30,
                    max_value=0.90,
                    value=float(settings.get("high_risk_threshold", "0.60") or 0.60),
                    step=0.05,
                )
            with p4:
                c_sms = st.checkbox(
                    tr(
                        "Enable Automated 24h SMS Interventions",
                        "تفعيل سياسة التذكير الآلي بالرسائل قبل 24 ساعة",
                        lang,
                    ),
                    value=settings.get("auto_sms_enabled", "1") == "1",
                )
            c_kw = st.text_input(
                tr(
                    "SEO Meta Keywords (comma-separated)",
                    "الكلمات المفتاحية لمحركات البحث (SEO Keywords)",
                    lang,
                ),
                value=settings.get("seo_keywords", ""),
            )
            sub_policy = st.form_submit_button(
                tr("Save Governance & SEO Policy", "حفظ إعدادات العيادة وSEO", lang),
                type="primary",
                width="stretch",
            )
            if sub_policy:
                ok_s, err_s = update_clinic_settings(
                    {
                        "clinic_name": c_name_en,
                        "clinic_name_ar": c_name_ar,
                        "clinic_tagline": c_tag_en,
                        "clinic_tagline_ar": c_tag_ar,
                        "clinic_phone": c_phone,
                        "clinic_address": c_addr,
                        "currency": c_curr,
                        "consultation_fee": str(c_fee),
                        "high_risk_threshold": f"{c_thresh:.2f}",
                        "auto_sms_enabled": "1" if c_sms else "0",
                        "seo_keywords": c_kw,
                    }
                )
                if ok_s:
                    log_audit(
                        user["username"],
                        "UPDATE_SETTINGS",
                        f"Updated clinic governance settings (currency={c_curr}, fee={c_fee}).",
                        user_id=user.get("id"),
                    )
                    st.success(
                        tr(
                            "Clinic policies & SEO settings saved!",
                            "تم حفظ سياسات العيادة وإعدادات SEO بنجاح!",
                            lang,
                        )
                    )
                    st.rerun()
                else:
                    st.error(err_s or "Failed to save settings.")

        st.markdown("---")
        st.subheader(
            tr(
                "Database Disaster Recovery Backup",
                "النسخ الاحتياطي لقاعدة البيانات",
                lang,
            )
        )
        if DB_PATH.exists():
            db_bytes = DB_PATH.read_bytes()
            st.download_button(
                label=tr(
                    "Download Full SQLite Database Backup (.db)",
                    "تنزيل نسخة احتياطية كاملة لقاعدة البيانات (.db)",
                    lang,
                ),
                data=db_bytes,
                file_name=f"medioptima_clinic_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.db",
                mime="application/octet-stream",
            )

    with tab_bench:
        st.subheader(
            tr(
                "Competitive Differentiation: MediOptima AI vs Global Platforms",
                "الميزة التنافسية: مقارنة MediOptima AI مع الأنظمة العالمية",
                lang,
            )
        )
        bench_rows = [
            {
                "cap": tr(
                    "Predictive AI No-Show Engine",
                    "محرك التنبؤ بالغياب بالذكاء الاصطناعي",
                    lang,
                ),
                "zocdoc": tr("Rule-based policies", "قواعد ثابتة تقليدية", lang),
                "doctolib": tr("Basic reminder timings", "تنبيهات زمنية فقط", lang),
                "epic": tr("Paid enterprise add-on", "إضافة سحابية مكلفة", lang),
                "medi": f'<span class="tbl-pill tbl-pill-ok">{tr("Built-in HistGB (81.3% Acc) + What-If", "مدمج (دقة 81.3%) + محاكي التدخل", lang)}</span>',
            },
            {
                "cap": tr(
                    "Cancellation Slot Backfill", "تعويض المواعيد الملغاة تلقائياً", lang
                ),
                "zocdoc": tr("Passive alerts", "إشعارات عامة", lang),
                "doctolib": tr("Broadcast SMS", "إرسال جماعي", lang),
                "epic": tr("Manual Fast Pass queues", "طوابير معقدة يدوياً", lang),
                "medi": f'<span class="tbl-pill tbl-pill-ok">{tr("AI Priority Ranking + 1-Click Allocation", "ترتيب أولوية ذكي + تسكين بنقرة", lang)}</span>',
            },
            {
                "cap": tr(
                    "Arabic RTL + Technical SEO", "دعم العربية (RTL) وبنية SEO", lang
                ),
                "zocdoc": tr("English only", "الإنجليزية فقط", lang),
                "doctolib": tr("European languages only", "لغات أوروبية فقط", lang),
                "epic": tr("Partial localization", "تعريب جزئي", lang),
                "medi": f'<span class="tbl-pill tbl-pill-ok">{tr("100% Arabic Cairo RTL + JSON-LD + Sitemap", "عربي أصيل 100% + Schema + Sitemap", lang)}</span>',
            },
            {
                "cap": tr(
                    "Digital Pass & Calendar Sync",
                    "التذكرة الرقمية وتصدير التقويم",
                    lang,
                ),
                "zocdoc": tr("Confirmation email", "بريد تأكيد نصي", lang),
                "doctolib": tr("App summary", "ملخص داخل التطبيق", lang),
                "epic": tr("MyChart PDF itinerary", "مستند MyChart", lang),
                "medi": f'<span class="tbl-pill tbl-pill-ok">{tr("Printable HTML Pass + RFC .ics Invite", "تذكرة للطباعة + ملف تقويم .ics", lang)}</span>',
            },
        ]
        render_semantic_table(
            bench_rows,
            columns=[
                ("cap", tr("Capability", "المعيار التشغيلي", lang)),
                ("zocdoc", "Zocdoc"),
                ("doctolib", "Doctolib"),
                ("epic", "Epic Cadence"),
                ("medi", "MediOptima AI"),
            ],
            caption=tr("Competitive Matrix", "مصفوفة التفوق التنافسي", lang),
            badge_columns={"medi"},
            lang=lang,
        )
