"""
Patient Management Module
Implements full CRUD functionality, clinical risk profile tracking,
search/filtering, and historical appointment records for clinic patients.
"""

from __future__ import annotations

import pandas as pd
try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    create_patient,
    delete_patient,
    get_appointments,
    get_clinic_settings,
    get_patients,
    update_patient,
)
from utils.i18n import get_lang, t_gender, t_risk, t_spec, t_status, tr
from utils.ui_components import render_page_header, render_semantic_table


def render_patients_page() -> None:
    """Renders the Patient Management page in Streamlit."""
    lang = get_lang()
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr("Patient Records & Management", "سجلات المرضى وإدارة الملفات", lang),
        subtitle=tr(
            "Register, search, update patient clinical profiles, and review historical attendance records.",
            "تسجيل المرضى والبحث في ملفاتهم السريرية وتحديث البيانات ومراجعة سجل الحضور والمواعيد السابقة.",
            lang,
        ),
        icon_key="patients",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("EMR Directory", "دليل السجلات الطبية", lang),
        lang=lang,
    )

    tab_list, tab_add, tab_edit = st.tabs(
        [
            tr("Patient Directory", "دليل المرضى", lang),
            tr("Register New Patient", "تسجيل مريض جديد", lang),
            tr("Edit / Update Patient", "تعديل بيانات مريض", lang),
        ]
    )

    with tab_list:
        col_s1, _col_s2 = st.columns([3, 1])
        with col_s1:
            search_query = st.text_input(
                tr(
                    "🔍 Search Patients (Name, Phone, or Email):",
                    "🔍 البحث عن مريض (بالاسم أو الهاتف أو البريد):",
                    lang,
                ),
                placeholder=tr(
                    "e.g. James, Wilson, 555-1101",
                    "مثال: Maria أو 555-1101",
                    lang,
                ),
            )

        patients = get_patients(search_term=search_query)

        if not patients:
            st.info(
                tr(
                    "No matching patient records found.",
                    "لم يتم العثور على سجلات مرضى مطابقة.",
                    lang,
                )
            )
        else:
            st.markdown(
                tr(
                    f"**Found {len(patients)} Patient Records**",
                    f"**تم العثور على {len(patients)} سجل مريض**",
                    lang,
                )
            )
            table_data = []
            semantic_patients = []
            for p in patients:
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

                cond_str = (
                    ("، ".join(tags) if lang == "ar" else ", ".join(tags))
                    if tags
                    else tr("None", "لا يوجد", lang)
                )
                sms_str = (
                    tr("Enabled", "مفعّل", lang)
                    if p["sms_reminder"]
                    else tr("Disabled", "معطّل", lang)
                )
                full_n = f"{p['first_name']} {p['last_name']}"
                gender_s = t_gender(p["gender"], lang)

                table_data.append(
                    {
                        tr("ID", "المعرف", lang): f"#{p['id']}",
                        tr("Name", "الاسم", lang): full_n,
                        tr("Gender", "النوع", lang): gender_s,
                        tr("Age", "العمر", lang): p["age"],
                        tr("Phone", "الهاتف", lang): p["phone"],
                        tr("Email", "البريد الإلكتروني", lang): p["email"] or "—",
                        tr("Conditions", "الحالة السريرية", lang): cond_str,
                        tr("SMS Reminder", "تذكير SMS", lang): sms_str,
                    }
                )
                semantic_patients.append(
                    {
                        "id": f"#{p['id']}",
                        "name": full_n,
                        "gender": gender_s,
                        "age": str(p["age"]),
                        "phone": p["phone"],
                        "email": p["email"] or "—",
                        "conditions": cond_str,
                        "sms": sms_str,
                    }
                )

            render_semantic_table(
                rows=semantic_patients,
                columns=[
                    ("id", tr("ID", "المعرف", lang)),
                    ("name", tr("Name", "الاسم", lang)),
                    ("gender", tr("Gender", "النوع", lang)),
                    ("age", tr("Age", "العمر", lang)),
                    ("phone", tr("Phone", "الهاتف", lang)),
                    ("email", tr("Email", "البريد الإلكتروني", lang)),
                    ("conditions", tr("Conditions", "الحالة السريرية", lang)),
                    ("sms", tr("SMS", "تذكير SMS", lang)),
                ],
                caption=tr(
                    "Registered Clinic Patients Directory",
                    "دليل سجلات المرضى بالعيادة",
                    lang,
                ),
                ltr_columns={"id", "age", "phone", "email"},
                lang=lang,
            )

            df_pat = pd.DataFrame(table_data)
            st.download_button(
                label=tr(
                    "Export Patient Directory (CSV)",
                    "تصدير دليل المرضى (CSV)",
                    lang,
                ),
                data=df_pat.to_csv(index=False).encode("utf-8"),
                file_name="clinic_patients.csv",
                mime="text/csv",
            )

            # Patient Detail & History Drawer
            st.markdown("---")
            st.subheader(
                tr(
                    "Patient Clinical & Appointment Dossier",
                    "الملف السريري وسجل زيارات المريض",
                    lang,
                )
            )
            patient_map = {
                f"#{p['id']} - {p['first_name']} {p['last_name']}": p for p in patients
            }
            selected_key = st.selectbox(
                tr(
                    "Select Patient to Inspect History:", "اختر المريض لعرض سجله:", lang
                ),
                list(patient_map.keys()),
            )
            sel_pat = patient_map[selected_key]

            col_d1, col_d2 = st.columns([1, 2], gap="large")

            with col_d1:
                st.markdown(
                    f"""
                    <div class="metric-card">
                        <div class="metric-title">{tr("Patient Profile", "بطاقة المريض", lang)}</div>
                        <div style="font-size: 1.25rem; font-weight: bold; margin-bottom: 0.5rem;">
                            {sel_pat["first_name"]} {sel_pat["last_name"]}
                        </div>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Age:", "العمر:", lang)}</strong> {sel_pat["age"]} {tr("years", "سنة", lang)} | <strong>{tr("Gender:", "النوع:", lang)}</strong> {t_gender(sel_pat["gender"], lang)}</p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Phone:", "الهاتف:", lang)}</strong> <span dir="ltr">{sel_pat["phone"]}</span></p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Email:", "البريد:", lang)}</strong> {sel_pat["email"] or tr("Not on file", "غير مسجل", lang)}</p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("SMS Alerts:", "تنبيهات SMS:", lang)}</strong> {tr("Yes", "نعم", lang) if sel_pat["sms_reminder"] else tr("No", "لا", lang)}</p>
                        <hr style="margin: 0.5rem 0;">
                        <p style="font-size: 0.85rem; color: #475569;"><strong>{tr("Notes:", "ملاحظات:", lang)}</strong> {sel_pat["notes"] or tr("No medical remarks recorded.", "لا توجد ملاحظات طبية مسجلة.", lang)}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button(
                    tr("🗑️ Delete Patient Record", "🗑️ حذف سجل المريض", lang),
                    type="secondary",
                    key=f"del_{sel_pat['id']}",
                ) and delete_patient(sel_pat["id"]):
                    st.success(
                        tr(
                            f"Deleted patient #{sel_pat['id']}.",
                            f"تم حذف سجل المريض رقم #{sel_pat['id']}.",
                            lang,
                        )
                    )
                    st.rerun()

            with col_d2:
                st.markdown(f"#### {tr('Appointment History', 'سجل المواعيد', lang)}")
                history = get_appointments(patient_id=sel_pat["id"])
                if not history:
                    st.info(
                        tr(
                            "No prior appointments booked for this patient.",
                            "لا توجد مواعيد مسجلة لهذا المريض حتى الآن.",
                            lang,
                        )
                    )
                else:
                    h_rows = []
                    for h in history:
                        h_rows.append(
                            {
                                tr("Appt ID", "رقم الموعد", lang): f"#{h['id']}",
                                tr("Date", "التاريخ", lang): h["appointment_date"],
                                tr("Time", "الوقت", lang): h["appointment_time"],
                                tr("Doctor", "الطبيب", lang): h["doctor_name"],
                                tr("Specialty", "التخصص", lang): t_spec(
                                    h["doctor_specialization"], lang
                                ),
                                tr("Status", "الحالة", lang): t_status(
                                    h["status"], lang
                                ),
                                tr("Risk Category", "تصنيف المخاطرة", lang): t_risk(
                                    h.get("risk_category"), lang
                                ),
                                tr("Reason", "سبب الزيارة", lang): h.get(
                                    "reason_for_visit"
                                )
                                or "—",
                            }
                        )
                    st.dataframe(pd.DataFrame(h_rows), width="stretch", hide_index=True)

    with tab_add:
        st.subheader(tr("Register a New Patient", "تسجيل مريض جديد", lang))
        with st.form("new_patient_form", clear_on_submit=True):
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                first_name = st.text_input(tr("First Name *", "الاسم الأول *", lang))
                gender = st.selectbox(
                    tr("Gender *", "النوع *", lang),
                    ["F", "M", "Other"],
                    format_func=lambda g: t_gender(g, lang),
                )
                phone = st.text_input(
                    tr("Phone Number *", "رقم الهاتف *", lang),
                    placeholder="+20-100-000-0000",
                )
            with col_f2:
                last_name = st.text_input(tr("Last Name *", "اسم العائلة *", lang))
                age = st.number_input(
                    tr("Age *", "العمر *", lang), min_value=0, max_value=120, value=30
                )
                email = st.text_input(
                    tr("Email Address", "البريد الإلكتروني", lang),
                    placeholder="patient@example.com",
                )

            st.markdown(
                f"#### {tr('Clinical Indicators & Demographics', 'المؤشرات السريرية والخصائص الديموغرافية', lang)}"
            )
            col_c1, col_c2, col_c3 = st.columns(3)
            with col_c1:
                scholarship = st.checkbox(
                    tr(
                        "Bolsa Família / Social Assistance",
                        "دعم اجتماعي / برنامج رعاية",
                        lang,
                    )
                )
                hypertension = st.checkbox(tr("Hypertension", "ارتفاع ضغط الدم", lang))
            with col_c2:
                diabetes = st.checkbox(tr("Diabetes", "مرض السكري", lang))
                alcoholism = st.checkbox(tr("Alcoholism", "إدمان الكحول", lang))
            with col_c3:
                disability = st.checkbox(
                    tr("Disability / Mobility Impairment", "إعاقة / صعوبة حركة", lang)
                )
                sms_reminder = st.checkbox(
                    tr(
                        "Enable Automated SMS Reminders",
                        "تفعيل تذكير الرسائل النصية (SMS)",
                        lang,
                    ),
                    value=True,
                )

            notes = st.text_area(
                tr(
                    "Medical History Notes / Special Accommodations",
                    "ملاحظات التاريخ الطبي / احتياجات خاصة",
                    lang,
                )
            )

            submit_patient = st.form_submit_button(
                tr("Register Patient", "تسجيل المريض", lang), type="primary"
            )

            if submit_patient:
                if not first_name.strip() or not last_name.strip() or not phone.strip():
                    st.error(
                        tr(
                            "First Name, Last Name, and Phone are required.",
                            "الاسم الأول واسم العائلة ورقم الهاتف حقول إلزامية.",
                            lang,
                        )
                    )
                else:
                    p_id = create_patient(
                        {
                            "first_name": first_name,
                            "last_name": last_name,
                            "gender": gender,
                            "age": age,
                            "phone": phone,
                            "email": email,
                            "scholarship": 1 if scholarship else 0,
                            "hypertension": 1 if hypertension else 0,
                            "diabetes": 1 if diabetes else 0,
                            "alcoholism": 1 if alcoholism else 0,
                            "disability": 1 if disability else 0,
                            "sms_reminder": 1 if sms_reminder else 0,
                            "notes": notes,
                        }
                    )
                    st.success(
                        tr(
                            f"Patient successfully registered with ID #{p_id}!",
                            f"تم تسجيل المريض بنجاح برقم ملف #{p_id}!",
                            lang,
                        )
                    )
                    st.rerun()

    with tab_edit:
        st.subheader(tr("Edit Patient Information", "تعديل بيانات المريض", lang))
        patients_all = get_patients()
        if not patients_all:
            st.info(
                tr(
                    "No patients available to edit.",
                    "لا يوجد مرضى متاحون للتعديل.",
                    lang,
                )
            )
        else:
            edit_options = {
                f"#{p['id']} - {p['first_name']} {p['last_name']}": p
                for p in patients_all
            }
            sel_edit_key = st.selectbox(
                tr("Select Patient to Modify:", "اختر المريض المراد تعديله:", lang),
                list(edit_options.keys()),
            )
            curr_p = edit_options[sel_edit_key]

            with st.form("edit_patient_form"):
                col_e1, col_e2 = st.columns(2)
                with col_e1:
                    e_fn = st.text_input(
                        tr("First Name", "الاسم الأول", lang),
                        value=curr_p["first_name"],
                    )
                    e_gender = st.selectbox(
                        tr("Gender", "النوع", lang),
                        ["F", "M", "Other"],
                        index=["F", "M", "Other"].index(curr_p["gender"]),
                        format_func=lambda g: t_gender(g, lang),
                    )
                    e_phone = st.text_input(
                        tr("Phone Number", "رقم الهاتف", lang), value=curr_p["phone"]
                    )
                with col_e2:
                    e_ln = st.text_input(
                        tr("Last Name", "اسم العائلة", lang), value=curr_p["last_name"]
                    )
                    e_age = st.number_input(
                        tr("Age", "العمر", lang),
                        min_value=0,
                        max_value=120,
                        value=int(curr_p["age"]),
                    )
                    e_email = st.text_input(
                        tr("Email Address", "البريد الإلكتروني", lang),
                        value=curr_p["email"] or "",
                    )

                col_ec1, col_ec2, col_ec3 = st.columns(3)
                with col_ec1:
                    e_schol = st.checkbox(
                        tr(
                            "Bolsa Família / Social Assistance",
                            "دعم اجتماعي / برنامج رعاية",
                            lang,
                        ),
                        value=bool(curr_p["scholarship"]),
                    )
                    e_hyp = st.checkbox(
                        tr("Hypertension", "ارتفاع ضغط الدم", lang),
                        value=bool(curr_p["hypertension"]),
                    )
                with col_ec2:
                    e_diab = st.checkbox(
                        tr("Diabetes", "مرض السكري", lang),
                        value=bool(curr_p["diabetes"]),
                    )
                    e_alc = st.checkbox(
                        tr("Alcoholism", "إدمان الكحول", lang),
                        value=bool(curr_p["alcoholism"]),
                    )
                with col_ec3:
                    e_dis = st.checkbox(
                        tr(
                            "Disability / Mobility Impairment",
                            "إعاقة / صعوبة حركة",
                            lang,
                        ),
                        value=bool(curr_p["disability"]),
                    )
                    e_sms = st.checkbox(
                        tr(
                            "Enable Automated SMS Reminders",
                            "تفعيل تذكير الرسائل النصية (SMS)",
                            lang,
                        ),
                        value=bool(curr_p["sms_reminder"]),
                    )

                e_notes = st.text_area(
                    tr("Medical History Notes", "ملاحظات التاريخ الطبي", lang),
                    value=curr_p["notes"] or "",
                )

                save_edit = st.form_submit_button(
                    tr("Save Changes", "حفظ التعديلات", lang), type="primary"
                )

                if save_edit:
                    update_patient(
                        curr_p["id"],
                        {
                            "first_name": e_fn,
                            "last_name": e_ln,
                            "gender": e_gender,
                            "age": e_age,
                            "phone": e_phone,
                            "email": e_email,
                            "scholarship": 1 if e_schol else 0,
                            "hypertension": 1 if e_hyp else 0,
                            "diabetes": 1 if e_diab else 0,
                            "alcoholism": 1 if e_alc else 0,
                            "disability": 1 if e_dis else 0,
                            "sms_reminder": 1 if e_sms else 0,
                            "notes": e_notes,
                        },
                    )
                    st.success(
                        tr(
                            f"Patient #{curr_p['id']} successfully updated!",
                            f"تم تحديث بيانات المريض رقم #{curr_p['id']} بنجاح!",
                            lang,
                        )
                    )
                    st.rerun()
