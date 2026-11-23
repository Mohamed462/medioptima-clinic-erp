"""
Explainable Waiting-Time Estimation Module
Implements deterministic queuing theory calculations to estimate realistic patient
waiting times based on queue position, individual consultation durations ahead,
and live clinician delay. (Explicitly rule-based and transparent, not an ML model.)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
try:
    import plotly.express as px
except ImportError:  # Queue calculations are available without charting packages.
    px = None
try:
    import streamlit as st
except ImportError:  # Queue calculation is used by the ASGI API without Streamlit.
    st = None

from database.db import (
    DB_PATH,
    get_appointments,
    get_clinic_settings,
    get_doctor_by_id,
    get_doctors,
    update_doctor,
)
from utils.i18n import get_lang, t_risk, t_spec, t_status, tr
from utils.ui_components import render_page_header


def calculate_waiting_time(
    doctor_id: int,
    appointment_date: str,
    appointment_time: str,
    appointment_id: int | None = None,
    db_path: Path = DB_PATH,
    lang: str | None = None,
) -> dict[str, Any]:
    """
    Computes explainable waiting time in minutes using deterministic queuing logic.
    Formula:
      Waiting Time = Doctor Current Delay + Sum(Variance Buffer for each active patient ahead)
      where each patient ahead contributes max(2, round(duration_minutes * 0.14)) minutes
      (e.g., 30-min visit -> +4 min, 20-min visit -> +3 min, 45-min visit -> +6 min).
    """
    active_lang = lang or get_lang()
    doctor = get_doctor_by_id(doctor_id, db_path=db_path)
    if not doctor:
        return {
            "estimated_wait_minutes": 0,
            "patients_ahead": 0,
            "doctor_delay": 0,
            "queue_slippage": 0,
            "slot_duration": 0,
            "expected_call_time": appointment_time,
            "within_shift": False,
            "explanation": tr(
                "Doctor not found.", "لم يتم العثور على الطبيب.", active_lang
            ),
            "active_ahead_list": [],
        }

    doc_delay = int(doctor.get("current_delay_minutes", 0))
    slot_duration = int(doctor.get("slot_duration_minutes", 30))

    appt_date_obj = datetime.strptime(appointment_date, "%Y-%m-%d").date()
    day_name = appt_date_obj.strftime("%A")
    allowed_days = [d.strip() for d in doctor["working_days"].split(",")]
    within_shift = (
        day_name in allowed_days
        and doctor["start_time"] <= appointment_time < doctor["end_time"]
    )

    day_appts = get_appointments(
        appointment_date=appointment_date, doctor_id=doctor_id, db_path=db_path
    )

    patients_ahead = 0
    queue_slippage = 0
    active_ahead_list: list[dict[str, Any]] = []

    for appt in day_appts:
        if appointment_id and appt["id"] == appointment_id:
            continue
        if appt["appointment_time"] < appointment_time and appt["status"] in (
            "scheduled",
            "confirmed",
        ):
            patients_ahead += 1
            dur = int(appt.get("duration_minutes") or slot_duration)
            queue_slippage += max(2, round(dur * 0.14))
            active_ahead_list.append(appt)

    total_wait_minutes = doc_delay + queue_slippage

    appt_dt = datetime.strptime(
        f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M"
    )
    expected_call_dt = appt_dt + timedelta(minutes=total_wait_minutes)

    explanation = tr(
        f"{patients_ahead} active patient(s) ahead (+{queue_slippage} min duration-weighted "
        f"queue variance) + Doctor running clinic delay ({doc_delay} min) = "
        f"{total_wait_minutes} minutes estimated wait.",
        f"{patients_ahead} مريض نشط بالانتظار قبلك (+{queue_slippage} دقيقة تبايناً زمنياً للطابور) "
        f"+ تأخير الطبيب الحالي ({doc_delay} دقيقة) = {total_wait_minutes} دقيقة انتظار متوقع.",
        active_lang,
    )

    return {
        "estimated_wait_minutes": total_wait_minutes,
        "patients_ahead": patients_ahead,
        "doctor_delay": doc_delay,
        "queue_slippage": queue_slippage,
        "slot_duration": slot_duration,
        "expected_call_time": expected_call_dt.strftime("%H:%M"),
        "within_shift": within_shift,
        "explanation": explanation,
        "active_ahead_list": active_ahead_list,
    }


def render_waiting_time_page() -> None:
    """Renders the Waiting-Time Estimation & Queue Management page in Streamlit."""
    lang = get_lang()
    min_unit = tr("min", "دقيقة", lang)
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr(
            "Explainable Waiting-Time Estimation & Queue Tracker",
            "حاسبة وقت الانتظار القابلة للتفسير ومتابعة الطوابير",
            lang,
        ),
        subtitle=tr(
            "A deterministic, transparent queuing calculator (not a black-box ML model) that estimates "
            "patient waiting times from active queue depth, preceding consultation durations, and live doctor delay.",
            "حاسبة طوابير حتمية وشفافة تقدّر وقت انتظار المريض بناءً على عدد المرضى السابقين ومدد كشوفاتهم وتأخير الطبيب الفعلي.",
            lang,
        ),
        icon_key="waiting",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Queue Engine", "محرك الطوابير", lang),
        lang=lang,
    )

    doctors = get_doctors()
    if not doctors:
        st.warning(
            tr("No doctors registered yet.", "لا يوجد أطباء مسجلون حتى الآن.", lang)
        )
        return

    col_ctrl, col_main = st.columns([1, 2], gap="large")

    with col_ctrl:
        st.subheader(tr("Select Clinic Track", "تحديد مسار العيادة", lang))
        doc_options = {
            f"{d['name']} ({t_spec(d['specialization'], lang)} - {tr('Room', 'غرفة', lang)} {d['room_number']})": d
            for d in doctors
        }
        selected_doc_key = st.selectbox(
            tr("Attending Doctor:", "الطبيب المعالج:", lang), list(doc_options.keys())
        )
        selected_doctor = doc_options[selected_doc_key]

        target_date = st.date_input(
            tr("Date:", "التاريخ:", lang), value=datetime.now().date()
        )
        target_date_str = target_date.strftime("%Y-%m-%d")

        st.markdown("---")
        st.markdown(
            f"#### {tr('Clinician Delay Adjustment', 'ضبط تأخير الطبيب الفعلي', lang)}"
        )
        st.caption(
            tr(
                "Reception or nursing staff can adjust the doctor's live running delay "
                "if an earlier consultation ran long.",
                "يمكن لموظف الاستقبال أو التمريض تحديث تأخير الطبيب الفعلي إذا استغرق كشف سابق وقتاً أطول.",
                lang,
            )
        )

        curr_delay = selected_doctor.get("current_delay_minutes", 0)
        new_delay = st.number_input(
            tr(
                "Current Doctor Delay (Minutes):",
                "التأخير الحالي للطبيب (بالدقائق):",
                lang,
            ),
            min_value=0,
            max_value=180,
            value=int(curr_delay),
            step=5,
        )

        if st.button(
            tr("💾 Update Live Doctor Delay", "💾 تحديث التأخير الفعلي للطبيب", lang),
            type="secondary",
            width="stretch",
        ):
            updated_doc = dict(selected_doctor)
            updated_doc["current_delay_minutes"] = new_delay
            if update_doctor(selected_doctor["id"], updated_doc):
                st.success(
                    tr(
                        f"Updated live delay for {selected_doctor['name']} to {new_delay} minutes.",
                        f"تم تحديث التأخير الفعلي للطبيب {selected_doctor['name']} إلى {new_delay} دقيقة.",
                        lang,
                    )
                )
                st.rerun()

    with col_main:
        st.subheader(
            tr(
                f"Queue Status: {selected_doctor['name']} — {target_date_str}",
                f"حالة الطابور: {selected_doctor['name']} — {target_date_str}",
                lang,
            )
        )

        appts = get_appointments(
            appointment_date=target_date_str, doctor_id=selected_doctor["id"]
        )

        if not appts:
            st.info(
                tr(
                    f"No appointments scheduled for {selected_doctor['name']} on {target_date_str}.",
                    f"لا توجد مواعيد مجدولة للطبيب {selected_doctor['name']} بتاريخ {target_date_str}.",
                    lang,
                )
            )
        else:
            active_appts = [
                a for a in appts if a["status"] in ("scheduled", "confirmed")
            ]
            k1, k2, k3 = st.columns(3)
            k1.metric(tr("Scheduled Today", "مواعيد اليوم", lang), len(appts))
            k2.metric(
                tr("Remaining in Queue", "المتبقون في الطابور", lang), len(active_appts)
            )
            k3.metric(
                tr("Doctor Running Delay", "التأخير التشغيلي للطبيب", lang),
                f"{selected_doctor.get('current_delay_minutes', 0)} {min_unit}",
            )

            st.markdown(
                f"#### {tr('Patient Schedule & Waiting Times', 'جدول المرضى وأوقات الانتظار', lang)}"
            )

            col_id = tr("ID", "المعرف", lang)
            col_time = tr("Time", "الوقت", lang)
            col_dur = tr("Duration", "المدة", lang)
            col_pat = tr("Patient", "المريض", lang)
            col_stat = tr("Status", "الحالة", lang)
            col_ahead = tr("Patients Ahead", "المرضى قبله", lang)
            col_est = tr("Est. Wait (Min)", "الانتظار المتوقع (د)", lang)
            col_call = tr("Expected Call", "الدخول المتوقع", lang)
            col_risk = tr("Risk", "المخاطرة", lang)

            table_rows = []
            for a in appts:
                wait_info = calculate_waiting_time(
                    doctor_id=selected_doctor["id"],
                    appointment_date=target_date_str,
                    appointment_time=a["appointment_time"],
                    appointment_id=a["id"],
                )
                is_active = a["status"] in ("scheduled", "confirmed")
                table_rows.append(
                    {
                        col_id: f"#{a['id']}",
                        "raw_id": a["id"],
                        "raw_status": a["status"],
                        "raw_time": a["appointment_time"],
                        "raw_dur": f"{a['duration_minutes']} {min_unit}",
                        "raw_pat": f"{a['patient_first_name']} {a['patient_last_name']}",
                        col_time: a["appointment_time"],
                        col_dur: f"{a['duration_minutes']} {min_unit}",
                        col_pat: f"{a['patient_first_name']} {a['patient_last_name']}",
                        col_stat: t_status(a["status"], lang),
                        col_ahead: wait_info["patients_ahead"] if is_active else 0,
                        col_est: wait_info["estimated_wait_minutes"]
                        if is_active
                        else 0,
                        col_call: wait_info["expected_call_time"] if is_active else "—",
                        col_risk: t_risk(a.get("risk_category"), lang),
                    }
                )

            df_queue = pd.DataFrame(table_rows).drop(
                columns=["raw_id", "raw_status", "raw_time", "raw_dur", "raw_pat"]
            )
            st.dataframe(df_queue, width="stretch", hide_index=True)

            st.markdown("---")
            st.markdown(
                f"#### {tr('🔍 Patient Waiting-Time Explainer', '🔍 تفصيل حساب وقت الانتظار للمريض', lang)}"
            )
            patient_select_opts = {
                f"#{r['raw_id']} - {r['raw_pat']} ({r['raw_time']})": r
                for r in table_rows
                if r["raw_status"] in ("scheduled", "confirmed")
            }

            if patient_select_opts:
                selected_pat_key = st.selectbox(
                    tr("Inspect Patient Breakdown:", "اختر المريض لعرض التفصيل:", lang),
                    list(patient_select_opts.keys()),
                )
                selected_row = patient_select_opts[selected_pat_key]

                w_detail = calculate_waiting_time(
                    doctor_id=selected_doctor["id"],
                    appointment_date=target_date_str,
                    appointment_time=selected_row["raw_time"],
                    appointment_id=selected_row["raw_id"],
                )

                st.markdown(
                    f"""
                    <div class="info-box">
                        <strong>{tr("Deterministic Queuing Breakdown:", "التفصيل الحسابي الدقيق للطابور:", lang)}</strong><br>
                        • {tr("Scheduled Slot:", "الموعد المجدول:", lang)} <strong><span dir="ltr">{selected_row["raw_time"]}</span></strong> ({selected_row["raw_dur"]})<br>
                        • {tr("Active Patients Ahead in Queue:", "عدد المرضى النشطين قبلك:", lang)} <strong>{w_detail["patients_ahead"]}</strong><br>
                        • {tr("Duration-Weighted Queue Slippage:", "تباين الطابور الموزون بالمدة:", lang)} <strong>+{w_detail["queue_slippage"]} {tr("minutes", "دقيقة", lang)}</strong><br>
                        • {tr("Doctor Live Delay:", "تأخير الطبيب الفعلي:", lang)} <strong>+{w_detail["doctor_delay"]} {tr("minutes", "دقيقة", lang)}</strong><br>
                        • <strong>{tr(f"Total Estimated Wait: {w_detail['estimated_wait_minutes']} minutes", f"إجمالي الانتظار المتوقع: {w_detail['estimated_wait_minutes']} دقيقة", lang)}</strong><br>
                        • <strong>{tr(f"Expected Room Entry: {w_detail['expected_call_time']}", f"الوقت المتوقع لدخول العيادة: {w_detail['expected_call_time']}", lang)}</strong>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.info(
                    tr(
                        "No active appointments currently pending in this queue.",
                        "لا توجد مواعيد نشطة قيد الانتظار في هذا الطابور حالياً.",
                        lang,
                    )
                )

    # Clinic-wide Queue Comparison Chart
    st.markdown("---")
    st.subheader(
        tr(
            f"📊 Clinic-Wide Queue & Wait Comparison ({target_date_str})",
            f"📊 مقارنة الطوابير وأوقات الانتظار على مستوى العيادة ({target_date_str})",
            lang,
        )
    )
    clinic_rows = []
    col_doc = tr("Doctor", "الطبيب", lang)
    col_spec_c = tr("Specialty", "التخصص", lang)
    col_active_q = tr("Active Queue", "الطابور النشط", lang)
    col_avg_w = tr("Avg Est. Wait (min)", "متوسط الانتظار (دقيقة)", lang)
    col_run_d = tr("Running Delay (min)", "التأخير الفعلي (دقيقة)", lang)

    for doc in doctors:
        d_appts = get_appointments(
            appointment_date=target_date_str, doctor_id=doc["id"]
        )
        d_active = [a for a in d_appts if a["status"] in ("scheduled", "confirmed")]
        waits = [
            calculate_waiting_time(
                doc["id"],
                target_date_str,
                a["appointment_time"],
                appointment_id=a["id"],
            )["estimated_wait_minutes"]
            for a in d_active
        ]
        avg_d_wait = (
            round(sum(waits) / len(waits), 1)
            if waits
            else float(doc.get("current_delay_minutes", 0))
        )
        clinic_rows.append(
            {
                col_doc: doc["name"],
                col_spec_c: t_spec(doc["specialization"], lang),
                col_active_q: len(d_active),
                col_avg_w: avg_d_wait,
                col_run_d: int(doc.get("current_delay_minutes", 0)),
            }
        )

    df_clinic = pd.DataFrame(clinic_rows)
    fig_wait = px.bar(
        df_clinic,
        x=col_doc,
        y=col_avg_w,
        color=col_spec_c,
        text=col_avg_w,
        hover_data=[col_active_q, col_run_d],
    )
    fig_wait.update_layout(
        height=300,
        margin={"l": 20, "r": 20, "t": 20, "b": 20},
        yaxis_title=tr("Estimated Wait (Minutes)", "الانتظار المتوقع (بالدقائق)", lang),
        xaxis_title="",
    )
    st.plotly_chart(fig_wait, width="stretch")
