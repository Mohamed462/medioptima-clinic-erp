"""
Self-Service Patient Portal Module
Allows patients to inspect upcoming/historical appointments, print digital passes,
book optimal slots directly, and join the clinic waiting list.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    create_appointment,
    create_waiting_entry,
    get_appointments,
    get_clinic_settings,
    get_doctors,
    get_patient_by_id,
    get_patients,
    get_waiting_list,
    log_audit,
    update_appointment_status,
)
from modules.no_show_prediction import predict_noshow
from modules.slot_optimizer import get_candidate_slots_for_day
from utils.i18n import (
    get_lang,
    t_day,
    t_db_error,
    t_priority,
    t_risk,
    t_spec,
    t_status,
    t_tod,
    tr,
)
from utils.ui_components import (
    build_ics_invite,
    build_printable_pass_html,
    render_page_header,
    render_semantic_table,
    status_pill,
)


def _resolve_active_patient(user: dict) -> dict | None:
    """Resolves the patient record linked to the logged-in patient user."""
    pid = user.get("patient_id")
    if pid:
        pat = get_patient_by_id(int(pid))
        if pat:
            return pat
    all_pats = get_patients()
    return all_pats[0] if all_pats else None


def render_patient_portal_page() -> None:
    """Renders the Self-Service Patient Portal."""
    lang = get_lang()
    user = st.session_state.get("user") or {}
    patient = _resolve_active_patient(user)
    clinic_cfg = get_clinic_settings()

    if not patient:
        st.warning(
            tr(
                "No linked patient profile found.",
                "لم يتم العثور على ملف مريض مرتبط بهذا الحساب.",
                lang,
            )
        )
        return

    full_pat_name = f"{patient['first_name']} {patient['last_name']}"
    render_page_header(
        title=tr(
            f"Patient Self-Service Portal — Welcome, {full_pat_name}",
            f"بوابة المريض الذكية — أهلاً بك، {full_pat_name}",
            lang,
        ),
        subtitle=tr(
            "View your confirmed medical visits, download official appointment passes, "
            "self-book zero-conflict slots, or join our priority cancellation waitlist.",
            "استعرض مواعيدك الطبية، اطبع تذكرة الحضور الرسمية، احجز موعدك مباشرة في الفترات المتاحة، أو انضم لقائمة الانتظار.",
            lang,
        ),
        icon_key="portal",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Patient Services", "خدمات المريض", lang),
        lang=lang,
    )

    my_appts = get_appointments(patient_id=patient["id"])
    upcoming = [
        a
        for a in my_appts
        if a["status"] in ("scheduled", "confirmed")
        and a["appointment_date"] >= date.today().strftime("%Y-%m-%d")
    ]
    past_appts = [a for a in my_appts if a not in upcoming]
    my_waitlist = [
        w for w in get_waiting_list() if int(w["patient_id"]) == int(patient["id"])
    ]

    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Upcoming Visits", "المواعيد القادمة", lang)}</div>
                <div class="metric-value" style="color:#0284c7;">{len(upcoming)}</div>
                <div class="metric-caption">{tr("Confirmed & active bookings", "حجوزات نشطة ومؤكدة", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Total Historical Visits", "إجمالي الزيارات", lang)}</div>
                <div class="metric-value">{len(my_appts)}</div>
                <div class="metric-caption">{tr("All clinic consultations", "كافة الاستشارات الطبية", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p3:
        sms_label = (
            tr("Enabled ✓", "مفعّل ✓", lang)
            if patient.get("sms_reminder")
            else tr("Disabled", "معطل", lang)
        )
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("SMS Alerts", "تنبيهات SMS", lang)}</div>
                <div class="metric-value" style="font-size:1.35rem;color:#10b981;">{sms_label}</div>
                <div class="metric-caption">{tr("Automated 24h reminders", "تذكير تلقائي قبل الموعد", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    tab_my_visits, tab_self_book, tab_wait = st.tabs(
        [
            tr("My Appointments & Digital Passes", "مواعيدي وتذاكر الحضور", lang),
            tr("Self-Book Appointment", "حجز موعد جديد ذاتياً", lang),
            tr("Join Priority Waitlist", "الانضمام لقائمة الانتظار", lang),
        ]
    )

    with tab_my_visits:
        if not upcoming:
            st.info(
                tr(
                    "You have no upcoming scheduled visits. Switch to 'Self-Book Appointment' to schedule one!",
                    "لا توجد لديك مواعيد قادمة حالياً. انتقل إلى تبويب «حجز موعد جديد ذاتياً» لحجز استشارتك!",
                    lang,
                )
            )
        else:
            st.subheader(
                tr(
                    "Upcoming Visits & Official Passes",
                    "المواعيد القادمة وتذاكر الحضور",
                    lang,
                )
            )
            c_name = clinic_cfg.get("clinic_name", "MediOptima Medical Center")
            c_addr = clinic_cfg.get("clinic_address", "1200 Medical Innovation Blvd")
            for a in upcoming:
                spec_txt = t_spec(a["doctor_specialization"], lang)
                status_txt = t_status(a["status"], lang)
                risk_txt = t_risk(a.get("risk_category"), lang)
                dir_attr = "rtl" if lang == "ar" else "ltr"

                st.markdown(
                    f"""
                    <div class="appointment-pass" dir="{dir_attr}">
                        <div class="pass-header">
                            <div class="pass-title">{c_name} • {tr("Official Appointment Pass", "تذكرة الموعد الرسمية", lang)} (#{a["id"]})</div>
                            <div class="pass-badge">{status_txt}</div>
                        </div>
                        <div class="pass-body">
                            <div class="pass-col">
                                <div class="pass-label">{tr("Patient Name", "اسم المريض", lang)}</div>
                                <div class="pass-value">{full_pat_name}</div>
                                <div class="pass-label" style="margin-top:0.4rem;">{tr("Reason", "سبب الزيارة", lang)}</div>
                                <div class="pass-value">{a.get("reason_for_visit") or tr("Consultation", "استشارة طبية", lang)}</div>
                            </div>
                            <div class="pass-col">
                                <div class="pass-label">{tr("Attending Clinician", "الطبيب المعالج", lang)}</div>
                                <div class="pass-value">{a["doctor_name"]}</div>
                                <div class="pass-label" style="margin-top:0.4rem;">{tr("Specialty", "التخصص", lang)}</div>
                                <div class="pass-value">{spec_txt}</div>
                            </div>
                            <div class="pass-col">
                                <div class="pass-label">{tr("Date & Time", "التاريخ والوقت", lang)}</div>
                                <div class="pass-value"><span dir="ltr">{a["appointment_date"]}</span> • <span dir="ltr">{a["appointment_time"]}-{a["end_time"]}</span></div>
                                <div class="pass-label" style="margin-top:0.4rem;">{tr("Attendance Confidence", "حالة التأكيد", lang)}</div>
                                <div class="pass-value">{risk_txt}</div>
                            </div>
                        </div>
                        <div class="pass-footer">
                            <div>{tr("Reference", "الرقم المرجعي", lang)}: <code>MED-{a["id"]:05d}-{a["appointment_date"].replace("-", "")}</code></div>
                            <div>{tr("Arrive 10 min early with ID card.", "يرجى الحضور قبل الموعد بـ 10 دقائق مع إثبات الهوية.", lang)}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                p_act1, p_act2, p_act3 = st.columns(3, gap="small")
                with p_act1:
                    st.download_button(
                        label=tr(
                            "Download Printable Ticket",
                            "تحميل تذكرة الطباعة (HTML)",
                            lang,
                        ),
                        data=build_printable_pass_html(
                            {
                                **a,
                                "patient_first_name": patient["first_name"],
                                "patient_last_name": patient["last_name"],
                            },
                            lang=lang,
                            clinic_name=c_name,
                            clinic_address=c_addr,
                        ),
                        file_name=f"medioptima_pass_{a['id']}.html",
                        mime="text/html",
                        width="stretch",
                        key=f"portal_dl_html_{a['id']}",
                    )
                with p_act2:
                    st.download_button(
                        label=tr(
                            "Add to Calendar (.ics)", "إضافة للتقويم (.ics)", lang
                        ),
                        data=build_ics_invite(
                            {
                                **a,
                                "patient_first_name": patient["first_name"],
                                "patient_last_name": patient["last_name"],
                            },
                            clinic_name=c_name,
                            clinic_address=c_addr,
                        ),
                        file_name=f"appointment_{a['id']}.ics",
                        mime="text/calendar",
                        width="stretch",
                        key=f"portal_dl_ics_{a['id']}",
                    )
                with p_act3:
                    if st.button(
                        tr(
                            f"Cancel Appointment #{a['id']}",
                            f"إلغاء الموعد #{a['id']}",
                            lang,
                        ),
                        key=f"portal_cancel_{a['id']}",
                        type="secondary",
                        width="stretch",
                    ) and update_appointment_status(
                        a["id"],
                        "cancelled",
                        "Cancelled via Self-Service Patient Portal",
                    ):
                        log_audit(
                            user.get("username", "patient"),
                            "PATIENT_CANCEL",
                            f"Patient {full_pat_name} cancelled appointment #{a['id']}.",
                            user_id=user.get("id"),
                        )
                        st.success(
                            tr(
                                f"Appointment #{a['id']} cancelled. Slot opened for waiting list backfill!",
                                f"تم إلغاء الموعد #{a['id']} وإتاحة الفترة لقائمة الانتظار!",
                                lang,
                            )
                        )
                        st.rerun()

        if past_appts:
            st.markdown("---")
            st.subheader(tr("Visit History", "سجل الزيارات السابقة", lang))
            hist_rows = [
                {
                    "id": f"#{a['id']}",
                    "date": a["appointment_date"],
                    "time": f"{a['appointment_time']} - {a['end_time']}",
                    "doctor": f"{a['doctor_name']} ({t_spec(a['doctor_specialization'], lang)})",
                    "status": status_pill(a["status"], t_status(a["status"], lang)),
                    "reason": a.get("reason_for_visit") or "—",
                }
                for a in past_appts
            ]
            render_semantic_table(
                rows=hist_rows,
                columns=[
                    ("id", tr("ID", "رقم", lang)),
                    ("date", tr("Date", "التاريخ", lang)),
                    ("time", tr("Time", "الوقت", lang)),
                    ("doctor", tr("Doctor & Specialty", "الطبيب والتخصص", lang)),
                    ("status", tr("Status", "الحالة", lang)),
                    ("reason", tr("Reason", "سبب الزيارة", lang)),
                ],
                caption=tr("Patient Visit History", "سجل زيارات المريض السابقة", lang),
                badge_columns={"status"},
                ltr_columns={"id", "date", "time"},
                lang=lang,
            )

    with tab_self_book:
        st.subheader(tr("Book a New Appointment", "حجز موعد طبي جديد", lang))
        doctors = get_doctors()
        if not doctors:
            st.info(tr("No doctors available.", "لا يوجد أطباء متاحين حالياً.", lang))
        else:
            sc1, sc2 = st.columns(2)
            with sc1:
                doc_map = {
                    f"{d['name']} ({t_spec(d['specialization'], lang)})": d
                    for d in doctors
                }
                sel_doc_k = st.selectbox(
                    tr("Choose Doctor & Specialty:", "اختر الطبيب والتخصص:", lang),
                    list(doc_map.keys()),
                    key="portal_book_doc",
                )
                sel_doc = doc_map[sel_doc_k]
            with sc2:
                sel_date = st.date_input(
                    tr("Choose Preferred Date:", "اختر التاريخ المفضل:", lang),
                    value=date.today() + timedelta(days=1),
                    min_value=date.today(),
                    key="portal_book_date",
                )

            open_slots = get_candidate_slots_for_day(sel_doc, sel_date)
            day_disp = t_day(sel_date.strftime("%A"), lang)
            date_str = sel_date.strftime("%Y-%m-%d")

            if not open_slots:
                st.warning(
                    tr(
                        f"{sel_doc['name']} has no open slots on {date_str} ({day_disp}). Try another day or join the waitlist!",
                        f"لا توجد فترات متاحة مع {sel_doc['name']} بتاريخ {date_str} ({day_disp}). جرّب يوماً آخر أو انضم لقائمة الانتظار!",
                        lang,
                    )
                )
            else:
                slot_options = [
                    f"{s['start_time']} - {s['end_time']}" for s in open_slots
                ]
                chosen_slot = st.selectbox(
                    tr(
                        "Select Available Time Slot:",
                        "اختر الفترة الزمنية المتاحة:",
                        lang,
                    ),
                    slot_options,
                    key="portal_slot_pick",
                )
                reason_in = st.text_input(
                    tr("Reason for Consultation:", "سبب الاستشارة:", lang),
                    placeholder=tr(
                        "e.g. Routine checkup", "مثال: فحص دوري أو متابعة", lang
                    ),
                )
                if st.button(
                    tr("✅ Confirm My Appointment", "✅ تأكيد حجزي الآن", lang),
                    type="primary",
                    key="portal_confirm_book",
                ):
                    start_t, end_t = chosen_slot.split(" - ")
                    pred = predict_noshow(
                        patient=patient,
                        appointment_date=date_str,
                        scheduled_date=date.today().strftime("%Y-%m-%d"),
                        sms_received=int(patient.get("sms_reminder") or 1),
                    )
                    appt_id, err = create_appointment(
                        {
                            "patient_id": patient["id"],
                            "doctor_id": sel_doc["id"],
                            "appointment_date": date_str,
                            "appointment_time": start_t.strip(),
                            "end_time": end_t.strip(),
                            "duration_minutes": int(sel_doc["slot_duration_minutes"]),
                            "status": "scheduled",
                            "predicted_noshow_prob": pred["probability"],
                            "risk_category": pred["risk_category"],
                            "reason_for_visit": reason_in.strip()
                            or "Patient Self-Booking",
                            "sms_sent": int(patient.get("sms_reminder") or 1),
                            "notes": "Booked via Patient Self-Service Portal",
                        }
                    )
                    if err:
                        st.error(t_db_error(err, lang))
                    else:
                        log_audit(
                            user.get("username", "patient"),
                            "PATIENT_SELF_BOOK",
                            f"Patient {full_pat_name} self-booked #{appt_id} with {sel_doc['name']} on {date_str} at {start_t}.",
                            user_id=user.get("id"),
                        )
                        st.success(
                            tr(
                                f"🎉 Appointment #{appt_id} booked for {date_str} at {start_t}!",
                                f"🎉 تم حجز موعدك رقم #{appt_id} بتاريخ {date_str} الساعة {start_t} بنجاح!",
                                lang,
                            )
                        )
                        st.rerun()

    with tab_wait:
        st.subheader(
            tr(
                "Request Early Cancellation Backfill",
                "طلب الانضمام لقائمة الانتظار للتعويض المبكر",
                lang,
            )
        )
        doctors = get_doctors()
        with st.form("portal_waitlist_form", clear_on_submit=True):
            wc1, wc2 = st.columns(2)
            with wc1:
                w_doc_opts = {0: tr("Any Available Doctor", "أي طبيب متاح", lang)}
                for d in doctors:
                    w_doc_opts[d["id"]] = (
                        f"{d['name']} ({t_spec(d['specialization'], lang)})"
                    )
                w_doc_id = st.selectbox(
                    tr("Preferred Doctor:", "الطبيب المفضل:", lang),
                    list(w_doc_opts.keys()),
                    format_func=lambda k: w_doc_opts[k],
                )
                w_tod = st.selectbox(
                    tr("Preferred Time of Day:", "الفترة المفضلة:", lang),
                    ["any", "morning", "afternoon"],
                    format_func=lambda t: t_tod(t, lang),
                )
            with wc2:
                w_date = st.date_input(
                    tr("Preferred Date:", "التاريخ المفضل:", lang),
                    value=date.today() + timedelta(days=1),
                    min_value=date.today(),
                )
                w_prio = st.selectbox(
                    tr("Urgency Level:", "درجة الأولوية:", lang),
                    ["normal", "urgent", "flexible"],
                    format_func=lambda p: t_priority(p, lang),
                )
            w_notes = st.text_input(
                tr("Notes:", "ملاحظات إضافية:", lang),
                placeholder=tr(
                    "Available on short notice", "متاح في حال توفر موعد عاجل", lang
                ),
            )
            if st.form_submit_button(
                tr("⏳ Join Waiting List", "⏳ تسجيل في قائمة الانتظار", lang),
                type="primary",
            ):
                wid = create_waiting_entry(
                    {
                        "patient_id": patient["id"],
                        "doctor_id": w_doc_id if w_doc_id != 0 else None,
                        "preferred_date": w_date.strftime("%Y-%m-%d"),
                        "preferred_time_of_day": w_tod,
                        "priority": w_prio,
                        "status": "waiting",
                        "notes": w_notes.strip(),
                    }
                )
                log_audit(
                    user.get("username", "patient"),
                    "PATIENT_WAITLIST",
                    f"Patient {full_pat_name} joined waitlist (#{wid}) with priority '{w_prio}'.",
                    user_id=user.get("id"),
                )
                st.success(
                    tr(
                        f"Added to waiting list (#{wid}). We will prioritize matching your slot!",
                        f"تم إدراجك في قائمة الانتظار برقم (#{wid}). سيتم ترشيحك لأقرب شاغر مطابق!",
                        lang,
                    )
                )
                st.rerun()

        if my_waitlist:
            st.markdown(
                f"**{tr('My Waitlist Requests:', 'طلبات الانتظار الحالية:', lang)}**"
            )
            df_w = pd.DataFrame(
                [
                    {
                        tr("ID", "الرقم", lang): f"#{w['id']}",
                        tr("Doctor", "الطبيب", lang): w.get("doctor_name")
                        or tr("Any", "أي طبيب", lang),
                        tr("Preferred Date", "التاريخ", lang): w.get("preferred_date")
                        or tr("Any", "أي تاريخ", lang),
                        tr("Time", "الفترة", lang): t_tod(
                            w.get("preferred_time_of_day", "any"), lang
                        ),
                        tr("Priority", "الأولوية", lang): t_priority(
                            w.get("priority", "normal"), lang
                        ),
                        tr("Status", "الحالة", lang): w.get("status", "waiting"),
                    }
                    for w in my_waitlist
                ]
            )
            st.dataframe(df_w, width="stretch", hide_index=True)
