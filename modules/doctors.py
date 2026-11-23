"""
Doctor Management Module
Provides CRUD operations, specialty categorization, working schedule & break
configuration, unavailable/blocked period management, slot duration settings,
and room assignments for clinic physicians.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    create_blocked_slot,
    create_doctor,
    delete_blocked_slot,
    delete_doctor,
    get_appointments,
    get_blocked_slots,
    get_clinic_settings,
    get_doctors,
    log_audit,
    update_doctor,
)
from utils.i18n import (
    get_lang,
    t_day,
    t_days,
    t_db_error,
    t_plural_ar,
    t_risk,
    t_spec,
    t_status,
    tr,
)
from utils.ui_components import render_page_header, render_semantic_table

DAYS_OF_WEEK = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]
SPECIALTIES = [
    "General Practice",
    "Cardiology",
    "Pediatrics",
    "Dermatology",
    "Orthopedics",
    "Neurology",
    "Ophthalmology",
    "Psychiatry",
    "Endocrinology",
]


def _valid_hhmm(value: str) -> bool:
    try:
        datetime.strptime(value.strip(), "%H:%M")
        return True
    except ValueError:
        return False


def render_doctors_page() -> None:
    """Renders the Doctor Management interface in Streamlit."""
    lang = get_lang()
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr(
            "Doctor & Clinic Staff Management", "إدارة الأطباء والطاقم الطبي", lang
        ),
        subtitle=tr(
            "Configure physician profiles, working shifts, break windows, unavailable periods, "
            "appointment durations, and medical specialties.",
            "إدارة ملفات الأطباء وساعات العمل وفترات الراحة وأوقات التوقف ومدد الكشف والتخصصات الطبية.",
            lang,
        ),
        icon_key="doctors",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Medical Roster", "الكادر الطبي", lang),
        lang=lang,
    )

    tab_list, tab_add, tab_edit, tab_blocked = st.tabs(
        [
            tr("Doctor Directory", "دليل الأطباء", lang),
            tr("Add Doctor", "إضافة طبيب", lang),
            tr("Edit Doctor Profile", "تعديل ملف طبيب", lang),
            tr("Unavailable / Blocked Periods", "فترات عدم التوفر والحظر", lang),
        ]
    )

    with tab_list:
        doctors = get_doctors()

        if not doctors:
            st.info(
                tr(
                    "No doctors currently registered.",
                    "لا يوجد أطباء مسجلون حالياً.",
                    lang,
                )
            )
        else:
            col_k1, col_k2, col_k3 = st.columns(3)
            col_k1.metric(tr("Total Clinicians", "إجمالي الأطباء", lang), len(doctors))
            specialties_count = len({d["specialization"] for d in doctors})
            col_k2.metric(
                tr("Specialties Represented", "التخصصات المتوفرة", lang),
                specialties_count,
            )
            avg_slot = round(
                sum(d["slot_duration_minutes"] for d in doctors) / len(doctors)
            )
            col_k3.metric(
                tr("Avg Slot Duration", "متوسط مدة الكشف", lang),
                t_plural_ar(avg_slot, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang),
            )

            st.markdown(f"#### {tr('Registered Clinicians', 'الأطباء المسجلون', lang)}")
            semantic_docs = []
            for d in doctors:
                b_start = d.get("break_start") or "—"
                b_end = d.get("break_end") or "—"
                break_str = (
                    f"{b_start} - {b_end}"
                    if b_start != "—" and b_end != "—"
                    else tr("None", "لا يوجد", lang)
                )
                slot_mins = int(d["slot_duration_minutes"])
                delay_mins = int(d["current_delay_minutes"])
                semantic_docs.append(
                    {
                        "id": f"#{d['id']}",
                        "name": d["name"],
                        "specialty": t_spec(d["specialization"], lang),
                        "days": t_days(d["working_days"], lang),
                        "hours": f"{d['start_time']} - {d['end_time']}",
                        "break": break_str,
                        "slot": t_plural_ar(
                            slot_mins, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang
                        ),
                        "room": d["room_number"],
                        "delay": t_plural_ar(
                            delay_mins, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang
                        ),
                    }
                )
            render_semantic_table(
                rows=semantic_docs,
                columns=[
                    ("id", tr("ID", "المعرف", lang)),
                    ("name", tr("Physician", "الطبيب", lang)),
                    ("specialty", tr("Specialty", "التخصص", lang)),
                    ("days", tr("Working Days", "أيام العمل", lang)),
                    ("hours", tr("Shift Hours", "ساعات العمل", lang)),
                    ("break", tr("Break", "الاستراحة", lang)),
                    ("slot", tr("Slot Length", "مدة الكشف", lang)),
                    ("room", tr("Room", "الغرفة", lang)),
                    ("delay", tr("Current Delay", "التأخير الحالي", lang)),
                ],
                caption=tr(
                    "Registered Clinic Physicians", "قائمة أطباء العيادة المسجلين", lang
                ),
                ltr_columns={"id", "hours", "break", "room"},
                lang=lang,
            )

            st.markdown("---")
            st.subheader(
                tr(
                    "Clinician Roster & Schedule Overview",
                    "تفاصيل الطبيب وجدول الزيارات",
                    lang,
                )
            )
            doc_map = {
                f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)})": d
                for d in doctors
            }
            sel_doc_key = st.selectbox(
                tr(
                    "Select Doctor to Review Workload:",
                    "اختر الطبيب لمراجعة جدول عمله:",
                    lang,
                ),
                list(doc_map.keys()),
            )
            sel_doc = doc_map[sel_doc_key]

            col_p1, col_p2 = st.columns([1, 2], gap="large")

            with col_p1:
                st.markdown(
                    f"""
                    <div class="metric-card">
                        <div class="metric-title">{t_spec(sel_doc["specialization"], lang)}</div>
                        <div style="font-size: 1.25rem; font-weight: bold; margin-bottom: 0.5rem;">
                            {sel_doc["name"]}
                        </div>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Room:", "الغرفة:", lang)}</strong> #{sel_doc["room_number"]}</p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Phone:", "الهاتف:", lang)}</strong> <span dir="ltr">{sel_doc["phone"]}</span></p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Email:", "البريد:", lang)}</strong> {sel_doc["email"] or tr("Not on file", "غير مسجل", lang)}</p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Working Days:", "أيام العمل:", lang)}</strong> {t_days(sel_doc["working_days"], lang)}</p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Shift Hours:", "مواعيد الدوام:", lang)}</strong> <span dir="ltr">{sel_doc["start_time"]} – {sel_doc["end_time"]}</span></p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Break Window:", "فترة الراحة:", lang)}</strong> <span dir="ltr">{sel_doc.get("break_start", "12:30")} – {sel_doc.get("break_end", "13:30")}</span></p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Standard Slot:", "مدة الكشف:", lang)}</strong> {sel_doc["slot_duration_minutes"]} {tr("minutes", "دقيقة", lang)}</p>
                        <p style="font-size: 0.9rem; margin-bottom: 0.25rem;"><strong>{tr("Current Delay:", "التأخير الحالي:", lang)}</strong> {sel_doc["current_delay_minutes"]} {tr("minutes", "دقيقة", lang)}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.markdown(
                    f"**{tr('⚡ Quick Clinician Delay Adjuster', '⚡ ضبط تأخير الطبيب الفوري', lang)}**"
                )
                del_c1, del_c2, del_c3, del_c4 = st.columns(4)
                with del_c1:
                    if st.button("0 min", key=f"d_0_{sel_doc['id']}", width="stretch"):
                        update_doctor(
                            sel_doc["id"], {**sel_doc, "current_delay_minutes": 0}
                        )
                        u = st.session_state.get("user", {}).get("username", "system")
                        log_audit(
                            u,
                            "UPDATE_DELAY",
                            f"Reset delay for {sel_doc['name']} to 0 min.",
                        )
                        st.rerun()
                with del_c2:
                    if st.button("+5m", key=f"d_5_{sel_doc['id']}", width="stretch"):
                        update_doctor(
                            sel_doc["id"], {**sel_doc, "current_delay_minutes": 5}
                        )
                        u = st.session_state.get("user", {}).get("username", "system")
                        log_audit(
                            u,
                            "UPDATE_DELAY",
                            f"Set delay for {sel_doc['name']} to +5 min.",
                        )
                        st.rerun()
                with del_c3:
                    if st.button("+15m", key=f"d_15_{sel_doc['id']}", width="stretch"):
                        update_doctor(
                            sel_doc["id"], {**sel_doc, "current_delay_minutes": 15}
                        )
                        u = st.session_state.get("user", {}).get("username", "system")
                        log_audit(
                            u,
                            "UPDATE_DELAY",
                            f"Set delay for {sel_doc['name']} to +15 min.",
                        )
                        st.rerun()
                with del_c4:
                    if st.button("+30m", key=f"d_30_{sel_doc['id']}", width="stretch"):
                        update_doctor(
                            sel_doc["id"], {**sel_doc, "current_delay_minutes": 30}
                        )
                        u = st.session_state.get("user", {}).get("username", "system")
                        log_audit(
                            u,
                            "UPDATE_DELAY",
                            f"Set delay for {sel_doc['name']} to +30 min.",
                        )
                        st.rerun()

                st.markdown("<br>", unsafe_allow_html=True)
                if st.button(
                    tr("🗑️ Delete Doctor Record", "🗑️ حذف ملف الطبيب", lang),
                    type="secondary",
                    key=f"del_doc_{sel_doc['id']}",
                ) and delete_doctor(sel_doc["id"]):
                    u = st.session_state.get("user", {}).get("username", "system")
                    log_audit(
                        u,
                        "DELETE_DOCTOR",
                        f"Deleted doctor record #{sel_doc['id']} ({sel_doc['name']}).",
                    )
                    st.success(
                        tr(
                            f"Deleted doctor #{sel_doc['id']}.",
                            f"تم حذف سجل الطبيب رقم #{sel_doc['id']}.",
                            lang,
                        )
                    )
                    st.rerun()

            with col_p2:
                doc_name = sel_doc["name"]
                st.markdown(
                    f"#### {tr(f'Scheduled & Historical Visits for {doc_name}', f'الزيارات المجدولة والسابقة للطبيب {doc_name}', lang)}"
                )
                doc_appts = get_appointments(doctor_id=sel_doc["id"])
                if not doc_appts:
                    st.info(
                        tr(
                            f"No appointments on record for {sel_doc['name']}.",
                            f"لا توجد مواعيد مسجلة للطبيب {sel_doc['name']}.",
                            lang,
                        )
                    )
                else:
                    df_da = pd.DataFrame(
                        [
                            {
                                tr("Appt", "الموعد", lang): f"#{a['id']}",
                                tr("Date", "التاريخ", lang): a["appointment_date"],
                                tr(
                                    "Time", "الوقت", lang
                                ): f"{a['appointment_time']} - {a['end_time']}",
                                tr(
                                    "Patient", "المريض", lang
                                ): f"{a['patient_first_name']} {a['patient_last_name']}",
                                tr("Status", "الحالة", lang): t_status(
                                    a["status"], lang
                                ),
                                tr("Risk", "المخاطرة", lang): t_risk(
                                    a.get("risk_category"), lang
                                ),
                            }
                            for a in doc_appts
                        ]
                    )
                    st.dataframe(df_da, width="stretch", hide_index=True)

    with tab_add:
        st.subheader(tr("Register a New Doctor", "إضافة طبيب جديد", lang))
        with st.form("new_doctor_form", clear_on_submit=True):
            col_d1, col_d2 = st.columns(2)
            with col_d1:
                name = st.text_input(
                    tr("Doctor Name (with title) *", "اسم الطبيب (مع اللقب) *", lang),
                    placeholder=tr("Dr. Jane Doe", "د. أحمد محمود", lang),
                )
                specialty = st.selectbox(
                    tr("Medical Specialization *", "التخصص الطبي *", lang),
                    SPECIALTIES,
                    format_func=lambda s: t_spec(s, lang),
                )
                phone = st.text_input(
                    tr("Direct Phone *", "رقم الهاتف المباشر *", lang),
                    placeholder="+20-100-000-0000",
                )
                email = st.text_input(
                    tr("Email", "البريد الإلكتروني", lang),
                    placeholder="doctor@clinic.org",
                )
                room_number = st.text_input(
                    tr("Room / Office Number *", "رقم الغرفة / العيادة *", lang),
                    value="101",
                )
            with col_d2:
                slot_duration = st.number_input(
                    tr(
                        "Standard Slot Duration (Minutes) *",
                        "مدة الكشف القياسية (بالدقائق) *",
                        lang,
                    ),
                    min_value=10,
                    max_value=120,
                    value=30,
                    step=5,
                )
                start_time = st.text_input(
                    tr("Shift Start Time (HH:MM) *", "بداية الدوام (HH:MM) *", lang),
                    value="09:00",
                )
                end_time = st.text_input(
                    tr("Shift End Time (HH:MM) *", "نهاية الدوام (HH:MM) *", lang),
                    value="17:00",
                )
                break_start = st.text_input(
                    tr("Break Start Time (HH:MM)", "بداية الاستراحة (HH:MM)", lang),
                    value="12:30",
                )
                break_end = st.text_input(
                    tr("Break End Time (HH:MM)", "نهاية الاستراحة (HH:MM)", lang),
                    value="13:30",
                )

            selected_days = st.multiselect(
                tr("Working Days *", "أيام العمل *", lang),
                DAYS_OF_WEEK,
                default=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                format_func=lambda d: t_day(d, lang),
            )

            submit_doc = st.form_submit_button(
                tr("Create Doctor Record", "إنشاء ملف الطبيب", lang), type="primary"
            )

            if submit_doc:
                if not name.strip() or not phone.strip() or not selected_days:
                    st.error(
                        tr(
                            "Name, Phone, and at least one Working Day are required.",
                            "الاسم ورقم الهاتف ويوم عمل واحد على الأقل حقول مطلوبة.",
                            lang,
                        )
                    )
                elif not (
                    _valid_hhmm(start_time)
                    and _valid_hhmm(end_time)
                    and _valid_hhmm(break_start)
                    and _valid_hhmm(break_end)
                ):
                    st.error(
                        tr(
                            "Shift and break times must use valid HH:MM format (e.g. 09:00).",
                            "يجب أن تكون أوقات العمل والاستراحة بصيغة HH:MM الصحيحة (مثل 09:00).",
                            lang,
                        )
                    )
                elif start_time.strip() >= end_time.strip():
                    st.error(
                        tr(
                            "Shift end time must be after shift start time.",
                            "يجب أن يكون وقت نهاية الدوام بعد وقت البداية.",
                            lang,
                        )
                    )
                else:
                    doc_id = create_doctor(
                        {
                            "name": name,
                            "specialization": specialty,
                            "phone": phone,
                            "email": email,
                            "working_days": ",".join(selected_days),
                            "start_time": start_time.strip(),
                            "end_time": end_time.strip(),
                            "break_start": break_start.strip(),
                            "break_end": break_end.strip(),
                            "slot_duration_minutes": slot_duration,
                            "current_delay_minutes": 0,
                            "room_number": room_number.strip(),
                        }
                    )
                    st.success(
                        tr(
                            f"Doctor successfully added with ID #{doc_id}!",
                            f"تمت إضافة الطبيب بنجاح برقم #{doc_id}!",
                            lang,
                        )
                    )
                    st.rerun()

    with tab_edit:
        st.subheader(tr("Modify Doctor Details", "تعديل بيانات الطبيب", lang))
        all_docs = get_doctors()
        if not all_docs:
            st.info(tr("No doctors to edit.", "لا يوجد أطباء متاحون للتعديل.", lang))
        else:
            edit_doc_map = {
                f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)})": d
                for d in all_docs
            }
            sel_e_doc_key = st.selectbox(
                tr("Select Doctor to Edit:", "اختر الطبيب للتعديل:", lang),
                list(edit_doc_map.keys()),
            )
            cur_doc = edit_doc_map[sel_e_doc_key]

            with st.form("edit_doctor_form"):
                col_ed1, col_ed2 = st.columns(2)
                with col_ed1:
                    ed_name = st.text_input(
                        tr("Doctor Name", "اسم الطبيب", lang), value=cur_doc["name"]
                    )
                    cur_spec_idx = (
                        SPECIALTIES.index(cur_doc["specialization"])
                        if cur_doc["specialization"] in SPECIALTIES
                        else 0
                    )
                    ed_spec = st.selectbox(
                        tr("Medical Specialization", "التخصص الطبي", lang),
                        SPECIALTIES,
                        index=cur_spec_idx,
                        format_func=lambda s: t_spec(s, lang),
                    )
                    ed_phone = st.text_input(
                        tr("Phone", "الهاتف", lang), value=cur_doc["phone"]
                    )
                    ed_email = st.text_input(
                        tr("Email", "البريد الإلكتروني", lang),
                        value=cur_doc["email"] or "",
                    )
                    ed_room = st.text_input(
                        tr("Room / Office Number", "رقم الغرفة / العيادة", lang),
                        value=cur_doc["room_number"],
                    )
                with col_ed2:
                    ed_slot = st.number_input(
                        tr("Slot Duration (Minutes)", "مدة الكشف (بالدقائق)", lang),
                        min_value=10,
                        max_value=120,
                        value=int(cur_doc["slot_duration_minutes"]),
                        step=5,
                    )
                    ed_start = st.text_input(
                        tr("Shift Start Time (HH:MM)", "بداية الدوام (HH:MM)", lang),
                        value=cur_doc["start_time"],
                    )
                    ed_end = st.text_input(
                        tr("Shift End Time (HH:MM)", "نهاية الدوام (HH:MM)", lang),
                        value=cur_doc["end_time"],
                    )
                    ed_break_start = st.text_input(
                        tr("Break Start Time (HH:MM)", "بداية الاستراحة (HH:MM)", lang),
                        value=cur_doc.get("break_start") or "12:30",
                    )
                    ed_break_end = st.text_input(
                        tr("Break End Time (HH:MM)", "نهاية الاستراحة (HH:MM)", lang),
                        value=cur_doc.get("break_end") or "13:30",
                    )

                cur_days = [
                    d.strip()
                    for d in cur_doc["working_days"].split(",")
                    if d.strip() in DAYS_OF_WEEK
                ]
                ed_days = st.multiselect(
                    tr("Working Days", "أيام العمل", lang),
                    DAYS_OF_WEEK,
                    default=cur_days,
                    format_func=lambda d: t_day(d, lang),
                )

                save_doc_btn = st.form_submit_button(
                    tr("Save Doctor Changes", "حفظ التعديلات", lang), type="primary"
                )

                if save_doc_btn:
                    if not ed_days:
                        st.error(
                            tr(
                                "At least one working day is required.",
                                "يجب اختيار يوم عمل واحد على الأقل.",
                                lang,
                            )
                        )
                    elif not (_valid_hhmm(ed_start) and _valid_hhmm(ed_end)):
                        st.error(
                            tr(
                                "Shift start and end times must be in HH:MM format.",
                                "يجب إدخال أوقات بداية ونهاية الدوام بصيغة HH:MM.",
                                lang,
                            )
                        )
                    else:
                        update_doctor(
                            cur_doc["id"],
                            {
                                "name": ed_name,
                                "specialization": ed_spec,
                                "phone": ed_phone,
                                "email": ed_email,
                                "working_days": ",".join(ed_days),
                                "start_time": ed_start.strip(),
                                "end_time": ed_end.strip(),
                                "break_start": ed_break_start.strip(),
                                "break_end": ed_break_end.strip(),
                                "slot_duration_minutes": ed_slot,
                                "current_delay_minutes": cur_doc[
                                    "current_delay_minutes"
                                ],
                                "room_number": ed_room.strip(),
                            },
                        )
                        st.success(
                            tr(
                                f"Doctor #{cur_doc['id']} updated successfully!",
                                f"تم تحديث بيانات الطبيب #{cur_doc['id']} بنجاح!",
                                lang,
                            )
                        )
                        st.rerun()

    with tab_blocked:
        st.subheader(
            tr(
                "Doctor Unavailable & Blocked Periods",
                "فترات عدم التوفر والأوقات المحظورة للأطباء",
                lang,
            )
        )
        st.caption(
            tr(
                "Block specific date/time intervals (e.g., meetings, rounds, personal leave) so neither manual booking "
                "nor the Smart Slot Optimizer schedules patients during unavailable periods.",
                "احظر فترات محددة (مثل الاجتماعات أو المرور الطبي أو الإجازات) لمنع الحجز اليدوي والمُحسِّن الذكي من الجدولة خلالها.",
                lang,
            )
        )
        all_docs = get_doctors()
        if not all_docs:
            st.info(tr("Register a doctor first.", "قم بتسجيل طبيب أولاً.", lang))
        else:
            col_bl1, col_bl2 = st.columns([1, 1], gap="large")
            with col_bl1:
                st.markdown(
                    f"#### {tr('➕ Block Unavailable Time Window', '➕ حظر فترة عدم توفر جديدة', lang)}"
                )
                with st.form("add_blocked_slot_form"):
                    b_doc_map = {
                        f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)})": d
                        for d in all_docs
                    }
                    b_doc_key = st.selectbox(
                        tr("Select Doctor:", "اختر الطبيب:", lang),
                        list(b_doc_map.keys()),
                    )
                    b_doc = b_doc_map[b_doc_key]
                    b_date = st.date_input(
                        tr("Unavailable Date:", "تاريخ عدم التوفر:", lang),
                        min_value=date.today(),
                    )
                    b_c1, b_c2 = st.columns(2)
                    with b_c1:
                        b_start = st.text_input(
                            tr("Start Time (HH:MM):", "من الساعة (HH:MM):", lang),
                            value="14:00",
                        )
                    with b_c2:
                        b_end = st.text_input(
                            tr("End Time (HH:MM):", "إلى الساعة (HH:MM):", lang),
                            value="15:00",
                        )
                    b_reason = st.text_input(
                        tr("Reason:", "السبب:", lang),
                        value=tr(
                            "Clinical Meeting / Unavailable",
                            "اجتماع سريري / غير متاح",
                            lang,
                        ),
                    )
                    add_block_btn = st.form_submit_button(
                        tr("Block Time Window", "تأكيد حظر الفترة", lang),
                        type="primary",
                    )
                    if add_block_btn:
                        bid, b_err = create_blocked_slot(
                            {
                                "doctor_id": b_doc["id"],
                                "blocked_date": b_date.strftime("%Y-%m-%d"),
                                "start_time": b_start,
                                "end_time": b_end,
                                "reason": b_reason,
                            }
                        )
                        if b_err:
                            st.error(t_db_error(b_err, lang))
                        else:
                            st.success(
                                tr(
                                    f"Blocked window #{bid} saved for {b_doc['name']} on {b_date.strftime('%Y-%m-%d')}.",
                                    f"تم حفظ فترة الحظر #{bid} للطبيب {b_doc['name']} بتاريخ {b_date.strftime('%Y-%m-%d')}.",
                                    lang,
                                )
                            )
                            st.rerun()

            with col_bl2:
                st.markdown(
                    f"#### {tr('Active Blocked Periods', 'الفترات المحظورة النشطة', lang)}"
                )
                blocked_list = get_blocked_slots()
                if not blocked_list:
                    st.info(
                        tr(
                            "No blocked unavailable periods currently configured.",
                            "لا توجد فترات حظر مسجلة حالياً.",
                            lang,
                        )
                    )
                else:
                    df_bl = pd.DataFrame(
                        [
                            {
                                tr("ID", "المعرف", lang): f"#{b['id']}",
                                tr("Doctor", "الطبيب", lang): b["doctor_name"],
                                tr("Date", "التاريخ", lang): b["blocked_date"],
                                tr(
                                    "Window", "الفترة", lang
                                ): f"{b['start_time']} - {b['end_time']}",
                                tr("Reason", "السبب", lang): b["reason"],
                            }
                            for b in blocked_list
                        ]
                    )
                    st.dataframe(df_bl, width="stretch", hide_index=True)

                    del_map = {
                        f"#{b['id']} - {b['doctor_name']} ({b['blocked_date']} {b['start_time']}-{b['end_time']})": b[
                            "id"
                        ]
                        for b in blocked_list
                    }
                    sel_del_b = st.selectbox(
                        tr("Remove Blocked Period:", "إزالة فترة محظورة:", lang),
                        list(del_map.keys()),
                    )
                    if st.button(
                        tr(
                            "🗑️ Remove Selected Blocked Period",
                            "🗑️ حذف الفترة المحظورة المحددة",
                            lang,
                        ),
                        type="secondary",
                    ) and delete_blocked_slot(del_map[sel_del_b]):
                        st.success(
                            tr("Blocked period removed.", "تمت إزالة فترة الحظر.", lang)
                        )
                        st.rerun()
