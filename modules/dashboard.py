"""
Executive Clinic Dashboard Module
Displays high-level KPI metric cards and interactive Plotly visual analytics
for appointments, doctor workload, no-show risk distribution, and waiting times.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import plotly.express as px
try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    get_appointments,
    get_blocked_slots,
    get_clinic_settings,
    get_doctors,
    get_patient_by_id,
    get_patients,
    get_waiting_list,
    log_audit,
    update_appointment,
)
from modules.auth import get_allowed_routes
from modules.no_show_prediction import predict_noshow
from modules.slot_optimizer import (
    find_backfill_candidates_for_slot,
    get_open_cancelled_slots,
)
from modules.waiting_time import calculate_waiting_time
from utils.i18n import get_lang, t_plural_ar, t_priority, t_risk, t_status, tr
from utils.ui_components import render_page_header


def _minutes_between(t1: str, t2: str) -> int:
    """Returns elapsed minutes between two HH:MM strings (clamped >= 0)."""
    dt1 = datetime.strptime(t1, "%H:%M")
    dt2 = datetime.strptime(t2, "%H:%M")
    return max(0, int((dt2 - dt1).total_seconds() // 60))


def render_dashboard_page() -> None:
    """Renders the executive clinic dashboard with KPIs and Plotly charts."""
    lang = get_lang()
    user = st.session_state.get("user") or {}
    user_role = str(user.get("role") or "admin")
    allowed_routes = set(get_allowed_routes(user_role))
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr(
            "Executive Clinic Analytics & Operations",
            "لوحة التحليلات التنفيذية وإدارة عمليات العيادة",
            lang,
        ),
        subtitle=tr(
            "Real-time operational visibility into patient volumes, doctor capacity utilization, "
            "attendance risk stratification, and patient queue metrics.",
            "رؤية تشغيلية فورية لحجم الزيارات، نسبة إشغال الأطباء، تصنيف مخاطر الغياب، ومؤشرات قوائم الانتظار.",
            lang,
        ),
        icon_key="dashboard",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Live Operations", "تشغيل حي مباشر", lang),
        lang=lang,
    )

    patients = get_patients()
    doctors = get_doctors()
    appointments = get_appointments()
    waiting_entries = get_waiting_list(status="waiting")

    today_dt = datetime.now()
    today_str = today_dt.strftime("%Y-%m-%d")
    today_weekday = today_dt.strftime("%A")

    total_patients = len(patients)
    total_doctors = len(doctors)
    total_appts = len(appointments)

    today_appts = [a for a in appointments if a["appointment_date"] == today_str]
    completed_appts = [a for a in appointments if a["status"] == "completed"]
    cancelled_appts = [a for a in appointments if a["status"] == "cancelled"]
    noshow_appts = [a for a in appointments if a["status"] == "no-show"]
    high_risk_appts = [
        a
        for a in appointments
        if a.get("risk_category") == "High"
        and a["status"] in ("scheduled", "confirmed")
    ]

    # Calculate average waiting time for active appointments today (no invented fallback)
    active_today = [a for a in today_appts if a["status"] in ("scheduled", "confirmed")]
    today_waits = [
        calculate_waiting_time(
            doctor_id=a["doctor_id"],
            appointment_date=today_str,
            appointment_time=a["appointment_time"],
            appointment_id=a["id"],
        )["estimated_wait_minutes"]
        for a in active_today
    ]

    avg_wait = sum(today_waits) / len(today_waits) if today_waits else 0.0
    visit_plural = t_plural_ar(
        len(active_today),
        "زيارة نشطة",
        "زيارتان نشطتان",
        "زيارات نشطة",
        "active visit",
        "active visits",
        lang,
    )
    wait_caption = (
        tr(
            f"Across {visit_plural} today",
            f"عبر {visit_plural} اليوم",
            lang,
        )
        if active_today
        else tr(
            "No active visits in today's queue",
            "لا توجد زيارات نشطة في طابور اليوم",
            lang,
        )
    )

    # Calculate Today's Clinic Capacity Utilization % (booked+completed today vs open shift minutes)
    avail_shift_mins = 0
    for d in doctors:
        working = [w.strip() for w in d["working_days"].split(",")]
        if today_weekday not in working:
            continue
        shift_len = _minutes_between(d["start_time"], d["end_time"])
        b_s = (d.get("break_start") or "12:30").strip()
        b_e = (d.get("break_end") or "13:30").strip()
        break_len = _minutes_between(b_s, b_e) if b_s < b_e else 0
        blk_len = sum(
            _minutes_between(b["start_time"], b["end_time"])
            for b in get_blocked_slots(doctor_id=d["id"], blocked_date=today_str)
        )
        avail_shift_mins += max(0, shift_len - break_len - blk_len)

    used_today_mins = sum(
        int(a.get("duration_minutes") or 0)
        for a in today_appts
        if a["status"] in ("scheduled", "confirmed", "completed")
    )
    utilization_pct = (
        min(100.0, (used_today_mins / avail_shift_mins) * 100.0)
        if avail_shift_mins > 0
        else 0.0
    )

    # Row 1: KPI Metric Cards
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Total Patients", "إجمالي المرضى", lang)}</div>
                <div class="metric-value">{total_patients}</div>
                <div class="metric-caption">{tr("Registered in system", "مسجلين في النظام", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Active Doctors", "الأطباء النشطون", lang)}</div>
                <div class="metric-value">{total_doctors}</div>
                <div class="metric-caption">{tr(f"Today load: {utilization_pct:.0f}% capacity", f"إشغال اليوم: {utilization_pct:.0f}% من السعة", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Total Bookings", "إجمالي الحجوزات", lang)}</div>
                <div class="metric-value">{total_appts}</div>
                <div class="metric-caption">{tr(f"{len(today_appts)} scheduled today", f"{len(today_appts)} مجدولة لليوم", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Active High Risk", "مخاطر غياب مرتفعة", lang)}</div>
                <div class="metric-value" style="color: #ef4444;">{len(high_risk_appts)}</div>
                <div class="metric-caption">{tr("Requires phone check-in", "تتطلب تأكيداً هاتفياً", lang)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    avg_wait_int = round(avg_wait)
    avg_wait_disp = t_plural_ar(
        avg_wait_int, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang
    )
    with k5:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">{tr("Avg Wait Time", "متوسط وقت الانتظار", lang)}</div>
                <div class="metric-value" style="color: #0284c7;">{avg_wait_disp}</div>
                <div class="metric-caption">{wait_caption}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # Row 2: Secondary status counters
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(tr("Today's Appointments", "مواعيد اليوم", lang), len(today_appts))
    c2.metric(tr("Completed Visits", "الزيارات المكتملة", lang), len(completed_appts))
    c3.metric(tr("Cancellations", "المواعيد الملغاة", lang), len(cancelled_appts))
    c4.metric(tr("No-Show Visits", "حالات عدم الحضور", lang), len(noshow_appts))
    c5.metric(tr("Waiting List Queue", "طابور الانتظار", lang), len(waiting_entries))

    # Row 2.5: Live Operations & Intervention Alerts Center
    open_cancelled = get_open_cancelled_slots()
    unnotified_high_risk = [
        a
        for a in high_risk_appts
        if int(a.get("sms_sent") or 0) == 0 and a["appointment_date"] >= today_str
    ]
    delayed_docs = [d for d in doctors if int(d.get("current_delay_minutes") or 0) > 0]

    st.markdown(
        f"#### {tr('Live Operations & Intervention Alerts', 'تنبيهات العمليات الفورية وإجراءات التدخل', lang)}"
    )
    op1, op2, op3 = st.columns(3, gap="medium")

    with op1:
        if open_cancelled:
            first_open = open_cancelled[0]
            matches = find_backfill_candidates_for_slot(
                first_open["doctor_id"],
                first_open["appointment_date"],
                first_open["appointment_time"],
            )
            if matches:
                top_name = f"{matches[0]['patient_first_name']} {matches[0]['patient_last_name']}"
                top_prio = t_priority(matches[0]["priority"], lang)
                match_txt = tr(
                    f"Top waitlist match: <strong>{top_name}</strong> ({top_prio}).",
                    f"أفضل مرشح بالانتظار: <strong>{top_name}</strong> ({top_prio}).",
                    lang,
                )
            else:
                match_txt = tr(
                    "Open Slot Optimizer to backfill from waiting list.",
                    "افتح مُحسِّن المواعيد لتسكين بديل من قائمة الانتظار.",
                    lang,
                )
            st.markdown(
                f"""
                <div class="op-card op-card-warn">
                    <div class="op-card-title">{tr(f"Open Cancelled Slots ({len(open_cancelled)})", f"مواعيد ملغاة متاحة للتعويض ({len(open_cancelled)})", lang)}</div>
                    <div class="op-card-body">
                        <strong>{first_open["doctor_name"]}</strong> {tr("on", "بتاريخ", lang)} <span dir="ltr">{first_open["appointment_date"]}</span> {tr("at", "الساعة", lang)} <span dir="ltr">{first_open["appointment_time"]}</span><br>
                        {match_txt}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if "optimizer" in allowed_routes and st.button(
                tr("Open Cancellation Backfill", "فتح تعويض الإلغاءات", lang),
                width="stretch",
                key="dash_jump_optimizer",
            ):
                st.session_state["nav_route"] = "optimizer"
                st.rerun()
        else:
            st.markdown(
                f"""
                <div class="op-card op-card-ok">
                    <div class="op-card-title">{tr("Cancelled Slots Status", "حالة المواعيد الملغاة", lang)}</div>
                    <div class="op-card-body">{tr("Zero unallocated future cancelled slots. Schedule is tight.", "لا توجد فترات ملغاة غير مستغلة حالياً. الجدول منتظم بالكامل.", lang)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with op2:
        if unnotified_high_risk:
            hr_plural = t_plural_ar(
                len(unnotified_high_risk),
                "زيارة قادمة عالية المخاطر",
                "زيارتان قادمتان عاليتا المخاطر",
                "زيارات قادمة عالية المخاطر",
                "upcoming high-risk visit",
                "upcoming high-risk visits",
                lang,
            )
            st.markdown(
                f"""
                <div class="op-card op-card-danger">
                    <div class="op-card-title">{tr(f"High-Risk Missing SMS ({len(unnotified_high_risk)})", f"مخاطر مرتفعة بدون رسالة SMS ({len(unnotified_high_risk)})", lang)}</div>
                    <div class="op-card-body">
                        {tr(f"{hr_plural} without SMS confirmation sent yet.", f"{hr_plural} لم يُرسل لها تذكير الرسائل القصيرة (<span dir='ltr'>SMS</span>) بعد.", lang)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                tr(
                    f"Send SMS to {len(unnotified_high_risk)} High-Risk Visit(s)",
                    f"إرسال تذكير SMS لـ {len(unnotified_high_risk)} موعداً",
                    lang,
                ),
                width="stretch",
                key="dash_bulk_sms_btn",
            ):
                updated_cnt = 0
                for ua in unnotified_high_risk:
                    pat = get_patient_by_id(ua["patient_id"])
                    if not pat:
                        continue
                    re_pred = predict_noshow(
                        patient=pat,
                        appointment_date=ua["appointment_date"],
                        scheduled_date=today_str,
                        sms_received=1,
                    )
                    ok, _ = update_appointment(
                        ua["id"],
                        {
                            "patient_id": ua["patient_id"],
                            "doctor_id": ua["doctor_id"],
                            "appointment_date": ua["appointment_date"],
                            "appointment_time": ua["appointment_time"],
                            "end_time": ua["end_time"],
                            "duration_minutes": ua["duration_minutes"],
                            "status": ua["status"],
                            "predicted_noshow_prob": re_pred["probability"],
                            "risk_category": re_pred["risk_category"],
                            "reason_for_visit": ua.get("reason_for_visit") or "",
                            "sms_sent": 1,
                            "notes": ua.get("notes") or "",
                        },
                    )
                    if ok:
                        updated_cnt += 1
                if updated_cnt > 0:
                    current_user = st.session_state.get("user", {}).get(
                        "username", "system"
                    )
                    log_audit(
                        current_user,
                        "TRIGGER_SMS",
                        f"Dispatched SMS reminder and re-scored {updated_cnt} high-risk appointment(s).",
                    )
                    st.toast(
                        tr(
                            f"Dispatched SMS & re-scored {updated_cnt} appointment(s)!",
                            f"تم إرسال تذكير SMS وإعادة تقييم المخاطر لـ {updated_cnt} موعد!",
                            lang,
                        ),
                    )
                    st.rerun()
        else:
            st.markdown(
                f"""
                <div class="op-card op-card-ok">
                    <div class="op-card-title">{tr("SMS Outreach Status", "حالة تذكيرات الرسائل النصية", lang)}</div>
                    <div class="op-card-body">{tr("All upcoming high-risk appointments have SMS reminders active.", "جميع المواعيد عالية المخاطر القادمة مفعّل لها تذكير الرسائل القصيرة (<span dir='ltr'>SMS</span>).", lang)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with op3:
        if delayed_docs:
            delay_items = []
            for d in delayed_docs[:2]:
                d_mins = int(d["current_delay_minutes"])
                d_unit = t_plural_ar(
                    d_mins, "دقيقة", "دقيقتان", "دقائق", "min", "mins", lang
                )
                delay_items.append(
                    f"• <strong>{d['name']}</strong> — <span dir='ltr'>+{d_mins}</span> {d_unit}"
                )
            delay_lines = "<br>".join(delay_items)
            st.markdown(
                f"""
                <div class="op-card op-card-warn">
                    <div class="op-card-title">{tr(f"Active Clinic Delays ({len(delayed_docs)})", f"تأخيرات الأطباء النشطة ({len(delayed_docs)})", lang)}</div>
                    <div class="op-card-body">{delay_lines}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if "doctors" in allowed_routes and st.button(
                tr("Adjust Clinician Delays", "تعديل تأخيرات الأطباء", lang),
                width="stretch",
                key="dash_jump_doctors",
            ):
                st.session_state["nav_route"] = "doctors"
                st.rerun()
        else:
            st.markdown(
                f"""
                <div class="op-card op-card-ok">
                    <div class="op-card-title">{tr("Clinician Punctuality", "التزام الأطباء بالمواعيد", lang)}</div>
                    <div class="op-card-body">{tr("All clinicians are currently running on schedule (0 min delay).", "جميع الأطباء يعملون وفق الجدول المحدد دون أي تأخير (0 دقيقة).", lang)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("---")

    if not appointments:
        st.info(
            tr(
                "No appointment records available to generate charts. Start by booking appointments!",
                "لا توجد بيانات مواعيد لعرض الرسوم البيانية. ابدأ بحجز أول موعد.",
                lang,
            )
        )
        return

    df_appts = pd.DataFrame(appointments)

    # Row 2.5: Analytics Section Header + Clean CSV Export
    col_exp1, col_exp2 = st.columns([3, 1], vertical_alignment="center")
    with col_exp1:
        st.markdown(
            f"#### {tr('Visual Performance & Demand Analytics', 'تحليلات الأداء السريري والطلب على المواعيد', lang)}"
        )
    with col_exp2:
        csv_rep = df_appts.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=tr("Export Clinic Data (CSV)", "تصدير بيانات العيادة (CSV)", lang),
            data=csv_rep,
            file_name=f"clinic_activity_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            width="stretch",
            help=tr(
                "Download all appointments, doctor assignments, and AI risk scores as CSV.",
                "تنزيل جميع المواعيد وتوزيعات الأطباء وتوقعات المخاطر بصيغة CSV.",
                lang,
            ),
        )

    # Row 3: Interactive Plotly Visualizations
    col_chart1, col_chart2 = st.columns([1, 1], gap="large")

    with col_chart1:
        st.markdown(
            f"#### {tr('Appointments by Status', 'توزيع المواعيد حسب الحالة', lang)}"
        )
        df_appts["status_disp"] = df_appts["status"].apply(lambda s: t_status(s, lang))
        status_counts = df_appts["status_disp"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        color_discrete_map = {
            t_status("scheduled", lang): "#38bdf8",
            t_status("confirmed", lang): "#0284c7",
            t_status("completed", lang): "#10b981",
            t_status("cancelled", lang): "#94a3b8",
            t_status("no-show", lang): "#ef4444",
        }
        fig_status = px.pie(
            status_counts,
            values="count",
            names="status",
            color="status",
            color_discrete_map=color_discrete_map,
            hole=0.45,
        )
        fig_status.update_layout(
            height=320, margin={"l": 20, "r": 20, "t": 20, "b": 20}
        )
        st.plotly_chart(fig_status, width="stretch")

    with col_chart2:
        st.markdown(
            f"#### {tr('AI No-Show Risk Stratification', 'تصنيف مخاطر عدم الحضور بالذكاء الاصطناعي', lang)}"
        )
        df_appts["risk_disp"] = (
            df_appts["risk_category"].fillna("Unrated").apply(lambda r: t_risk(r, lang))
        )
        risk_counts = df_appts["risk_disp"].value_counts().reset_index()
        risk_counts.columns = ["risk_category", "count"]
        risk_color_map = {
            t_risk("Low", lang): "#10b981",
            t_risk("Medium", lang): "#f59e0b",
            t_risk("High", lang): "#ef4444",
            t_risk("Unrated", lang): "#cbd5e1",
        }
        fig_risk = px.bar(
            risk_counts,
            x="risk_category",
            y="count",
            color="risk_category",
            color_discrete_map=risk_color_map,
            text="count",
        )
        fig_risk.update_layout(
            height=320,
            margin={"l": 20, "r": 20, "t": 20, "b": 20},
            xaxis_title=tr("Predicted Risk Tier", "مستوى المخاطرة المتوقع", lang),
            yaxis_title=tr("Appointments Count", "عدد المواعيد", lang),
            showlegend=False,
        )
        st.plotly_chart(fig_risk, width="stretch")

    # Row 4: Doctor Workload and Daily Trends
    col_chart3, col_chart4 = st.columns([1, 1], gap="large")

    with col_chart3:
        st.markdown(
            f"#### {tr('Doctor Workload & Consultations', 'حجم عمل الأطباء والاستشارات', lang)}"
        )
        doc_counts = df_appts["doctor_name"].value_counts().reset_index()
        doc_counts.columns = ["doctor_name", "count"]
        fig_doc = px.bar(
            doc_counts,
            x="count",
            y="doctor_name",
            orientation="h",
            color_discrete_sequence=["#0284c7"],
            text="count",
        )
        fig_doc.update_layout(
            height=320,
            margin={"l": 20, "r": 20, "t": 20, "b": 20},
            yaxis={"autorange": "reversed"},
            xaxis_title=tr(
                "Total Appointments Scheduled", "إجمالي المواعيد المجدولة", lang
            ),
            yaxis_title=tr("Attending Physician", "الطبيب المعالج", lang),
            showlegend=False,
        )
        st.plotly_chart(fig_doc, width="stretch")

    with col_chart4:
        st.markdown(
            f"#### {tr('Appointment Volume by Date', 'حجم المواعيد حسب التاريخ', lang)}"
        )
        daily_counts = (
            df_appts.groupby("appointment_date").size().reset_index(name="count")
        )
        daily_counts = daily_counts.sort_values("appointment_date")
        fig_daily = px.line(
            daily_counts,
            x="appointment_date",
            y="count",
            markers=True,
            line_shape="spline",
        )
        fig_daily.update_traces(
            line_color="#0284c7", marker={"size": 8, "color": "#0369a1"}
        )
        fig_daily.update_layout(
            height=320,
            margin={"l": 20, "r": 20, "t": 20, "b": 20},
            xaxis_title=tr("Appointment Date", "تاريخ الموعد", lang),
            yaxis_title=tr("Patient Visits", "عدد الزيارات", lang),
        )
        st.plotly_chart(fig_daily, width="stretch")

    # Row 5: Live Doctor Queue & Wait-Time Profile
    if doctors:
        st.markdown(
            f"#### {tr('Live Doctor Delay & Active Queue Snapshot (Today)', 'ملخص التأخير الفعلي وطوابير الأطباء النشطة (اليوم)', lang)}"
        )
        col_delay = tr("Live Delay (min)", "التأخير الفعلي (دقيقة)", lang)
        col_wait = tr("Avg Est. Wait (min)", "متوسط الانتظار المتوقع (دقيقة)", lang)
        doc_wait_rows = []
        for d in doctors:
            d_today = [a for a in active_today if a["doctor_id"] == d["id"]]
            d_waits = [
                calculate_waiting_time(
                    d["id"], today_str, a["appointment_time"], appointment_id=a["id"]
                )["estimated_wait_minutes"]
                for a in d_today
            ]
            doc_wait_rows.append(
                {
                    "Doctor": d["name"],
                    "Specialty": d["specialization"],
                    "Active Today": len(d_today),
                    col_delay: int(d.get("current_delay_minutes", 0)),
                    col_wait: round(sum(d_waits) / len(d_waits), 1)
                    if d_waits
                    else float(d.get("current_delay_minutes", 0)),
                }
            )
        fig_doc_wait = px.bar(
            pd.DataFrame(doc_wait_rows),
            x="Doctor",
            y=[col_delay, col_wait],
            barmode="group",
            color_discrete_sequence=["#94a3b8", "#0284c7"],
        )
        fig_doc_wait.update_layout(
            height=300,
            margin={"l": 20, "r": 20, "t": 20, "b": 20},
            xaxis_title="",
            yaxis_title=tr("Minutes", "الدقائق", lang),
            legend_title=tr("Metric", "المؤشر", lang),
        )
        st.plotly_chart(fig_doc_wait, width="stretch")
