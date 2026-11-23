"""
Appointment Slot Optimization & Cancellation Backfill Module
Implements constraint-aware slot generation (respecting working days, shift hours,
break windows, blocked unavailable periods, and conflict prevention), multi-objective
ranking, AI risk scoring on confirmation, and automatic cancellation backfill matching.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
try:
    import streamlit as st
except ImportError:  # Recommendation and matching helpers are framework-agnostic.
    st = None

from database.db import (
    DB_PATH,
    check_appointment_conflict,
    create_appointment,
    create_waiting_entry,
    delete_waiting_entry,
    get_appointments,
    get_blocked_slots,
    get_clinic_settings,
    get_doctor_by_id,
    get_doctors,
    get_patient_by_id,
    get_patients,
    get_waiting_list,
    update_waiting_status,
)
from modules.no_show_prediction import predict_noshow
from utils.i18n import (
    get_lang,
    t_day,
    t_db_error,
    t_priority,
    t_risk,
    t_spec,
    t_tod,
    tr,
)
from utils.ui_components import render_page_header


def get_candidate_slots_for_day(
    doctor: dict[str, Any],
    target_date: date,
    duration_minutes: int | None = None,
    db_path: Path = DB_PATH,
) -> list[dict[str, str]]:
    """
    Generates all valid, non-overlapping available appointment slots for a doctor on a given day.
    Respects:
      - Doctor working days
      - Shift hours (start_time to end_time)
      - Configured doctor break period (break_start to break_end)
      - Doctor blocked / unavailable periods (doctor_blocked_slots)
      - No double-booking with existing scheduled/confirmed appointments
      - No past slots if target_date is today
    """
    day_name = target_date.strftime("%A")
    allowed_days = [d.strip() for d in doctor["working_days"].split(",")]
    if day_name not in allowed_days:
        return []

    slot_len = duration_minutes or int(doctor.get("slot_duration_minutes", 30))
    start_dt = datetime.strptime(doctor["start_time"], "%H:%M")
    end_dt = datetime.strptime(doctor["end_time"], "%H:%M")

    # Configured break window (defaults to 12:30 - 13:30 if absent)
    b_start_str = (doctor.get("break_start") or "12:30").strip()
    b_end_str = (doctor.get("break_end") or "13:30").strip()
    has_break = bool(b_start_str and b_end_str and b_start_str < b_end_str)
    if has_break:
        break_start_dt = datetime.strptime(b_start_str, "%H:%M")
        break_end_dt = datetime.strptime(b_end_str, "%H:%M")

    target_date_str = target_date.strftime("%Y-%m-%d")

    # Existing active bookings
    existing_appts = get_appointments(
        appointment_date=target_date_str, doctor_id=doctor["id"], db_path=db_path
    )
    blocked_intervals = [
        (a["appointment_time"], a["end_time"])
        for a in existing_appts
        if a["status"] in ("scheduled", "confirmed")
    ]

    # Unavailable / blocked periods
    for blk in get_blocked_slots(
        doctor_id=doctor["id"], blocked_date=target_date_str, db_path=db_path
    ):
        blocked_intervals.append((blk["start_time"], blk["end_time"]))

    now = datetime.now()
    available_slots: list[dict[str, str]] = []

    curr = start_dt
    while curr + timedelta(minutes=slot_len) <= end_dt:
        slot_start_str = curr.strftime("%H:%M")
        slot_end_dt = curr + timedelta(minutes=slot_len)
        slot_end_str = slot_end_dt.strftime("%H:%M")

        # Skip break period overlap and align cleanly to break end
        if has_break and not (curr >= break_end_dt or slot_end_dt <= break_start_dt):
            curr = break_end_dt
            continue

        # Skip past slots if target date is today
        if target_date == now.date():
            slot_full_dt = datetime.combine(target_date, curr.time())
            if slot_full_dt <= now:
                curr += timedelta(minutes=slot_len)
                continue

        # Check overlap with existing bookings or blocked periods
        overlap = False
        for ex_start, ex_end in blocked_intervals:
            if slot_start_str < ex_end and slot_end_str > ex_start:
                overlap = True
                break

        if not overlap:
            available_slots.append(
                {
                    "date": target_date_str,
                    "day_name": day_name,
                    "start_time": slot_start_str,
                    "end_time": slot_end_str,
                    "duration_minutes": str(slot_len),
                }
            )

        curr += timedelta(minutes=slot_len)

    return available_slots


def rank_slots(
    candidate_slots: list[dict[str, str]],
    preferred_date: date,
    preferred_time_of_day: str = "any",
    existing_day_appointments: list[dict[str, Any]] | None = None,
    preferred_time: str | None = None,
    lang: str | None = None,
) -> list[dict[str, Any]]:
    """
    Ranks available candidate slots using a multi-objective scoring function (0 - 100 points).
    Factors:
      1. Date Proximity (max 35 pts): Preference for requested date or earliest days.
      2. Time Alignment (max 35 pts): Matches preferred time-of-day and optional target HH:MM.
      3. Schedule Compaction (max 20 pts): Rewards slots adjacent to existing bookings.
      4. Low No-Show Period (max 10 pts): Morning and midweek slots show lower historical no-shows.
    """
    active_lang = lang or get_lang()
    pref_time_minutes: int | None = None
    if preferred_time and preferred_time.strip():
        try:
            pt = datetime.strptime(preferred_time.strip(), "%H:%M")
            pref_time_minutes = pt.hour * 60 + pt.minute
        except ValueError:
            pref_time_minutes = None

    ranked = []

    for slot in candidate_slots:
        score = 0
        score_breakdown = []

        slot_date = datetime.strptime(slot["date"], "%Y-%m-%d").date()
        slot_time = datetime.strptime(slot["start_time"], "%H:%M").time()

        # 1. Date Proximity Score (0 to 35 pts)
        delta_days = (slot_date - preferred_date).days
        if delta_days == 0:
            date_pts = 35
            score_breakdown.append(
                tr(
                    "Exact requested date (+35)",
                    "التاريخ المطلوب تماماً (+35)",
                    active_lang,
                )
            )
        elif delta_days == 1:
            date_pts = 28
            score_breakdown.append(
                tr(
                    "+1 day from request (+28)",
                    "بعد يوم واحد من المطلوب (+28)",
                    active_lang,
                )
            )
        elif delta_days == 2:
            date_pts = 22
            score_breakdown.append(
                tr(
                    "+2 days from request (+22)",
                    "بعد يومين من المطلوب (+22)",
                    active_lang,
                )
            )
        else:
            date_pts = max(5, 20 - (delta_days * 3))
            score_breakdown.append(
                tr(
                    f"+{delta_days} days (+{date_pts})",
                    f"+{delta_days} أيام (+{date_pts})",
                    active_lang,
                )
            )
        score += date_pts

        # 2. Time Preference Score (0 to 35 pts)
        is_morning = slot_time < time(12, 0)
        if pref_time_minutes is not None:
            slot_mins = slot_time.hour * 60 + slot_time.minute
            diff_hours = abs(slot_mins - pref_time_minutes) / 60.0
            time_pts = max(5, round(35 - (diff_hours * 7)))
            score += time_pts
            score_breakdown.append(
                tr(
                    f"Time proximity to {preferred_time} (+{time_pts})",
                    f"القرب الزمني من {preferred_time} (+{time_pts})",
                    active_lang,
                )
            )
        elif preferred_time_of_day == "morning":
            if is_morning:
                score += 35
                score_breakdown.append(
                    tr(
                        "Matches morning preference (+35)",
                        "يطابق الفترة الصباحية (+35)",
                        active_lang,
                    )
                )
            else:
                score += 5
                score_breakdown.append(
                    tr(
                        "Afternoon slot (pref morning) (+5)",
                        "فترة مسائية (المفضل صباحاً) (+5)",
                        active_lang,
                    )
                )
        elif preferred_time_of_day == "afternoon":
            if not is_morning:
                score += 35
                score_breakdown.append(
                    tr(
                        "Matches afternoon preference (+35)",
                        "يطابق الفترة المسائية (+35)",
                        active_lang,
                    )
                )
            else:
                score += 5
                score_breakdown.append(
                    tr(
                        "Morning slot (pref afternoon) (+5)",
                        "فترة صباحية (المفضل مساءً) (+5)",
                        active_lang,
                    )
                )
        else:
            score += 25
            score_breakdown.append(
                tr("Flexible time preference (+25)", "توقيت مرن (+25)", active_lang)
            )

        # 3. Schedule Compaction / Contiguity (0 to 20 pts)
        if existing_day_appointments:
            adjacent = False
            for ex in existing_day_appointments:
                if (
                    ex["status"] in ("scheduled", "confirmed")
                    and ex["appointment_date"] == slot["date"]
                    and (
                        ex["end_time"] == slot["start_time"]
                        or ex["appointment_time"] == slot["end_time"]
                    )
                ):
                    adjacent = True
                    break
            if adjacent:
                score += 20
                score_breakdown.append(
                    tr(
                        "Doctor schedule contiguity (+20)",
                        "تراص وتكامل مع جدول الطبيب (+20)",
                        active_lang,
                    )
                )
            else:
                score += 10
                score_breakdown.append(
                    tr("Standalone slot (+10)", "فترة مستقلة (+10)", active_lang)
                )
        else:
            score += 10

        # 4. Low No-Show Statistical Advantage (0 to 10 pts)
        if is_morning and slot["day_name"] in ("Tuesday", "Wednesday", "Thursday"):
            score += 10
            score_breakdown.append(
                tr(
                    "High historical attendance period (+10)",
                    "فترة تاريخية عالية الالتزام بالحضور (+10)",
                    active_lang,
                )
            )
        else:
            score += 5

        ranked.append(
            {
                **slot,
                "score": score,
                "breakdown": " • ".join(score_breakdown),
            }
        )

    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked


def get_open_cancelled_slots(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """
    Returns cancelled appointments whose time slot is still in the future AND has not
    already been rebooked / backfilled by an active appointment.
    """
    all_appts = get_appointments(status="cancelled", db_path=db_path)
    now = datetime.now()
    open_slots: list[dict[str, Any]] = []

    for a in all_appts:
        try:
            slot_dt = datetime.strptime(
                f"{a['appointment_date']} {a['appointment_time']}", "%Y-%m-%d %H:%M"
            )
        except ValueError:
            continue

        if slot_dt <= now:
            continue

        conflict, _ = check_appointment_conflict(
            doctor_id=a["doctor_id"],
            appointment_date=a["appointment_date"],
            appointment_time=a["appointment_time"],
            end_time=a["end_time"],
            db_path=db_path,
        )
        if not conflict:
            open_slots.append(a)

    return open_slots


def find_backfill_candidates_for_slot(
    doctor_id: int,
    appointment_date: str,
    appointment_time: str,
    db_path: Path = DB_PATH,
    lang: str | None = None,
) -> list[dict[str, Any]]:
    """
    When an appointment is cancelled, identifies patients on the waiting list who
    match the doctor, date, or time of day, and ranks them by urgency and fit.
    """
    active_lang = lang or get_lang()
    doc = get_doctor_by_id(doctor_id, db_path=db_path)
    # Fetch all waiting patients eligible for this doctor (either requesting this doctor specifically or any doctor)
    waiting = get_waiting_list(doctor_id=doctor_id, status="waiting", db_path=db_path)

    appt_time_obj = datetime.strptime(appointment_time, "%H:%M").time()
    is_morning = appt_time_obj < time(12, 0)

    candidates = []
    for w in waiting:
        match_score = 0
        match_reasons = []

        if w.get("doctor_id") == doctor_id:
            match_score += 15
            match_reasons.append(
                tr(
                    "Exact doctor match (+15)",
                    "تطابق تام مع الطبيب المطلوب (+15)",
                    active_lang,
                )
            )
        elif not w.get("doctor_id"):
            match_score += 10
            match_reasons.append(
                tr(
                    "Flexible physician preference (+10)",
                    "طلب مرن دون تحديد طبيب (+10)",
                    active_lang,
                )
            )

        # Check requested specialty match
        pref_spec = (w.get("preferred_specialization") or "").strip()
        doc_spec = (doc.get("specialization") or "") if doc else ""
        if pref_spec and doc_spec and pref_spec.lower() in doc_spec.lower():
            match_score += 20
            match_reasons.append(
                tr(
                    "Requested specialty match (+20)",
                    "تطابق التخصص الطبي المطلوب (+20)",
                    active_lang,
                )
            )

        if w["priority"] == "urgent":
            match_score += 45
            match_reasons.append(
                tr("Urgent Priority (+45)", "أولوية عاجلة (+45)", active_lang)
            )
        elif w["priority"] == "normal":
            match_score += 25
            match_reasons.append(
                tr("Normal Priority (+25)", "أولوية عادية (+25)", active_lang)
            )
        else:
            match_score += 10
            match_reasons.append(
                tr("Flexible Priority (+10)", "أولوية مرنة (+10)", active_lang)
            )

        if w.get("preferred_date") == appointment_date:
            match_score += 30
            match_reasons.append(
                tr(
                    "Requested this exact date (+30)",
                    "طلب هذا التاريخ تحديداً (+30)",
                    active_lang,
                )
            )
        elif not w.get("preferred_date"):
            match_score += 15
            match_reasons.append(
                tr("Open to any date (+15)", "متاح لأي تاريخ (+15)", active_lang)
            )

        pref_tod = w.get("preferred_time_of_day", "any")
        if pref_tod == "morning" and is_morning:
            match_score += 25
            match_reasons.append(
                tr("Morning match (+25)", "توافق الفترة الصباحية (+25)", active_lang)
            )
        elif pref_tod == "afternoon" and not is_morning:
            match_score += 25
            match_reasons.append(
                tr("Afternoon match (+25)", "توافق الفترة المسائية (+25)", active_lang)
            )
        elif pref_tod == "any":
            match_score += 20
            match_reasons.append(
                tr("Any time fit (+20)", "ملاءمة لأي وقت (+20)", active_lang)
            )

        candidates.append(
            {
                **w,
                "match_score": match_score,
                "reasons": " • ".join(match_reasons),
            }
        )

    candidates.sort(key=lambda x: x["match_score"], reverse=True)
    return candidates


def render_slot_optimizer_page() -> None:
    """Renders the Appointment Slot Optimization and Backfill interface."""
    lang = get_lang()
    min_unit = tr("min", "دقيقة", lang)
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr(
            "Appointment Slot Optimization & Smart Reallocation",
            "مُحسِّن المواعيد الذكي وتعويض الإلغاءات",
            lang,
        ),
        subtitle=tr(
            "Generate constraint-validated, optimal appointment slots (respecting shifts, breaks, "
            "blocked periods, and existing bookings) and backfill open cancelled slots from the waiting list.",
            "توليد وترتيب أفضل الفترات المتاحة المتوافقة مع قيود الدوام والاستراحة والحظر، وإعادة تسكين المواعيد الملغاة من قائمة الانتظار فورياً.",
            lang,
        ),
        icon_key="optimizer",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Optimization Engine", "محرك التسكين الذكي", lang),
        lang=lang,
    )

    tab1, tab2 = st.tabs(
        [
            tr("Smart Slot Recommender", "مُرشِّح المواعيد الذكي", lang),
            tr(
                "Cancellation Backfill & Waiting List",
                "تعويض الإلغاءات وقائمة الانتظار",
                lang,
            ),
        ]
    )

    doctors = get_doctors()
    patients = get_patients()

    if not doctors or not patients:
        st.warning(
            tr(
                "Please ensure doctors and patients are created before running optimization.",
                "يرجى التأكد من إضافة الأطباء والمرضى أولاً قبل تشغيل التحسين.",
                lang,
            )
        )
        return

    with tab1:
        st.subheader(
            tr(
                "Intelligent Appointment Slot Recommendation",
                "توصية وترتيب المواعيد الذكية",
                lang,
            )
        )

        col_in1, col_in2 = st.columns(2, gap="large")

        with col_in1:
            pat_map = {
                f"#{p['id']} - {p['first_name']} {p['last_name']}": p for p in patients
            }
            sel_pat_str = st.selectbox(
                tr("Patient Requesting Slot:", "المريض طالب الموعد:", lang),
                list(pat_map.keys()),
            )
            patient = pat_map[sel_pat_str]

            doc_map = {
                f"{d['name']} ({t_spec(d['specialization'], lang)} - {d['slot_duration_minutes']} {min_unit})": d
                for d in doctors
            }
            sel_doc_str = st.selectbox(
                tr("Consulting Doctor:", "الطبيب المختص:", lang), list(doc_map.keys())
            )
            doctor = doc_map[sel_doc_str]

            custom_dur = st.number_input(
                tr("Requested Duration (Minutes):", "المدة المطلوبة (بالدقائق):", lang),
                min_value=10,
                max_value=120,
                value=int(doctor["slot_duration_minutes"]),
                step=5,
            )

        with col_in2:
            pref_date = st.date_input(
                tr(
                    "Preferred Date (Search Starting Point):",
                    "التاريخ المفضل (نقطة بدء البحث):",
                    lang,
                ),
                value=date.today() + timedelta(days=1),
                min_value=date.today(),
            )
            search_window_days = st.slider(
                tr(
                    "Search Window (Days Ahead):", "نطاق البحث (بالأيام القادمة):", lang
                ),
                min_value=1,
                max_value=14,
                value=5,
            )
            pref_tod = st.selectbox(
                tr("Preferred Time of Day:", "الفترة المفضلة من اليوم:", lang),
                ["any", "morning", "afternoon"],
                format_func=lambda v: t_tod(v, lang),
            )
            pref_exact_opts = [
                "FLEX",
                "09:00",
                "10:00",
                "11:00",
                "14:00",
                "15:00",
                "16:00",
            ]
            pref_exact_time = st.selectbox(
                tr(
                    "Preferred Target Start Time (Optional):",
                    "الوقت المستهدف (اختياري):",
                    lang,
                ),
                pref_exact_opts,
                format_func=lambda v: (
                    tr("Flexible (Use Time-of-Day)", "مرن (حسب الفترة المفضلة)", lang)
                    if v == "FLEX"
                    else v
                ),
            )
            visit_reason = st.text_input(
                tr("Reason for Consultation:", "سبب الاستشارة:", lang),
                value=tr("Follow-up consultation", "استشارة متابعة", lang),
            )

        find_btn = st.button(
            tr(
                "🔍 Compute & Rank Best Available Slots",
                "🔍 حساب وترتيب أفضل المواعيد المتاحة",
                lang,
            ),
            type="primary",
        )

        if find_btn:
            with st.spinner(
                tr(
                    "Analyzing schedule constraints, doctor shifts, break windows, and blocked periods...",
                    "جاري تحليل قيود الجدول ودوام الطبيب وفترات الاستراحة والحظر...",
                    lang,
                )
            ):
                all_candidates = []
                for day_offset in range(search_window_days):
                    cur_target_date = pref_date + timedelta(days=day_offset)
                    day_slots = get_candidate_slots_for_day(
                        doctor, cur_target_date, duration_minutes=int(custom_dur)
                    )
                    all_candidates.extend(day_slots)

                if not all_candidates:
                    st.warning(
                        tr(
                            f"No available open slots found for {doctor['name']} in the next {search_window_days} days. "
                            "Consider widening the search window or adding the patient to the Waiting List.",
                            f"لم يتم العثور على مواعيد شاغرة للطبيب {doctor['name']} خلال الـ {search_window_days} أيام القادمة. "
                            "يمكنك توسيع نطاق البحث أو إضافة المريض لقائمة الانتظار.",
                            lang,
                        )
                    )
                    st.session_state.pop("ranked_slots", None)
                else:
                    doc_appts = get_appointments(doctor_id=doctor["id"])
                    target_hhmm = None if pref_exact_time == "FLEX" else pref_exact_time
                    ranked = rank_slots(
                        candidate_slots=all_candidates,
                        preferred_date=pref_date,
                        preferred_time_of_day=pref_tod,
                        existing_day_appointments=doc_appts,
                        preferred_time=target_hhmm,
                    )

                    st.session_state["ranked_slots"] = ranked
                    st.session_state["opt_booking_patient"] = patient
                    st.session_state["opt_booking_doctor"] = doctor
                    st.session_state["opt_visit_reason"] = visit_reason

        if st.session_state.get("ranked_slots"):
            ranked = st.session_state["ranked_slots"]
            b_patient = st.session_state["opt_booking_patient"]
            b_doctor = st.session_state["opt_booking_doctor"]
            b_reason = st.session_state["opt_visit_reason"]

            st.markdown(
                tr(
                    f"### Top Ranked Available Slots for {b_patient['first_name']} {b_patient['last_name']}",
                    f"### أفضل الفترات المرشحة للمريض {b_patient['first_name']} {b_patient['last_name']}",
                    lang,
                )
            )
            st.caption(
                tr(
                    "Slots are scored out of 100 based on preference alignment, schedule contiguity, and historical attendance.",
                    "يتم تقييم الفترات من 100 نقطة بناءً على التوافق مع التفضيلات، وتراص الجدول، ومعدلات الحضور التاريخية.",
                    lang,
                )
            )

            today_iso = date.today().strftime("%Y-%m-%d")
            align_opp = "left" if lang == "ar" else "right"
            for idx, r in enumerate(ranked[:5]):
                risk_preview = predict_noshow(
                    patient=b_patient,
                    appointment_date=r["date"],
                    scheduled_date=today_iso,
                    sms_received=0,
                )
                day_disp = t_day(r["day_name"], lang)
                risk_disp = t_risk(risk_preview["risk_category"], lang)
                with st.container():
                    st.markdown(
                        f"""
                        <div class="rec-card">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <span style="font-size: 1.15rem; font-weight: bold; color: #0284c7;">
                                        {tr(f"Option {idx + 1}: {day_disp}, {r['date']} from {r['start_time']} to {r['end_time']}", f"الخيار {idx + 1}: {day_disp}، {r['date']} من {r['start_time']} إلى {r['end_time']}", lang)}
                                    </span><br>
                                    <span style="font-size: 0.85rem; color: #64748b;">
                                        {r["breakdown"]} • {tr("Est. No-Show Risk:", "مخاطرة الغياب المتوقعة:", lang)} <strong>{risk_disp} ({risk_preview["probability"] * 100:.0f}%)</strong>
                                    </span>
                                </div>
                                <div style="text-align: {align_opp};">
                                    <span class="rec-score">{tr(f"Score: {r['score']}/100", f"التقييم: {r['score']}/100", lang)}</span>
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    _c_act1, c_act2 = st.columns([4, 1])
                    with c_act2:
                        if st.button(
                            tr(
                                f"Confirm & Book #{idx + 1}",
                                f"تأكيد وحجز #{idx + 1}",
                                lang,
                            ),
                            key=f"book_opt_{idx}",
                            type="primary",
                        ):
                            appt_data = {
                                "patient_id": b_patient["id"],
                                "doctor_id": b_doctor["id"],
                                "appointment_date": r["date"],
                                "appointment_time": r["start_time"],
                                "end_time": r["end_time"],
                                "duration_minutes": int(r["duration_minutes"]),
                                "status": "confirmed",
                                "predicted_noshow_prob": risk_preview["probability"],
                                "risk_category": risk_preview["risk_category"],
                                "reason_for_visit": b_reason,
                                "sms_sent": 0,
                            }
                            appt_id, err = create_appointment(appt_data)
                            if err:
                                st.error(
                                    tr("Booking error: ", "خطأ في الحجز: ", lang)
                                    + t_db_error(err, lang)
                                )
                            else:
                                st.success(
                                    tr(
                                        f"✅ Appointment #{appt_id} booked for {r['date']} at {r['start_time']} "
                                        f"(AI Risk: {risk_preview['risk_category']}).",
                                        f"✅ تم حجز الموعد #{appt_id} بتاريخ {r['date']} الساعة {r['start_time']} "
                                        f"(مخاطرة الغياب: {risk_disp}).",
                                        lang,
                                    )
                                )
                                del st.session_state["ranked_slots"]
                                st.rerun()

    with tab2:
        st.subheader(
            tr(
                "Dynamic Cancellation Backfill & Waiting List Management",
                "التعويض الديناميكي للإلغاءات وإدارة قائمة الانتظار",
                lang,
            )
        )
        st.markdown(
            tr(
                "Automatically identifies open, un-filled cancelled slots and ranks waiting-list "
                "candidates by urgency, doctor preference, date, and time window.",
                "يكتشف تلقائياً الفترات الملغاة الشاغرة ويرتب المرضى في قائمة الانتظار حسب الاستعجال وتطابق الطبيب والتاريخ والوقت.",
                lang,
            )
        )

        open_cancelled = get_open_cancelled_slots()

        col_w1, col_w2 = st.columns([1, 1], gap="large")

        with col_w1:
            st.markdown(
                f"#### {tr('1. Open Cancelled Slots Ready for Backfill', '1. مواعيد ملغاة شاغرة جاهزة للتعويض', lang)}"
            )
            if not open_cancelled:
                st.info(
                    tr(
                        "No unfilled upcoming cancelled slots currently open.",
                        "لا توجد فترات ملغاة شاغرة متاحة للتعويض حالياً.",
                        lang,
                    )
                )
                st.caption(
                    tr(
                        "Cancel any upcoming appointment in Appointment Scheduling to test live backfill.",
                        "قم بإلغاء أي موعد قادم من صفحة جدولة المواعيد لاختبار التعويض الفوري.",
                        lang,
                    )
                )
            else:
                canc_map = {
                    f"{tr('Appt', 'موعد', lang)} #{a['id']} - {a['doctor_name']} ({a['appointment_date']} {a['appointment_time']})": a
                    for a in open_cancelled
                }
                sel_canc_key = st.selectbox(
                    tr("Open Cancelled Slots:", "الفترات الملغاة المتاحة:", lang),
                    list(canc_map.keys()),
                )
                sel_canc = canc_map[sel_canc_key]

                st.markdown(
                    f"""
                    <div class="info-box">
                        <strong>{tr("Released Slot Details:", "تفاصيل الفترة المتحررة:", lang)}</strong><br>
                        • {tr("Doctor:", "الطبيب:", lang)} <strong>{sel_canc["doctor_name"]}</strong> ({t_spec(sel_canc["doctor_specialization"], lang)})<br>
                        • {tr("Date:", "التاريخ:", lang)} <strong>{sel_canc["appointment_date"]}</strong><br>
                        • {tr("Time:", "الوقت:", lang)} <strong><span dir="ltr">{sel_canc["appointment_time"]} - {sel_canc["end_time"]}</span></strong> ({sel_canc["duration_minutes"]} {min_unit})
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                candidates = find_backfill_candidates_for_slot(
                    doctor_id=sel_canc["doctor_id"],
                    appointment_date=sel_canc["appointment_date"],
                    appointment_time=sel_canc["appointment_time"],
                )

                st.markdown(
                    f"#### {tr(f'Matched Waiting Candidates ({len(candidates)} Found)', f'المرشحون المتطابقون بالانتظار ({len(candidates)})', lang)}"
                )

                if not candidates:
                    st.info(
                        tr(
                            "No matching patients currently waiting for this doctor/slot.",
                            "لا يوجد مرضى مطابقون في قائمة الانتظار لهذا الطبيب أو التوقيت.",
                            lang,
                        )
                    )
                else:
                    today_iso = date.today().strftime("%Y-%m-%d")
                    align_opp = "left" if lang == "ar" else "right"
                    for c in candidates:
                        p_color = "#dc2626" if c["priority"] == "urgent" else "#2563eb"
                        st.markdown(
                            f"""
                            <div class="rec-card" style="border-left-color: {p_color}; border-right-color: {p_color};">
                                <div style="display: flex; justify-content: space-between;">
                                    <div>
                                        <strong>{c["patient_first_name"]} {c["patient_last_name"]}</strong> ({tr("Phone:", "الهاتف:", lang)} <span dir="ltr">{c["patient_phone"]}</span>)<br>
                                        <span style="font-size: 0.85rem; color: #475569;">
                                            {tr("Priority:", "الأولوية:", lang)} <strong>{t_priority(c["priority"], lang)}</strong> | {tr("Pref Time:", "الوقت المفضل:", lang)} <strong>{t_tod(c["preferred_time_of_day"], lang)}</strong><br>
                                            <em>{c["reasons"]}</em>
                                        </span>
                                    </div>
                                    <div style="text-align: {align_opp};">
                                        <span class="rec-score">{tr(f"Match: {c['match_score']} pts", f"التطابق: {c['match_score']} نقطة", lang)}</span>
                                    </div>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                        if st.button(
                            tr(
                                f"Reallocate Slot to {c['patient_first_name']} {c['patient_last_name']}",
                                f"تسكين الموعد للمريض {c['patient_first_name']} {c['patient_last_name']}",
                                lang,
                            ),
                            key=f"realloc_{c['id']}_{sel_canc['id']}",
                        ):
                            pat_obj = get_patient_by_id(c["patient_id"]) or {
                                "age": c.get("patient_age", 35),
                                "gender": c.get("patient_gender", "F"),
                            }
                            b_pred = predict_noshow(
                                patient=pat_obj,
                                appointment_date=sel_canc["appointment_date"],
                                scheduled_date=today_iso,
                                sms_received=0,
                            )
                            new_data = {
                                "patient_id": c["patient_id"],
                                "doctor_id": sel_canc["doctor_id"],
                                "appointment_date": sel_canc["appointment_date"],
                                "appointment_time": sel_canc["appointment_time"],
                                "end_time": sel_canc["end_time"],
                                "duration_minutes": sel_canc["duration_minutes"],
                                "status": "confirmed",
                                "predicted_noshow_prob": b_pred["probability"],
                                "risk_category": b_pred["risk_category"],
                                "reason_for_visit": f"Backfilled from waiting list (Priority: {c['priority']})",
                                "sms_sent": 0,
                            }
                            new_id, b_err = create_appointment(new_data)
                            if b_err:
                                st.error(
                                    tr(
                                        "Backfill allocation error: ",
                                        "خطأ في التسكين البديل: ",
                                        lang,
                                    )
                                    + t_db_error(b_err, lang)
                                )
                            else:
                                update_waiting_status(c["id"], "matched")
                                st.success(
                                    tr(
                                        f"🎉 Slot reallocated! Appointment #{new_id} booked for "
                                        f"{c['patient_first_name']} {c['patient_last_name']} "
                                        f"(AI Risk: {b_pred['risk_category']}).",
                                        f"🎉 تمت إعادة تسكين الموعد! تم حجز الموعد #{new_id} للمريض "
                                        f"{c['patient_first_name']} {c['patient_last_name']} "
                                        f"(مخاطرة الغياب: {t_risk(b_pred['risk_category'], lang)}).",
                                        lang,
                                    )
                                )
                                st.rerun()

        with col_w2:
            st.markdown(
                f"#### {tr('2. Active Patient Waiting List', '2. قائمة انتظار المرضى النشطة', lang)}"
            )
            wait_list = get_waiting_list(status="waiting")
            if wait_list:
                w_df = pd.DataFrame(
                    [
                        {
                            tr("ID", "المعرف", lang): f"#{w['id']}",
                            tr(
                                "Patient", "المريض", lang
                            ): f"{w['patient_first_name']} {w['patient_last_name']}",
                            tr("Doctor", "الطبيب", lang): w.get("doctor_name")
                            or tr("Any", "أي طبيب", lang),
                            tr("Pref Date", "التاريخ المفضل", lang): w.get(
                                "preferred_date"
                            )
                            or tr("Any", "أي تاريخ", lang),
                            tr("Pref Time", "الفترة المفضلة", lang): t_tod(
                                w["preferred_time_of_day"], lang
                            ),
                            tr("Priority", "الأولوية", lang): t_priority(
                                w["priority"], lang
                            ),
                        }
                        for w in wait_list
                    ]
                )
                st.dataframe(w_df, width="stretch", hide_index=True)

                rm_map = {
                    f"#{w['id']} - {w['patient_first_name']} {w['patient_last_name']} ({t_priority(w['priority'], lang)})": w[
                        "id"
                    ]
                    for w in wait_list
                }
                sel_rm = st.selectbox(
                    tr("Remove Waiting Entry:", "إزالة طلب من قائمة الانتظار:", lang),
                    list(rm_map.keys()),
                )
                if st.button(
                    tr("🗑️ Remove Selected Request", "🗑️ حذف الطلب المحدد", lang),
                    type="secondary",
                ) and delete_waiting_entry(rm_map[sel_rm]):
                    st.success(
                        tr(
                            "Waiting list request removed.",
                            "تم حذف الطلب من قائمة الانتظار.",
                            lang,
                        )
                    )
                    st.rerun()
            else:
                st.info(
                    tr(
                        "Waiting list is currently empty.",
                        "قائمة الانتظار فارغة حالياً.",
                        lang,
                    )
                )

            st.markdown("---")
            st.markdown(
                f"#### {tr('➕ Add Patient to Waiting List', '➕ إضافة مريض إلى قائمة الانتظار', lang)}"
            )
            with st.form("add_waiting_form"):
                pat_opts_w = {
                    f"#{p['id']} - {p['first_name']} {p['last_name']}": p["id"]
                    for p in patients
                }
                p_select = st.selectbox(
                    tr("Patient:", "المريض:", lang), list(pat_opts_w.keys())
                )
                doc_ids_w = [0] + [d["id"] for d in doctors]
                doc_labels_w = {
                    d[
                        "id"
                    ]: f"#{d['id']} - {d['name']} ({t_spec(d['specialization'], lang)})"
                    for d in doctors
                }
                d_select_id = st.selectbox(
                    tr("Doctor Preference:", "الطبيب المفضل:", lang),
                    doc_ids_w,
                    format_func=lambda did: (
                        tr("Any Doctor", "أي طبيب متاح", lang)
                        if did == 0
                        else doc_labels_w[did]
                    ),
                )
                pref_d = st.date_input(
                    tr("Target Date (Optional):", "التاريخ المستهدف (اختياري):", lang),
                    value=date.today() + timedelta(days=1),
                )
                pref_t = st.selectbox(
                    tr("Preferred Time Window:", "الفترة الزمنية المفضلة:", lang),
                    ["any", "morning", "afternoon"],
                    format_func=lambda v: t_tod(v, lang),
                )
                prio = st.selectbox(
                    tr(
                        "Clinical Urgency / Priority:",
                        "درجة الاستعجال السريري / الأولوية:",
                        lang,
                    ),
                    ["urgent", "normal", "flexible"],
                    format_func=lambda v: t_priority(v, lang),
                )
                w_notes = st.text_input(tr("Clinical notes:", "ملاحظات سريرية:", lang))
                submit_w = st.form_submit_button(
                    tr("Add to Waiting List", "إضافة إلى قائمة الانتظار", lang),
                    type="secondary",
                )

                if submit_w:
                    pat_id = pat_opts_w[p_select]
                    doc_id = None if d_select_id == 0 else d_select_id
                    w_id = create_waiting_entry(
                        {
                            "patient_id": pat_id,
                            "doctor_id": doc_id,
                            "preferred_date": pref_d.strftime("%Y-%m-%d"),
                            "preferred_time_of_day": pref_t,
                            "priority": prio,
                            "notes": w_notes,
                        }
                    )
                    st.success(
                        tr(
                            f"Added patient to waiting list (Request #{w_id})!",
                            f"تمت إضافة المريض إلى قائمة الانتظار (طلب رقم #{w_id})!",
                            lang,
                        )
                    )
                    st.rerun()
