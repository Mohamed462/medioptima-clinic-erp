"""
Appointment Management Module
Provides full booking lifecycle (view, create, edit/reschedule, status transition,
delete), atomic conflict & availability validation, real-time AI No-Show risk
scoring, inline waiting-list backfill preview on cancellation, and audit logging.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd
import plotly.express as px
try:
    import streamlit as st
except ImportError:  # The supported Next.js/Starlette product does not use Streamlit.
    st = None

from database.db import (
    calculate_end_time,
    create_appointment,
    delete_appointment,
    get_appointment_history,
    get_appointments,
    get_blocked_slots,
    get_clinic_settings,
    get_doctors,
    get_patients,
    log_audit,
    update_appointment,
    update_appointment_status,
)
from modules.no_show_prediction import predict_noshow
from modules.slot_optimizer import (
    find_backfill_candidates_for_slot,
    get_candidate_slots_for_day,
)
from utils.i18n import (
    get_lang,
    t_day,
    t_db_error,
    t_priority,
    t_risk,
    t_spec,
    t_status,
    tr,
)
from utils.ui_components import (
    build_ics_invite,
    build_printable_pass_html,
    render_page_header,
    render_semantic_table,
    risk_pill,
    status_pill,
)


def render_appointments_page() -> None:
    """Renders the Appointment Management interface in Streamlit."""
    lang = get_lang()
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr("Clinic Appointment Management", "إدارة وجدولة المواعيد الطبية", lang),
        subtitle=tr(
            "Schedule, edit, filter, and manage patient visits with strict validation against "
            "double-booking, past times, doctor breaks, and unavailable periods.",
            "حجز المواعيد وتعديلها وفلترتها وإدارة حالاتها مع منع الحجز المزدوج والأوقات الماضية وفترات الاستراحة والحظر تلقائياً.",
            lang,
        ),
        icon_key="appointments",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Scheduling Core", "نواة الجدولة الذكية", lang),
        lang=lang,
    )

    tab_list, tab_timeline, tab_book, tab_edit, tab_manage = st.tabs(
        [
            tr("View & Filter Appointments", "عرض وفلترة المواعيد", lang),
            tr("Visual Daily Schedule Grid", "الجدول الزمني اليومي", lang),
            tr("Schedule New Appointment", "حجز موعد جديد", lang),
            tr("Edit / Reschedule", "تعديل / إعادة جدولة", lang),
            tr("Status, Cancel & Audit", "الحالات والإلغاء والمراجعة", lang),
        ]
    )

    doctors = get_doctors()
    patients = get_patients()

    if not doctors or not patients:
        st.warning(
            tr(
                "Please ensure at least one doctor and one patient are registered before booking appointments.",
                "يرجى التأكد من تسجيل طبيب واحد ومريض واحد على الأقل قبل حجز المواعيد.",
                lang,
            )
        )
        return

    with tab_list:
        st.subheader(tr("Appointment Schedule Ledger", "سجل المواعيد الكامل", lang))

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            date_filter = st.date_input(
                tr(
                    "Filter by Date (Leave empty for all):",
                    "تصفية حسب التاريخ (اتركه فارغاً للكل):",
                    lang,
                ),
                value=None,
            )
            date_filter_str = date_filter.strftime("%Y-%m-%d") if date_filter else None
        with f2:
            doc_filter_ids = [0] + [d["id"] for d in doctors]
            doc_name_by_id = {d["id"]: f"#{d['id']} - {d['name']}" for d in doctors}
            current_user = st.session_state.get("user") or {}
            default_doc_idx = 0
            if (
                current_user.get("role") == "doctor"
                and current_user.get("doctor_id") in doc_filter_ids
            ):
                default_doc_idx = doc_filter_ids.index(current_user["doctor_id"])
            sel_doc_id = st.selectbox(
                tr("Filter by Doctor:", "تصفية حسب الطبيب:", lang),
                doc_filter_ids,
                index=default_doc_idx,
                format_func=lambda did: (
                    tr("All Doctors", "جميع الأطباء", lang)
                    if did == 0
                    else doc_name_by_id[did]
                ),
            )
            doc_filter_id = None if sel_doc_id == 0 else sel_doc_id
        with f3:
            status_filter = st.selectbox(
                tr("Filter by Status:", "تصفية حسب الحالة:", lang),
                ["All", "scheduled", "confirmed", "completed", "cancelled", "no-show"],
                format_func=lambda s: (
                    tr("All", "الكل", lang) if s == "All" else t_status(s, lang)
                ),
            )
        with f4:
            risk_filter = st.selectbox(
                tr("Filter by AI Risk Category:", "تصفية حسب مخاطرة الغياب:", lang),
                ["All", "Low", "Medium", "High"],
                format_func=lambda r: (
                    tr("All", "الكل", lang) if r == "All" else t_risk(r, lang)
                ),
            )

        appts = get_appointments(
            appointment_date=date_filter_str,
            doctor_id=doc_filter_id,
            status=status_filter,
            risk_category=risk_filter,
        )

        st.markdown(
            tr(
                f"**Found {len(appts)} Appointments Matching Filters**",
                f"**تم العثور على {len(appts)} موعداً مطابقاً**",
                lang,
            )
        )

        if not appts:
            st.info(
                tr(
                    "No appointments match the selected filter criteria.",
                    "لا توجد مواعيد تطابق معايير التصفية المحددة.",
                    lang,
                )
            )
        else:
            table_rows = []
            semantic_rows = []
            for a in appts:
                risk = t_risk(a.get("risk_category"), lang)
                prob = (
                    f"{a['predicted_noshow_prob'] * 100:.0f}%"
                    if a.get("predicted_noshow_prob") is not None
                    else "—"
                )
                status_label = t_status(a["status"], lang)
                spec_label = t_spec(a["doctor_specialization"], lang)
                pat_full = f"{a['patient_first_name']} {a['patient_last_name']}"
                time_win = f"{a['appointment_time']} - {a['end_time']}"

                table_rows.append(
                    {
                        tr("Appt ID", "رقم الموعد", lang): f"#{a['id']}",
                        tr("Date", "التاريخ", lang): a["appointment_date"],
                        tr("Time", "الوقت", lang): time_win,
                        tr("Patient", "المريض", lang): pat_full,
                        tr("Phone", "الهاتف", lang): a["patient_phone"],
                        tr("Doctor", "الطبيب", lang): a["doctor_name"],
                        tr("Specialty", "التخصص", lang): spec_label,
                        tr("Status", "الحالة", lang): status_label,
                        tr("No-Show Risk", "مخاطرة الغياب", lang): f"{risk} ({prob})",
                        tr("Reason", "سبب الزيارة", lang): a.get("reason_for_visit")
                        or "—",
                    }
                )
                semantic_rows.append(
                    {
                        "id": f"#{a['id']}",
                        "date": a["appointment_date"],
                        "time": time_win,
                        "patient": pat_full,
                        "phone": a["patient_phone"],
                        "doctor": f"{a['doctor_name']} ({spec_label})",
                        "status": status_pill(a["status"], status_label),
                        "risk": risk_pill(a.get("risk_category"), f"{risk} ({prob})"),
                        "reason": a.get("reason_for_visit") or "—",
                    }
                )

            render_semantic_table(
                rows=semantic_rows,
                columns=[
                    ("id", tr("ID", "رقم", lang)),
                    ("date", tr("Date", "التاريخ", lang)),
                    ("time", tr("Time", "الوقت", lang)),
                    ("patient", tr("Patient", "المريض", lang)),
                    ("phone", tr("Phone", "الهاتف", lang)),
                    ("doctor", tr("Doctor & Specialty", "الطبيب والتخصص", lang)),
                    ("status", tr("Status", "الحالة", lang)),
                    ("risk", tr("No-Show Risk", "مخاطرة الغياب", lang)),
                    ("reason", tr("Reason", "سبب الزيارة", lang)),
                ],
                caption=tr(
                    "Clinic Appointments Ledger", "سجل المواعيد الطبية بالعيادة", lang
                ),
                badge_columns={"status", "risk"},
                ltr_columns={"id", "date", "time", "phone"},
                lang=lang,
            )

            df_display = pd.DataFrame(table_rows)
            csv_data = df_display.to_csv(index=False).encode("utf-8")
            col_exp1, col_exp2 = st.columns([1, 1], gap="medium")
            with col_exp1:
                st.download_button(
                    label=tr(
                        "Export Filtered Appointments to CSV / Excel",
                        "تصدير المواعيد المفلترة إلى CSV / Excel",
                        lang,
                    ),
                    data=csv_data,
                    file_name=f"clinic_appointments_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv",
                    width="stretch",
                    help=tr(
                        "Download current appointments table as CSV format compatible with Microsoft Excel.",
                        "تنزيل جدول المواعيد الحالي بصيغة CSV متوافقة مع Microsoft Excel.",
                        lang,
                    ),
                )
            with (
                col_exp2,
                st.expander(
                    tr(
                        "Generate Patient Digital Appointment Pass",
                        "إصدار بطاقة / تذكرة الموعد للمريض",
                        lang,
                    )
                ),
            ):
                pass_map = {
                    f"#{a['id']} - {a['patient_first_name']} {a['patient_last_name']} ({a['appointment_date']} {a['appointment_time']})": a
                    for a in appts
                }
                if pass_map:
                    sel_pass_k = st.selectbox(
                        tr("Select Appointment:", "اختر الموعد للطباعة:", lang),
                        list(pass_map.keys()),
                        key="pass_select_appt",
                    )
                    sel_a = pass_map[sel_pass_k]
                    risk_txt = t_risk(sel_a.get("risk_category"), lang)
                    status_txt = t_status(sel_a["status"], lang)
                    spec_txt = t_spec(sel_a["doctor_specialization"], lang)
                    c_name = clinic_cfg.get("clinic_name", "MediOptima Medical Center")
                    c_addr = clinic_cfg.get(
                        "clinic_address", "1200 Medical Innovation Blvd"
                    )

                    pass_html = f"""
                        <div class="appointment-pass" dir="{"rtl" if lang == "ar" else "ltr"}">
                            <div class="pass-header">
                                <div class="pass-title">{c_name} • {tr("Official Appointment Pass", "تذكرة الموعد الرسمية", lang)}</div>
                                <div class="pass-badge">{status_txt}</div>
                            </div>
                            <div class="pass-body">
                                <div class="pass-col">
                                    <div class="pass-label">{tr("Patient Name", "اسم المريض", lang)}</div>
                                    <div class="pass-value">{sel_a["patient_first_name"]} {sel_a["patient_last_name"]}</div>
                                    <div class="pass-label" style="margin-top:0.4rem;">{tr("Phone", "الهاتف", lang)}</div>
                                    <div class="pass-value"><span dir="ltr">{sel_a["patient_phone"]}</span></div>
                                </div>
                                <div class="pass-col">
                                    <div class="pass-label">{tr("Attending Clinician", "الطبيب المعالج", lang)}</div>
                                    <div class="pass-value">{sel_a["doctor_name"]}</div>
                                    <div class="pass-label" style="margin-top:0.4rem;">{tr("Specialty", "التخصص", lang)}</div>
                                    <div class="pass-value">{spec_txt}</div>
                                </div>
                                <div class="pass-col">
                                    <div class="pass-label">{tr("Date & Time", "التاريخ والوقت", lang)}</div>
                                    <div class="pass-value"><span dir="ltr">{sel_a["appointment_date"]}</span> • <span dir="ltr">{sel_a["appointment_time"]}-{sel_a["end_time"]}</span></div>
                                    <div class="pass-label" style="margin-top:0.4rem;">{tr("Attendance Risk Tier", "فئة مخاطرة الحضور", lang)}</div>
                                    <div class="pass-value">{risk_txt}</div>
                                </div>
                            </div>
                            <div class="pass-footer">
                                <div>{tr("Booking Reference", "الرقم المرجعي", lang)}: <code>MED-{sel_a["id"]:05d}-{sel_a["appointment_date"].replace("-", "")}</code></div>
                                <div>{tr("Please arrive 10 minutes prior to scheduled start time.", "يرجى الحضور قبل الموعد بـ 10 دقائق لتسجيل الوصول.", lang)}</div>
                            </div>
                        </div>
                        """
                    st.markdown(pass_html, unsafe_allow_html=True)
                    dl1, dl2 = st.columns(2, gap="small")
                    with dl1:
                        st.download_button(
                            label=tr(
                                "Download Printable Ticket (HTML)",
                                "تحميل التذكرة للطباعة (HTML)",
                                lang,
                            ),
                            data=build_printable_pass_html(
                                sel_a,
                                lang=lang,
                                clinic_name=c_name,
                                clinic_address=c_addr,
                            ),
                            file_name=f"medioptima_pass_{sel_a['id']}.html",
                            mime="text/html",
                            width="stretch",
                            key=f"appt_dl_html_{sel_a['id']}",
                        )
                    with dl2:
                        st.download_button(
                            label=tr(
                                "Add to Calendar (.ics)",
                                "إضافة إلى التقويم (.ics)",
                                lang,
                            ),
                            data=build_ics_invite(
                                sel_a, clinic_name=c_name, clinic_address=c_addr
                            ),
                            file_name=f"appointment_{sel_a['id']}.ics",
                            mime="text/calendar",
                            width="stretch",
                            key=f"appt_dl_ics_{sel_a['id']}",
                        )

    with tab_timeline:
        st.subheader(
            tr(
                "Visual Daily Doctor Schedule & Slot Availability Grid",
                "الجدول الزمني اليومي للأطباء وتوفر الفترات",
                lang,
            )
        )
        st.caption(
            tr(
                "Interactive timeline across clinicians displaying booked visits, break windows, blocked periods, and open candidate slots.",
                "خط زمني تفاعلي عبر الأطباء يعرض الزيارات المحجوزة وفترات الراحة والحظر والفترات المتاحة للحجز.",
                lang,
            )
        )
        grid_date = st.date_input(
            tr("Inspect Schedule for Date:", "عرض الجدول ليوم:", lang),
            value=date.today(),
            key="visual_grid_date",
        )
        grid_date_str = grid_date.strftime("%Y-%m-%d")
        grid_day_name = grid_date.strftime("%A")
        grid_day_disp = t_day(grid_day_name, lang)

        cat_booked = tr("Booked Visit", "موعد محجوز", lang)
        cat_completed = tr("Completed", "مكتمل", lang)
        cat_break = tr("Break Window", "فترة استراحة", lang)
        cat_blocked = tr("Blocked Period", "فترة محظورة", lang)
        cat_cancelled = tr("Cancelled (Open)", "ملغي (متاح)", lang)
        cat_noshow = tr("No-Show", "لم يحضر", lang)

        timeline_rows: list[dict[str, str]] = []
        day_appts_all = get_appointments(appointment_date=grid_date_str)

        for d in doctors:
            working_list = [w.strip() for w in d["working_days"].split(",")]
            if grid_day_name not in working_list:
                continue

            doc_label = f"{d['name']} ({t_spec(d['specialization'], lang)})"
            b_s = (d.get("break_start") or "12:30").strip()
            b_e = (d.get("break_end") or "13:30").strip()
            if b_s and b_e and b_s < b_e:
                timeline_rows.append(
                    {
                        "Doctor": doc_label,
                        "Start": f"{grid_date_str} {b_s}",
                        "Finish": f"{grid_date_str} {b_e}",
                        "Category": cat_break,
                        "Detail": f"{tr('Break', 'استراحة', lang)} ({b_s} - {b_e})",
                    }
                )

            for blk in get_blocked_slots(doctor_id=d["id"], blocked_date=grid_date_str):
                timeline_rows.append(
                    {
                        "Doctor": doc_label,
                        "Start": f"{grid_date_str} {blk['start_time']}",
                        "Finish": f"{grid_date_str} {blk['end_time']}",
                        "Category": cat_blocked,
                        "Detail": blk.get("reason") or cat_blocked,
                    }
                )

            for a in day_appts_all:
                if a["doctor_id"] != d["id"]:
                    continue
                if a["status"] == "cancelled":
                    cat = cat_cancelled
                elif a["status"] == "completed":
                    cat = cat_completed
                elif a["status"] == "no-show":
                    cat = cat_noshow
                else:
                    cat = cat_booked
                timeline_rows.append(
                    {
                        "Doctor": doc_label,
                        "Start": f"{grid_date_str} {a['appointment_time']}",
                        "Finish": f"{grid_date_str} {a['end_time']}",
                        "Category": cat,
                        "Detail": f"#{a['id']} {a['patient_first_name']} {a['patient_last_name']} ({t_status(a['status'], lang)})",
                    }
                )

        if timeline_rows:
            df_tl = pd.DataFrame(timeline_rows)
            fig_tl = px.timeline(
                df_tl,
                x_start="Start",
                x_end="Finish",
                y="Doctor",
                color="Category",
                hover_name="Detail",
                color_discrete_map={
                    cat_booked: "#0284c7",
                    cat_completed: "#10b981",
                    cat_break: "#cbd5e1",
                    cat_blocked: "#f59e0b",
                    cat_cancelled: "#94a3b8",
                    cat_noshow: "#ef4444",
                },
            )
            fig_tl.update_yaxes(autorange="reversed")
            fig_tl.update_layout(
                height=max(260, len(doctors) * 65),
                margin={"l": 20, "r": 20, "t": 20, "b": 20},
                xaxis_title=tr(
                    f"Clinic Hours ({grid_date_str}, {grid_day_disp})",
                    f"ساعات العمل ({grid_date_str}، {grid_day_disp})",
                    lang,
                ),
                yaxis_title="",
                legend_title=tr("Category", "التصنيف", lang),
            )
            st.plotly_chart(fig_tl, width="stretch")
        else:
            st.info(
                tr(
                    f"No active clinician shifts or scheduled blocks on {grid_date_str} ({grid_day_disp}).",
                    f"لا توجد مناوبات أطباء أو فترات مجدولة بتاريخ {grid_date_str} ({grid_day_disp}).",
                    lang,
                )
            )

        st.markdown(
            f"#### {tr('Open Available Slots by Clinician', 'المواعيد الشاغرة المتاحة لكل طبيب', lang)}"
        )
        for d in doctors:
            open_doc_slots = get_candidate_slots_for_day(d, grid_date)
            if open_doc_slots:
                pills_html = "".join(
                    f'<span class="slot-pill" dir="ltr">{s["start_time"]}–{s["end_time"]}</span>'
                    for s in open_doc_slots[:14]
                )
                extra_n = len(open_doc_slots) - 14
                extra_txt = (
                    tr(
                        f" <em>(+{extra_n} more)</em>",
                        f' <span style="font-style:italic;color:#64748b;margin-right:0.35rem;">(+{extra_n} فترة إضافية)</span>',
                        lang,
                    )
                    if extra_n > 0
                    else ""
                )
                shift_lbl = tr("Shift", "الدوام", lang)
                st.markdown(
                    f"**{d['name']}** ({t_spec(d['specialization'], lang)} • {shift_lbl} <span dir='ltr'>{d['start_time']}–{d['end_time']}</span>):<br>"
                    f"{pills_html}{extra_txt}",
                    unsafe_allow_html=True,
                )
            else:
                st.caption(
                    tr(
                        f"• {d['name']} ({t_spec(d['specialization'], lang)}): No open slots on {grid_date_str} ({grid_day_disp}).",
                        f"• {d['name']} ({t_spec(d['specialization'], lang)}): لا توجد فترات شاغرة بتاريخ {grid_date_str} ({grid_day_disp}).",
                        lang,
                    )
                )

    with tab_book:
        st.subheader(tr("Schedule an Appointment", "حجز موعد جديد", lang))
        st.caption(
            tr(
                "Double-booking, past dates/times, non-working days, break windows, and doctor blocked periods are automatically prevented.",
                "يتم منع الحجز المزدوج والأوقات الماضية وأيام الإجازات وفترات الراحة والحظر تلقائياً.",
                lang,
            )
        )

        with st.expander(
            tr(
                "🔍 Quick Open-Slot & Constraints Check (Optional Helper)",
                "🔍 فحص سريع للفترات المتاحة والقيود (مساعد اختياري)",
                lang,
            )
        ):
            hc1, hc2 = st.columns(2)
            with hc1:
                helper_doc_map = {
                    f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)})": d
                    for d in doctors
                }
                helper_doc_key = st.selectbox(
                    tr("Preview Doctor Availability:", "معاينة توفر الطبيب:", lang),
                    list(helper_doc_map.keys()),
                    key="book_helper_doc",
                )
                helper_doc = helper_doc_map[helper_doc_key]
            with hc2:
                helper_date = st.date_input(
                    tr("Preview Date:", "تاريخ المعاينة:", lang),
                    value=date.today() + timedelta(days=1),
                    min_value=date.today(),
                    key="book_helper_date",
                )
            helper_slots = get_candidate_slots_for_day(helper_doc, helper_date)
            helper_blocks = get_blocked_slots(
                doctor_id=helper_doc["id"],
                blocked_date=helper_date.strftime("%Y-%m-%d"),
            )
            if helper_slots:
                st.markdown(
                    tr(
                        f"**{len(helper_slots)} Open Slots on {helper_date.strftime('%Y-%m-%d')}** "
                        f"(Break: `{helper_doc.get('break_start', '12:30')}-{helper_doc.get('break_end', '13:30')}`): ",
                        f"**{len(helper_slots)} فترة متاحة بتاريخ {helper_date.strftime('%Y-%m-%d')}** "
                        f"(الاستراحة: `{helper_doc.get('break_start', '12:30')}-{helper_doc.get('break_end', '13:30')}`): ",
                        lang,
                    )
                    + "، ".join(f"`{s['start_time']}`" for s in helper_slots[:12])
                )
            else:
                st.warning(
                    tr(
                        f"No open slots available for {helper_doc['name']} on {helper_date.strftime('%Y-%m-%d')}.",
                        f"لا توجد فترات شاغرة للطبيب {helper_doc['name']} بتاريخ {helper_date.strftime('%Y-%m-%d')}.",
                        lang,
                    )
                )
            if helper_blocks:
                blk_txt = "؛ ".join(
                    f"{b['start_time']}-{b['end_time']} ({b.get('reason') or tr('Blocked', 'محظور', lang)})"
                    for b in helper_blocks
                )
                st.caption(
                    tr(
                        f"🚫 Blocked intervals on this date: {blk_txt}",
                        f"🚫 الفترات المحظورة في هذا التاريخ: {blk_txt}",
                        lang,
                    )
                )

        with st.form("book_appointment_form"):
            col_b1, col_b2 = st.columns(2)

            with col_b1:
                pat_select = {
                    f"#{p['id']} - {p['first_name']} {p['last_name']} ({tr('Age', 'العمر', lang)}: {p['age']})": p
                    for p in patients
                }
                sel_p_key = st.selectbox(
                    tr("Select Patient *", "اختر المريض *", lang),
                    list(pat_select.keys()),
                )
                sel_pat = pat_select[sel_p_key]

                doc_select = {
                    f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)} | {d['start_time']}-{d['end_time']}, {tr('Break', 'الاستراحة', lang)} {d.get('break_start', '12:30')}-{d.get('break_end', '13:30')})": d
                    for d in doctors
                }
                sel_d_key = st.selectbox(
                    tr("Select Doctor *", "اختر الطبيب *", lang),
                    list(doc_select.keys()),
                )
                sel_doc = doc_select[sel_d_key]

                visit_reason = st.text_input(
                    tr("Reason for Visit", "سبب الزيارة", lang),
                    placeholder=tr(
                        "e.g. Follow-up consultation, Routine checkup",
                        "مثال: متابعة دورية أو كشف عام",
                        lang,
                    ),
                )

            with col_b2:
                default_book_date = date.today() + timedelta(days=1)
                appt_date_in = st.date_input(
                    tr("Appointment Date *", "تاريخ الموعد *", lang),
                    value=default_book_date,
                    min_value=date.today(),
                )
                appt_time_in = st.text_input(
                    tr(
                        "Appointment Start Time (HH:MM) *",
                        "وقت بدء الموعد (HH:MM) *",
                        lang,
                    ),
                    value=sel_doc["start_time"],
                )
                duration_in = st.number_input(
                    tr("Duration (Minutes) *", "مدة الموعد (بالدقائق) *", lang),
                    min_value=10,
                    max_value=120,
                    value=int(sel_doc["slot_duration_minutes"]),
                    step=5,
                )
                sms_flag = st.checkbox(
                    tr(
                        "Queue Automated SMS Reminder",
                        "جدولة رسالة تذكير تلقائية (SMS)",
                        lang,
                    ),
                    value=True,
                )

            notes_in = st.text_area(
                tr(
                    "Booking Remarks / Clinical Instructions",
                    "ملاحظات الحجز / تعليمات سريرية",
                    lang,
                )
            )

            submit_booking = st.form_submit_button(
                tr("⚡ Validate & Book Appointment", "⚡ التحقق وتأكيد الحجز", lang),
                type="primary",
            )

            if submit_booking:
                date_str = appt_date_in.strftime("%Y-%m-%d")
                time_str = appt_time_in.strip()

                try:
                    end_str = calculate_end_time(time_str, int(duration_in))
                except (ValueError, TypeError):
                    st.error(
                        tr(
                            "Invalid time format. Please use HH:MM (e.g. 09:30, 14:00).",
                            "صيغة الوقت غير صحيحة. يرجى استخدام صيغة HH:MM (مثل 09:30 أو 14:00).",
                            lang,
                        )
                    )
                else:
                    pred = predict_noshow(
                        patient=sel_pat,
                        appointment_date=date_str,
                        scheduled_date=date.today().strftime("%Y-%m-%d"),
                        sms_received=1 if sms_flag else 0,
                    )

                    appt_payload = {
                        "patient_id": sel_pat["id"],
                        "doctor_id": sel_doc["id"],
                        "appointment_date": date_str,
                        "appointment_time": time_str,
                        "end_time": end_str,
                        "duration_minutes": int(duration_in),
                        "status": "scheduled",
                        "predicted_noshow_prob": pred["probability"],
                        "risk_category": pred["risk_category"],
                        "reason_for_visit": visit_reason,
                        "sms_sent": 1 if sms_flag else 0,
                        "notes": notes_in,
                    }

                    appt_id, err = create_appointment(appt_payload)

                    if err:
                        st.error(
                            tr("❌ Booking Rejected: ", "❌ تم رفض الحجز: ", lang)
                            + t_db_error(err, lang)
                        )
                    else:
                        current_user = st.session_state.get("user", {}).get(
                            "username", "system"
                        )
                        log_audit(
                            current_user,
                            "BOOK_APPT",
                            f"Booked appointment #{appt_id} with {sel_doc['name']} for patient {sel_pat['first_name']} {sel_pat['last_name']} on {date_str} at {time_str}.",
                        )
                        st.success(
                            tr(
                                f"✅ Appointment #{appt_id} confirmed for {date_str} at {time_str}! "
                                f"AI No-Show Risk Assessment: **{pred['risk_category']}** ({pred['probability'] * 100:.1f}% probability).",
                                f"✅ تم تأكيد الموعد رقم #{appt_id} بتاريخ {date_str} الساعة {time_str}! "
                                f"تقييم الذكاء الاصطناعي لمخاطرة الغياب: **{t_risk(pred['risk_category'], lang)}** (احتمالية {pred['probability'] * 100:.1f}%).",
                                lang,
                            )
                        )
                        st.rerun()

    with tab_edit:
        st.subheader(
            tr(
                "Edit or Reschedule an Existing Appointment",
                "تعديل أو إعادة جدولة موعد قائم",
                lang,
            )
        )
        st.caption(
            tr(
                "Modify the assigned doctor, patient, date, time, duration, or clinical notes. "
                "All schedule constraints and AI no-show risk scores are recalculated automatically.",
                "عدّل الطبيب أو المريض أو التاريخ أو الوقت أو المدة؛ وتُعاد حسابات القيود ومخاطر الغياب تلقائياً.",
                lang,
            )
        )
        all_appts_edit = get_appointments()
        if not all_appts_edit:
            st.info(
                tr(
                    "No appointments currently on record to edit.",
                    "لا توجد مواعيد مسجلة حالياً للتعديل.",
                    lang,
                )
            )
        else:
            edit_map = {
                f"#{a['id']} - {a['patient_first_name']} {a['patient_last_name']} | {a['doctor_name']} | {a['appointment_date']} {a['appointment_time']} [{t_status(a['status'], lang)}]": a
                for a in all_appts_edit
            }
            sel_edit_key = st.selectbox(
                tr(
                    "Select Appointment to Edit / Reschedule:",
                    "اختر الموعد للتعديل أو إعادة الجدولة:",
                    lang,
                ),
                list(edit_map.keys()),
            )
            cur_a = edit_map[sel_edit_key]

            with st.form("edit_appointment_form"):
                col_e1, col_e2 = st.columns(2)
                pat_ids_list = [p["id"] for p in patients]
                doc_ids_list = [d["id"] for d in doctors]
                pat_labels = [
                    f"#{p['id']} - {p['first_name']} {p['last_name']} ({tr('Age', 'العمر', lang)}: {p['age']})"
                    for p in patients
                ]
                doc_labels = [
                    f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)})"
                    for d in doctors
                ]

                cur_p_idx = (
                    pat_ids_list.index(cur_a["patient_id"])
                    if cur_a["patient_id"] in pat_ids_list
                    else 0
                )
                cur_d_idx = (
                    doc_ids_list.index(cur_a["doctor_id"])
                    if cur_a["doctor_id"] in doc_ids_list
                    else 0
                )

                with col_e1:
                    ed_p_idx = st.selectbox(
                        tr("Patient:", "المريض:", lang),
                        range(len(patients)),
                        index=cur_p_idx,
                        format_func=lambda i: pat_labels[i],
                    )
                    ed_d_idx = st.selectbox(
                        tr("Doctor:", "الطبيب:", lang),
                        range(len(doctors)),
                        index=cur_d_idx,
                        format_func=lambda i: doc_labels[i],
                    )
                    ed_reason = st.text_input(
                        tr("Reason for Visit:", "سبب الزيارة:", lang),
                        value=cur_a.get("reason_for_visit") or "",
                    )
                    status_opts = [
                        "scheduled",
                        "confirmed",
                        "completed",
                        "cancelled",
                        "no-show",
                    ]
                    ed_status = st.selectbox(
                        tr("Status:", "الحالة:", lang),
                        status_opts,
                        index=status_opts.index(cur_a["status"]),
                        format_func=lambda s: t_status(s, lang),
                    )

                with col_e2:
                    cur_d_obj = datetime.strptime(
                        cur_a["appointment_date"], "%Y-%m-%d"
                    ).date()
                    ed_date = st.date_input(
                        tr("Appointment Date:", "تاريخ الموعد:", lang), value=cur_d_obj
                    )
                    ed_time = st.text_input(
                        tr("Start Time (HH:MM):", "وقت البدء (HH:MM):", lang),
                        value=cur_a["appointment_time"],
                    )
                    ed_dur = st.number_input(
                        tr("Duration (Minutes):", "المدة (بالدقائق):", lang),
                        min_value=10,
                        max_value=120,
                        value=int(cur_a["duration_minutes"]),
                        step=5,
                    )
                    ed_sms = st.checkbox(
                        tr(
                            "SMS Reminder Queued/Sent", "تم إرسال/جدولة تذكير SMS", lang
                        ),
                        value=bool(cur_a.get("sms_sent", 0)),
                    )

                ed_notes = st.text_area(
                    tr("Clinical Notes:", "ملاحظات سريرية:", lang),
                    value=cur_a.get("notes") or "",
                )
                save_edit_btn = st.form_submit_button(
                    tr(
                        "💾 Validate & Save Appointment Changes",
                        "💾 التحقق وحفظ التعديلات",
                        lang,
                    ),
                    type="primary",
                )

                if save_edit_btn:
                    ed_pat = patients[ed_p_idx]
                    ed_doc = doctors[ed_d_idx]
                    ed_date_str = ed_date.strftime("%Y-%m-%d")
                    ed_time_str = ed_time.strip()
                    try:
                        ed_end_str = calculate_end_time(ed_time_str, int(ed_dur))
                    except (ValueError, TypeError):
                        st.error(
                            tr(
                                "Invalid time format. Expected HH:MM.",
                                "صيغة الوقت غير صحيحة. المتوقع HH:MM.",
                                lang,
                            )
                        )
                    else:
                        new_pred = predict_noshow(
                            patient=ed_pat,
                            appointment_date=ed_date_str,
                            scheduled_date=date.today().strftime("%Y-%m-%d"),
                            sms_received=1 if ed_sms else 0,
                        )
                        ok, err = update_appointment(
                            cur_a["id"],
                            {
                                "patient_id": ed_pat["id"],
                                "doctor_id": ed_doc["id"],
                                "appointment_date": ed_date_str,
                                "appointment_time": ed_time_str,
                                "end_time": ed_end_str,
                                "duration_minutes": int(ed_dur),
                                "status": ed_status,
                                "predicted_noshow_prob": new_pred["probability"],
                                "risk_category": new_pred["risk_category"],
                                "reason_for_visit": ed_reason,
                                "sms_sent": 1 if ed_sms else 0,
                                "notes": ed_notes,
                            },
                        )
                        if not ok:
                            st.error(
                                tr("❌ Update Rejected: ", "❌ تم رفض التعديل: ", lang)
                                + t_db_error(err or "", lang)
                            )
                        else:
                            st.success(
                                tr(
                                    f"✅ Appointment #{cur_a['id']} updated! "
                                    f"Updated AI Risk: **{new_pred['risk_category']}** ({new_pred['probability'] * 100:.1f}%).",
                                    f"✅ تم تحديث الموعد رقم #{cur_a['id']}! "
                                    f"المخاطرة المحدثة: **{t_risk(new_pred['risk_category'], lang)}** ({new_pred['probability'] * 100:.1f}%).",
                                    lang,
                                )
                            )
                            st.rerun()

    with tab_manage:
        st.subheader(
            tr(
                "Manage Status, Cancellations & Audit Trail",
                "إدارة الحالات والإلغاءات وسجل التدقيق",
                lang,
            )
        )
        st.caption(
            tr(
                "Transition appointment progress (Confirmed, Completed, Cancelled, No-Show) and view audit logs.",
                "تحديث حالة الموعد (مؤكد، مكتمل، ملغي، لم يحضر) ومراجعة سجل التغييرات الكامل.",
                lang,
            )
        )

        # Persistent banner after a cancellation triggers backfill discovery
        last_canc = st.session_state.pop("last_cancelled_appt", None)
        if last_canc:
            matches = find_backfill_candidates_for_slot(
                doctor_id=last_canc["doctor_id"],
                appointment_date=last_canc["appointment_date"],
                appointment_time=last_canc["appointment_time"],
            )
            st.success(
                tr(
                    f"Appointment #{last_canc['id']} ({last_canc['appointment_date']} {last_canc['appointment_time']}) marked as **cancelled**.",
                    f"تم تغيير حالة الموعد #{last_canc['id']} ({last_canc['appointment_date']} {last_canc['appointment_time']}) إلى **ملغي**.",
                    lang,
                )
            )
            if matches:
                top = matches[0]
                st.info(
                    tr(
                        f"💡 **Slot Released!** Found **{len(matches)}** waiting-list candidate(s). "
                        f"Top match: **{top['patient_first_name']} {top['patient_last_name']}** "
                        f"({top['priority'].upper()}, Score: {top['match_score']}). "
                        "Go to **🎯 Slot Optimizer & Backfill → Cancellation Backfill** to reallocate immediately.",
                        f"💡 **تم تحرير موعد متاح!** تم العثور على **{len(matches)}** مرشحاً في قائمة الانتظار. "
                        f"أفضل مرشح: **{top['patient_first_name']} {top['patient_last_name']}** "
                        f"(الأولوية: {t_priority(top['priority'], lang)}، النتيجة: {top['match_score']}). "
                        "انتقل إلى **🎯 مُحسِّن المواعيد والتعويض ← تعويض الإلغاءات** لإعادة التسكين فوراً.",
                        lang,
                    )
                )

        all_appts = get_appointments()
        if not all_appts:
            st.info(
                tr(
                    "No appointments currently scheduled.",
                    "لا توجد مواعيد مجدولة حالياً.",
                    lang,
                )
            )
        else:
            appt_options = {
                f"#{a['id']} - {a['patient_first_name']} {a['patient_last_name']} {tr('with', 'مع', lang)} {a['doctor_name']} ({a['appointment_date']} {a['appointment_time']}) [{t_status(a['status'], lang)}]": a
                for a in all_appts
            }
            sel_appt_key = st.selectbox(
                tr("Select Appointment to Action:", "اختر الموعد لتنفيذ إجراء:", lang),
                list(appt_options.keys()),
            )
            target_appt = appt_options[sel_appt_key]

            col_m1, col_m2 = st.columns([1, 1], gap="large")

            with col_m1:
                st.markdown(
                    f"""
                    <div class="info-box">
                        <strong>{tr(f"Appointment #{target_appt['id']} Summary:", f"ملخص الموعد #{target_appt['id']}:", lang)}</strong><br>
                        • {tr("Patient:", "المريض:", lang)} <strong>{target_appt["patient_first_name"]} {target_appt["patient_last_name"]}</strong><br>
                        • {tr("Doctor:", "الطبيب:", lang)} <strong>{target_appt["doctor_name"]}</strong> ({t_spec(target_appt["doctor_specialization"], lang)})<br>
                        • {tr("Scheduled:", "الموعد:", lang)} <strong><span dir="ltr">{target_appt["appointment_date"]} {target_appt["appointment_time"]} - {target_appt["end_time"]}</span></strong><br>
                        • {tr("Current Status:", "الحالة الحالية:", lang)} <strong>{t_status(target_appt["status"], lang)}</strong><br>
                        • {tr("Predicted Risk:", "المخاطرة المتوقعة:", lang)} <strong>{t_risk(target_appt.get("risk_category"), lang)}</strong>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                status_choices = [
                    "scheduled",
                    "confirmed",
                    "completed",
                    "cancelled",
                    "no-show",
                ]
                new_status = st.selectbox(
                    tr("Transition Status To:", "تغيير الحالة إلى:", lang),
                    status_choices,
                    index=status_choices.index(target_appt["status"]),
                    format_func=lambda s: t_status(s, lang),
                )
                reason_txt = st.text_input(
                    tr(
                        "Reason / Note for Status Change:",
                        "سبب أو ملاحظة تغيير الحالة:",
                        lang,
                    ),
                    placeholder=tr(
                        "e.g. Patient called to cancel, Patient arrived on time",
                        "مثال: اتصل المريض للإلغاء، أو حضر في الموعد",
                        lang,
                    ),
                )

                if st.button(
                    tr("💾 Apply Status Change", "💾 تطبيق تغيير الحالة", lang),
                    type="primary",
                ) and update_appointment_status(
                    target_appt["id"], new_status, reason_txt
                ):
                    current_user = st.session_state.get("user", {}).get(
                        "username", "system"
                    )
                    log_audit(
                        current_user,
                        "STATUS_CHANGE",
                        f"Updated appointment #{target_appt['id']} from '{target_appt['status']}' to '{new_status}'. Reason: {reason_txt or 'None'}",
                    )
                    if new_status == "cancelled":
                        st.session_state["last_cancelled_appt"] = target_appt
                    st.rerun()

            with col_m2:
                st.markdown(f"#### {tr('Danger Zone', 'منطقة الحذف الدائم', lang)}")
                st.caption(
                    tr(
                        "Permanently delete appointment record from the database.",
                        "حذف سجل الموعد نهائياً من قاعدة البيانات.",
                        lang,
                    )
                )
                if st.button(
                    tr(
                        f"🗑️ Delete Appointment #{target_appt['id']}",
                        f"🗑️ حذف الموعد #{target_appt['id']}",
                        lang,
                    ),
                    type="secondary",
                ) and delete_appointment(target_appt["id"]):
                    st.success(
                        tr(
                            f"Appointment #{target_appt['id']} deleted.",
                            f"تم حذف الموعد #{target_appt['id']}.",
                            lang,
                        )
                    )
                    st.rerun()

        # Audit Trail
        st.markdown("---")
        st.markdown(
            f"#### {tr('📜 Appointment Audit History Log', '📜 سجل تدقيق وتغييرات المواعيد', lang)}"
        )
        history_rows = get_appointment_history()
        if not history_rows:
            st.info(
                tr(
                    "No audit log transitions recorded yet.",
                    "لم تُسجل أي تغييرات بعد.",
                    lang,
                )
            )
        else:
            df_hist = pd.DataFrame(
                [
                    {
                        tr("Log ID", "رقم السجل", lang): h["id"],
                        tr("Appt", "الموعد", lang): f"#{h['appointment_id']}",
                        tr("Patient", "المريض", lang): h["patient_name"],
                        tr("Doctor", "الطبيب", lang): h["doctor_name"],
                        tr("Old Status", "الحالة السابقة", lang): t_status(
                            h["old_status"], lang
                        )
                        if h["old_status"]
                        else "—",
                        tr("New Status", "الحالة الجديدة", lang): t_status(
                            h["new_status"], lang
                        ),
                        tr("Reason", "السبب", lang): h["reason"] or "—",
                        tr("Timestamp", "الوقت والتاريخ", lang): h["changed_at"],
                    }
                    for h in history_rows[:30]
                ]
            )
            st.dataframe(df_hist, width="stretch", hide_index=True)
