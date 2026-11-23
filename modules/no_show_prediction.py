"""
AI No-Show Prediction Module
Provides real-time inference, risk stratification (Low/Medium/High),
model-driven local feature attribution, multi-model benchmark validation,
and batch risk auditing for upcoming clinic appointments.
"""

from __future__ import annotations

import json
import hashlib
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
try:
    import plotly.express as px
    import plotly.graph_objects as go
except ImportError:  # Visualization libraries are not needed by API inference.
    px = None
    go = None
try:
    import streamlit as st
except ImportError:  # Inference helpers are used by the ASGI API without Streamlit.
    st = None

from database.db import (
    get_appointments,
    get_clinic_settings,
    get_patient_by_id,
    update_appointment,
)
from utils.i18n import get_lang, t_day, t_gender, t_risk, tr
from utils.ui_components import render_page_header

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "models" / "noshow_model.joblib"
METADATA_PATH = PROJECT_ROOT / "models" / "model_metadata.json"

BASELINE_PROFILE = {
    "lead_days": 0.0,
    "age": 45.0,
    "gender_m": 0,
    "scholarship": 0,
    "hypertension": 0,
    "diabetes": 0,
    "alcoholism": 0,
    "handicap": 0,
    "sms_received": 0,
    "day_of_week": 2,  # Wednesday
    "num_conditions": 0,
}

DAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


class ModelUnavailableError(RuntimeError):
    """Raised when a prediction is requested without a validated model artifact."""


@lru_cache(maxsize=1)
def load_model_and_metadata() -> tuple[Any | None, dict[str, Any] | None]:
    """Loads the trained model pipeline and evaluation metadata once and caches it."""
    if not MODEL_PATH.exists() or not METADATA_PATH.exists():
        return None, None

    try:
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        expected_hash = metadata.get("model_sha256")
        if expected_hash:
            actual_hash = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
            if actual_hash != expected_hash:
                return None, None
        expected_features = metadata.get("features")
        if expected_features and expected_features != [
            "lead_days", "age", "gender_m", "scholarship", "hypertension",
            "diabetes", "alcoholism", "handicap", "sms_received", "day_of_week",
            "num_conditions",
        ]:
            return None, None
        model = joblib.load(MODEL_PATH)
        if not callable(getattr(model, "predict_proba", None)):
            return None, None
        return model, metadata
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None, None


def _compute_local_sensitivities(
    model: Any, input_df: pd.DataFrame, current_prob: float, lang: str = "en"
) -> list[dict[str, Any]]:
    """
    Computes model-driven local feature sensitivity by measuring how setting each
    modifiable or patient attribute to the clinic reference baseline shifts predicted probability.
    Positive delta means the current value increases no-show risk relative to baseline.
    """
    row = input_df.iloc[0].to_dict()
    visit_day_name = DAY_NAMES[int(row["day_of_week"]) % 7]
    labels = {
        "lead_days": tr(
            f"Lead Time ({int(row['lead_days'])} days vs 0d same-day)",
            f"فترة الانتظار المسبقة ({int(row['lead_days'])} يوم مقابل نفس اليوم)",
            lang,
        ),
        "sms_received": (
            tr("SMS Reminder Sent", "تم إرسال تذكير SMS", lang)
            if int(row["sms_received"]) == 1
            else tr("No SMS Reminder", "بدون تذكير SMS", lang)
        ),
        "age": tr(
            f"Patient Age ({int(row['age'])} yrs vs 45 yrs)",
            f"عمر المريض ({int(row['age'])} سنة مقابل 45)",
            lang,
        ),
        "scholarship": tr("Social Assistance Flag", "مشمول بالدعم الاجتماعي", lang)
        if row["scholarship"]
        else tr("No Social Assistance", "بدون دعم اجتماعي", lang),
        "day_of_week": tr(
            f"Visit Day ({visit_day_name})",
            f"يوم الزيارة ({t_day(visit_day_name, lang)})",
            lang,
        ),
        "num_conditions": tr(
            f"Chronic Conditions ({int(row['num_conditions'])})",
            f"الأمراض المزمنة ({int(row['num_conditions'])})",
            lang,
        ),
    }

    contributions: list[dict[str, Any]] = []
    for feat, label in labels.items():
        if row[feat] == BASELINE_PROFILE[feat]:
            continue
        perturbed = input_df.copy()
        perturbed[feat] = BASELINE_PROFILE[feat]
        if feat == "num_conditions":
            for cond_col in ("hypertension", "diabetes", "alcoholism", "handicap"):
                perturbed[cond_col] = 0
        base_prob = float(model.predict_proba(perturbed)[0, 1])
        delta_pct = (current_prob - base_prob) * 100.0
        contributions.append(
            {
                "feature": feat,
                "label": label,
                "delta_pct": round(delta_pct, 2),
            }
        )

    contributions.sort(key=lambda x: abs(x["delta_pct"]), reverse=True)
    return contributions


def predict_noshow(
    patient: dict[str, Any],
    appointment_date: str,
    scheduled_date: str | None = None,
    sms_received: int = 1,
    lang: str | None = None,
) -> dict[str, Any]:
    """
    Computes no-show probability, risk category, and model-driven factor attributions.
    Returns:
        probability (float): 0.0 to 1.0
        risk_category (str): 'Low', 'Medium', or 'High'
        lead_days (float): days between scheduled_date and appointment_date
        factors (list[str]): Human-readable drivers contributing to prediction
        contributions (list[dict]): Per-feature probability delta vs clinic baseline
    """
    active_lang = lang or get_lang()
    model, _metadata = load_model_and_metadata()
    if model is None:
        raise ModelUnavailableError(
            tr(
                "The no-show model is unavailable; no prediction was generated.",
                "نموذج توقع الغياب غير متاح؛ لم يتم إنشاء توقع.",
                active_lang,
            )
        )

    appt_dt = datetime.strptime(appointment_date, "%Y-%m-%d").date()
    if scheduled_date:
        try:
            sched_dt = datetime.strptime(scheduled_date, "%Y-%m-%d").date()
        except ValueError:
            sched_dt = datetime.now().date()
    else:
        sched_dt = datetime.now().date()

    lead_days = max(0.0, float((appt_dt - sched_dt).days))
    day_of_week = appt_dt.weekday()

    age = float(patient.get("age", 35))
    gender_m = 1 if str(patient.get("gender", "F")).upper() == "M" else 0
    scholarship = int(patient.get("scholarship", 0))
    hypertension = int(patient.get("hypertension", 0))
    diabetes = int(patient.get("diabetes", 0))
    alcoholism = int(patient.get("alcoholism", 0))
    handicap = 1 if int(patient.get("disability", 0)) > 0 else 0
    num_conditions = hypertension + diabetes + alcoholism + handicap

    input_df = pd.DataFrame(
        [
            {
                "lead_days": lead_days,
                "age": age,
                "gender_m": gender_m,
                "scholarship": scholarship,
                "hypertension": hypertension,
                "diabetes": diabetes,
                "alcoholism": alcoholism,
                "handicap": handicap,
                "sms_received": int(sms_received),
                "day_of_week": day_of_week,
                "num_conditions": num_conditions,
            }
        ]
    )

    prob = float(model.predict_proba(input_df)[0, 1])

    # Read clinic governance threshold from database
    settings = get_clinic_settings()
    try:
        high_thresh = float(settings.get("high_risk_threshold", "0.55") or 0.55)
    except (ValueError, TypeError):
        high_thresh = 0.55

    med_thresh = max(0.20, round(high_thresh * 0.55, 2))
    if prob < med_thresh:
        risk_category = "Low"
    elif prob < high_thresh:
        risk_category = "Medium"
    else:
        risk_category = "High"

    contributions = _compute_local_sensitivities(
        model, input_df, prob, lang=active_lang
    )

    factors: list[str] = []
    if lead_days > 14:
        factors.append(
            tr(
                f"Long booking lead time ({int(lead_days)} days) was associated with higher no-show risk in the training data.",
                f"ارتبط طول مدة الانتظار ({int(lead_days)} يوماً) بمخاطر غياب أعلى في بيانات التدريب.",
                active_lang,
            )
        )
    elif lead_days > 2:
        factors.append(
            tr(
                f"Moderate booking lead time ({int(lead_days)} days) was associated with attendance differences in the training data.",
                f"ارتبطت مدة الانتظار المتوسطة ({int(lead_days)} أيام) باختلافات في الحضور ضمن بيانات التدريب.",
                active_lang,
            )
        )
    else:
        factors.append(
            tr(
                f"This short booking lead time ({int(lead_days)} days) was associated with attendance differences in the training data.",
                f"ارتبطت مدة الحجز القصيرة ({int(lead_days)} يوم) باختلافات في الحضور ضمن بيانات التدريب.",
                active_lang,
            )
        )

    if sms_received == 0:
        factors.append(
            tr(
                "No SMS reminder is recorded for this appointment; reminder status was associated with attendance in the training data.",
                "لا يوجد تذكير مسجل لهذا الموعد؛ ارتبطت حالة التذكير بالحضور في بيانات التدريب.",
                active_lang,
            )
        )
    else:
        factors.append(
            tr(
                "A reminder is marked for this appointment; this association does not establish a causal effect.",
                "تم تسجيل تذكير لهذا الموعد؛ هذا الارتباط لا يثبت أثرًا سببيًا.",
                active_lang,
            )
        )

    if age < 25:
        factors.append(
            tr(
                f"The training data associated this age group ({int(age)} yrs) with a higher historical no-show rate.",
                f"ارتبطت هذه الفئة العمرية ({int(age)} سنة) بمعدل غياب تاريخي أعلى في بيانات التدريب.",
                active_lang,
            )
        )
    elif age >= 60:
        factors.append(
            tr(
                f"The training data associated this age group ({int(age)} yrs) with different historical attendance rates.",
                f"ارتبطت هذه الفئة العمرية ({int(age)} سنة) بمعدلات حضور تاريخية مختلفة في بيانات التدريب.",
                active_lang,
            )
        )

    if num_conditions >= 2:
        factors.append(
            tr(
                f"The patient has {num_conditions} recorded conditions; these fields are model inputs, not a clinical recommendation.",
                f"لدى المريض {num_conditions} حالات مسجلة؛ هذه الحقول مدخلات للنموذج وليست توصية سريرية.",
                active_lang,
            )
        )
    if scholarship == 1:
        factors.append(
            tr(
                "The social assistance field was associated with attendance patterns in the historical training data.",
                "ارتبط حقل الدعم الاجتماعي بأنماط الحضور في بيانات التدريب التاريخية.",
                active_lang,
            )
        )

    return {
        "probability": round(prob, 4),
        "risk_category": risk_category,
        "lead_days": lead_days,
        "factors": factors,
        "contributions": contributions,
    }


def render_prediction_page(patients: list[dict[str, Any]]) -> None:
    """Renders the Streamlit AI No-Show Prediction interface."""
    lang = get_lang()
    _, metadata = load_model_and_metadata()
    model_label = metadata["model_type"] if metadata else "Scikit-Learn Classifier"
    clinic_cfg = get_clinic_settings()

    render_page_header(
        title=tr(
            "AI-Based No-Show Risk Intelligence",
            "نظام الذكاء الاصطناعي للتنبؤ بالغياب وتحليل المخاطر",
            lang,
        ),
        subtitle=tr(
            f"Powered by a trained {model_label} benchmarked on 110,527 historical outpatient visits "
            "to score attendance probability, quantify per-feature drivers, and target reminder interventions.",
            f"مدعوم بنموذج {model_label} مدرّب ومقاس على 110,527 زيارة عيادية تاريخية لتقدير احتمالية الحضور وتحديد العوامل المؤثرة وتوجيه التدخلات.",
            lang,
        ),
        icon_key="prediction",
        eyebrow=clinic_cfg.get("clinic_name", "MediOptima AI"),
        badge_text=tr("Predictive AI", "ذكاء اصطناعي تنبؤي", lang),
        lang=lang,
    )

    tab1, tab2, tab3 = st.tabs(
        [
            tr("Live Risk Calculator", "حاسبة المخاطر الفورية", lang),
            tr(
                "Model Benchmark & Academic Validation",
                "مقارنة النماذج والتحقق الأكاديمي",
                lang,
            ),
            tr(
                "Upcoming Appointments Risk Audit",
                "تدقيق مخاطر المواعيد القادمة",
                lang,
            ),
        ]
    )

    with tab1:
        st.subheader(
            tr(
                "Evaluate Appointment Attendance Probability",
                "تقييم احتمالية حضور الموعد",
                lang,
            )
        )

        mode = st.radio(
            tr("Evaluation Mode:", "وضع التقييم:", lang),
            ["existing", "custom"],
            horizontal=True,
            format_func=lambda m: (
                tr("Select Existing Patient", "اختيار مريض مسجل", lang)
                if m == "existing"
                else tr(
                    "Enter Custom Hypothetical Profile",
                    "إدخال ملف مريض افتراضي مخصص",
                    lang,
                )
            ),
        )

        col1, col2 = st.columns([1, 1], gap="large")
        eval_btn = False
        sched_date_str = date.today().strftime("%Y-%m-%d")
        appt_date = date.today()
        sms_val = 1
        patient_data: dict[str, Any] = {}

        if mode == "existing":
            if not patients:
                st.warning(
                    tr(
                        "No patients registered yet. Add patients in Patient Management first.",
                        "لا يوجد مرضى مسجلون بعد. أضف مرضى من صفحة إدارة المرضى أولاً.",
                        lang,
                    )
                )
            else:
                with col1:
                    st.markdown(
                        f"#### {tr('Patient & Schedule Selection', 'اختيار المريض وتاريخ الموعد', lang)}"
                    )
                    patient_options = {
                        f"#{p['id']} - {p['first_name']} {p['last_name']} ({tr('Age', 'العمر', lang)}: {p['age']}, {t_gender(p['gender'], lang)})": p
                        for p in patients
                    }
                    selected_label = st.selectbox(
                        tr("Select Patient:", "اختر المريض:", lang),
                        list(patient_options.keys()),
                    )
                    patient_data = patient_options[selected_label]

                    appt_date = st.date_input(
                        tr("Appointment Date:", "تاريخ الموعد:", lang),
                        value=date.today() + timedelta(days=7),
                        min_value=date.today(),
                    )
                    sms_choice = st.selectbox(
                        tr("SMS Reminder Planned?", "هل سيتم إرسال تذكير SMS؟", lang),
                        ["yes", "no"],
                        format_func=lambda s: (
                            tr("Yes (Scheduled)", "نعم (مجدول)", lang)
                            if s == "yes"
                            else tr("No (Unscheduled)", "لا (غير مجدول)", lang)
                        ),
                    )
                    sms_val = 1 if sms_choice == "yes" else 0

                    lead_preview = (appt_date - date.today()).days
                    visit_wd = t_day(appt_date.strftime("%A"), lang)
                    st.info(
                        tr(
                            f"📅 Lead Time: **{lead_preview} days** between today and scheduled visit ({visit_wd}).",
                            f"📅 فارق الأيام: **{lead_preview} يوماً** بين اليوم وموعد الزيارة ({visit_wd}).",
                            lang,
                        )
                    )
                    eval_btn = st.button(
                        tr(
                            "⚡ Run No-Show Risk Assessment",
                            "⚡ تشغيل تقييم مخاطر الغياب",
                            lang,
                        ),
                        type="primary",
                        width="stretch",
                    )
        else:
            with col1:
                st.markdown(
                    f"#### {tr('Custom Patient Parameters', 'بيانات المريض الافتراضية', lang)}"
                )
                c_age = st.slider(tr("Patient Age:", "عمر المريض:", lang), 0, 100, 42)
                c_gender = st.selectbox(
                    tr("Gender:", "النوع:", lang),
                    ["Female", "Male"],
                    format_func=lambda g: t_gender(g, lang),
                )
                c_col1, c_col2 = st.columns(2)
                with c_col1:
                    c_scholarship = st.checkbox(
                        tr(
                            "Social Assistance / Scholarship",
                            "دعم اجتماعي / برنامج رعاية",
                            lang,
                        )
                    )
                    c_hyp = st.checkbox(tr("Hypertension", "ارتفاع ضغط الدم", lang))
                    c_diab = st.checkbox(tr("Diabetes", "مرض السكري", lang))
                with c_col2:
                    c_alc = st.checkbox(tr("Alcoholism", "إدمان الكحول", lang))
                    c_dis = st.checkbox(
                        tr("Disability / Mobility", "إعاقة / صعوبة حركة", lang)
                    )
                    sms_val = (
                        1
                        if st.checkbox(
                            tr("SMS Reminder Sent", "إرسال تذكير SMS", lang), value=True
                        )
                        else 0
                    )

                appt_date = st.date_input(
                    tr("Target Appointment Date:", "تاريخ الموعد المستهدف:", lang),
                    value=date.today() + timedelta(days=7),
                    min_value=date.today(),
                    key="custom_appt_date",
                )
                lead_days_custom = st.slider(
                    tr(
                        "Days in Advance Booked (Lead Time):",
                        "عدد أيام الحجز المسبق (Lead Time):",
                        lang,
                    ),
                    0,
                    90,
                    14,
                )
                simulated_sched_date = appt_date - timedelta(days=lead_days_custom)
                sched_date_str = simulated_sched_date.strftime("%Y-%m-%d")
                visit_wd_c = t_day(appt_date.strftime("%A"), lang)
                st.caption(
                    tr(
                        f"Simulated booking created on **{sched_date_str}** for visit on "
                        f"**{appt_date.strftime('%Y-%m-%d')} ({visit_wd_c})**.",
                        f"محاكاة حجز تم إنشاؤه بتاريخ **{sched_date_str}** لزيارة يوم "
                        f"**{appt_date.strftime('%Y-%m-%d')} ({visit_wd_c})**.",
                        lang,
                    )
                )

                patient_data = {
                    "age": c_age,
                    "gender": "M" if c_gender == "Male" else "F",
                    "scholarship": 1 if c_scholarship else 0,
                    "hypertension": 1 if c_hyp else 0,
                    "diabetes": 1 if c_diab else 0,
                    "alcoholism": 1 if c_alc else 0,
                    "disability": 1 if c_dis else 0,
                }
                eval_btn = st.button(
                    tr(
                        "⚡ Run No-Show Risk Assessment",
                        "⚡ تشغيل تقييم مخاطر الغياب",
                        lang,
                    ),
                    type="primary",
                    width="stretch",
                    key="custom_eval_btn",
                )

        with col2:
            st.markdown(
                f"#### {tr('Risk Assessment Output', 'نتائج تقييم المخاطرة', lang)}"
            )
            if eval_btn and patient_data:
                result = predict_noshow(
                    patient=patient_data,
                    appointment_date=appt_date.strftime("%Y-%m-%d"),
                    scheduled_date=sched_date_str,
                    sms_received=sms_val,
                )
                prob = result["probability"]
                category = result["risk_category"]
                cat_disp = t_risk(category, lang)

                color = (
                    "#10B981"
                    if category == "Low"
                    else ("#F59E0B" if category == "Medium" else "#EF4444")
                )

                fig = go.Figure(
                    go.Indicator(
                        mode="gauge+number",
                        value=prob * 100,
                        title={
                            "text": tr(
                                f"Predicted No-Show Risk: {category.upper()}",
                                f"مستوى مخاطرة الغياب المتوقع: {cat_disp}",
                                lang,
                            ),
                            "font": {"size": 18, "color": color},
                        },
                        number={"suffix": "%", "valueformat": ".1f"},
                        gauge={
                            "axis": {"range": [0, 100], "tickwidth": 1},
                            "bar": {"color": color},
                            "steps": [
                                {"range": [0, 30], "color": "#ECFDF5"},
                                {"range": [30, 55], "color": "#FEF3C7"},
                                {"range": [55, 100], "color": "#FEE2E2"},
                            ],
                            "threshold": {
                                "line": {"color": "#0f172a", "width": 3},
                                "thickness": 0.75,
                                "value": prob * 100,
                            },
                        },
                    )
                )
                fig.update_layout(
                    height=240, margin={"l": 20, "r": 20, "t": 40, "b": 10}
                )
                st.plotly_chart(fig, width="stretch")

                # Local sensitivity waterfall / bar chart
                contribs = result.get("contributions", [])
                if contribs:
                    st.markdown(
                        f"**{tr('Model Sensitivity Attribution (vs. Same-Day Baseline):', 'تحليل حساسية العوامل (مقارنة بالحجز الفوري):', lang)}**"
                    )
                    inc_lbl = tr("Increases Risk", "يرفع المخاطرة", lang)
                    dec_lbl = tr("Reduces Risk", "يخفض المخاطرة", lang)
                    cdf = pd.DataFrame(contribs)
                    cdf["direction"] = cdf["delta_pct"].apply(
                        lambda v: inc_lbl if v >= 0 else dec_lbl
                    )
                    pp_unit = tr("pp", "نقطة", lang)
                    fig_c = px.bar(
                        cdf,
                        x="delta_pct",
                        y="label",
                        orientation="h",
                        color="direction",
                        color_discrete_map={
                            inc_lbl: "#ef4444",
                            dec_lbl: "#10b981",
                        },
                        text=cdf["delta_pct"].apply(lambda v: f"{v:+.1f} {pp_unit}"),
                    )
                    fig_c.update_layout(
                        height=210,
                        margin={"l": 10, "r": 10, "t": 10, "b": 10},
                        yaxis={"autorange": "reversed", "title": ""},
                        xaxis_title=tr(
                            "Percentage-Point Risk Shift",
                            "مقدار تغير المخاطرة (بالنقاط المئوية)",
                            lang,
                        ),
                        showlegend=False,
                    )
                    st.plotly_chart(fig_c, width="stretch")

                st.markdown(
                    f"**{tr('Clinical & Behavioral Interpretation:', 'التفسير السريري والسلوكي:', lang)}**"
                )
                for f in result["factors"]:
                    st.markdown(f"- {f}")

                # Counterfactual What-If Intervention Simulator
                lead_val = float(result.get("lead_days", 0))
                if sms_val == 0 or lead_val > 3:
                    st.markdown("---")
                    st.markdown(
                        f"#### {tr('🎯 Counterfactual Intervention Simulator', '🎯 محاكي التدخلات التصحيحية (ماذا لو؟)', lang)}"
                    )
                    sim_sms_res = predict_noshow(
                        patient=patient_data,
                        appointment_date=appt_date.strftime("%Y-%m-%d"),
                        scheduled_date=sched_date_str,
                        sms_received=1,
                    )
                    short_sched_dt = (appt_date - timedelta(days=2)).strftime(
                        "%Y-%m-%d"
                    )
                    sim_combo_res = predict_noshow(
                        patient=patient_data,
                        appointment_date=appt_date.strftime("%Y-%m-%d"),
                        scheduled_date=short_sched_dt,
                        sms_received=1,
                    )
                    pp_unit = tr("pp", "نقطة", lang)
                    s1, s2, s3 = st.columns(3)
                    s1.metric(
                        tr("Current Risk", "المخاطرة الحالية", lang),
                        f"{prob * 100:.1f}%",
                    )
                    s2.metric(
                        tr("With SMS Enabled", "مع تفعيل تذكير SMS", lang),
                        f"{sim_sms_res['probability'] * 100:.1f}%",
                        delta=f"{(sim_sms_res['probability'] - prob) * 100:+.1f} {pp_unit}",
                        delta_color="inverse",
                    )
                    s3.metric(
                        tr("SMS + 2-Day Lead Window", "SMS + تقليص المدة ليومين", lang),
                        f"{sim_combo_res['probability'] * 100:.1f}%",
                        delta=f"{(sim_combo_res['probability'] - prob) * 100:+.1f} {pp_unit}",
                        delta_color="inverse",
                    )

                st.markdown("---")
                st.markdown(
                    f"**{tr('Recommended Operational Action:', 'الإجراء التشغيلي الموصى به:', lang)}**"
                )
                if category == "High":
                    st.error(
                        tr(
                            "🚨 **High Risk**: Initiate phone call 24 hours prior; verify SMS delivery or prepare waiting-list backfill standby.",
                            "🚨 **مخاطرة مرتفعة**: يُنصح بإجراء مكالمة تأكيد هاتفية قبل 24 ساعة أو تجهيز مريض بديل من قائمة الانتظار.",
                            lang,
                        )
                    )
                elif category == "Medium":
                    st.warning(
                        tr(
                            "⚠️ **Medium Risk**: Send automated SMS/WhatsApp confirmation with easy 1-click reschedule option.",
                            "⚠️ **مخاطرة متوسطة**: أرسل رسالة تأكيد SMS/واتساب مع رابط مرن لتأكيد الحضور أو إعادة الجدولة.",
                            lang,
                        )
                    )
                else:
                    st.success(
                        tr(
                            "✅ **Low Risk**: Standard automated appointment reminder is sufficient.",
                            "✅ **مخاطرة منخفضة**: التذكير الآلي المعتاد كافٍ لضمان الحضور.",
                            lang,
                        )
                    )
            else:
                st.info(
                    tr(
                        "👈 Select patient parameters and click **Run No-Show Risk Assessment**.",
                        "👈 حدد بيانات المريض وتاريخ الموعد ثم اضغط **تشغيل تقييم مخاطر الغياب**.",
                        lang,
                    )
                )

    with tab2:
        st.subheader(
            tr(
                "Model Architecture, Benchmark & Performance Audit",
                "بنية النموذج ومقارنة الأداء والتحقق العلمي",
                lang,
            )
        )

        if not metadata:
            st.error(
                tr(
                    "Metadata file not found. Please train model using ml/train.py.",
                    "ملف بيانات النموذج غير موجود. يرجى تدريب النموذج عبر ml/train.py.",
                    lang,
                )
            )
        else:
            tm = metadata["test_metrics"]
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric(
                tr("Selected Model", "النموذج المعتمد", lang),
                metadata["model_type"].replace("Classifier", ""),
            )
            m2.metric(
                tr("ROC-AUC Score", "معامل ROC-AUC", lang), f"{tm['roc_auc']:.4f}"
            )
            m3.metric(tr("PR-AUC Score", "معامل PR-AUC", lang), f"{tm['pr_auc']:.4f}")
            m4.metric(
                tr("No-Show Recall", "نسبة استدعاء الغياب", lang),
                f"{tm['recall'] * 100:.1f}%",
            )
            m5.metric(tr("F1-Score", "مقياس F1", lang), f"{tm['f1_score']:.4f}")

            # Multi-Model Comparison Table
            if metadata.get("model_comparison"):
                st.markdown(
                    f"#### {tr('Candidate Classifier Benchmark (Stratified 20% Test Split)', 'مقارنة النماذج المرشحة (على 20% عينة اختبار طبقية)', lang)}"
                )
                comp_df = pd.DataFrame(metadata["model_comparison"])
                comp_df["Status"] = comp_df["selected"].apply(
                    lambda s: (
                        tr("Selected Best", "النموذج الأفضل المختار", lang)
                        if s
                        else tr("Baseline", "نموذج مرجعي", lang)
                    )
                )
                display_comp = comp_df[
                    [
                        "model_name",
                        "roc_auc",
                        "pr_auc",
                        "recall",
                        "precision",
                        "f1_score",
                        "balanced_accuracy",
                        "Status",
                    ]
                ].rename(
                    columns={
                        "model_name": tr("Classifier", "المصنِّف", lang),
                        "roc_auc": "ROC-AUC",
                        "pr_auc": "PR-AUC",
                        "recall": tr("Recall", "الاستدعاء (Recall)", lang),
                        "precision": tr("Precision", "الدقة (Precision)", lang),
                        "f1_score": "F1-Score",
                        "balanced_accuracy": tr(
                            "Balanced Acc", "الدقة المتوازنة", lang
                        ),
                        "Status": tr("Status", "الحالة", lang),
                    }
                )
                st.dataframe(display_comp, width="stretch", hide_index=True)

            col_a, col_b = st.columns([1, 1], gap="large")

            with col_a:
                test_n = metadata["test_samples"]
                st.markdown(
                    f"#### {tr(f'Confusion Matrix ({test_n:,} Test Appointments)', f'مصفوفة الالتباس ({test_n:,} موعد اختبار)', lang)}"
                )
                cm = tm["confusion_matrix"]
                cm_matrix = [
                    [cm["true_negative"], cm["false_positive"]],
                    [cm["false_negative"], cm["true_positive"]],
                ]
                fig_cm = px.imshow(
                    cm_matrix,
                    labels={
                        "x": tr("Predicted Attendance", "التوقع", lang),
                        "y": tr("Actual Attendance", "الواقع الفعلي", lang),
                        "color": tr("Appointments", "عدد المواعيد", lang),
                    },
                    x=[
                        tr("Will Show (0)", "سيحضر (0)", lang),
                        tr("No-Show (1)", "سيغيب (1)", lang),
                    ],
                    y=[
                        tr("Actually Showed (0)", "حضر فعلياً (0)", lang),
                        tr("Actually No-Show (1)", "غاب فعلياً (1)", lang),
                    ],
                    text_auto=True,
                    color_continuous_scale="Blues",
                )
                fig_cm.update_layout(
                    height=320, margin={"l": 20, "r": 20, "t": 30, "b": 20}
                )
                st.plotly_chart(fig_cm, width="stretch")
                actual_ns = cm["false_negative"] + cm["true_positive"]
                st.caption(
                    tr(
                        f"Out of {actual_ns:,} actual no-shows in test set, "
                        f"the model flags **{cm['true_positive']:,}** ({tm['recall'] * 100:.1f}% Recall).",
                        f"من أصل {actual_ns:,} حالة غياب فعلية في الاختبار، التقط النموذج **{cm['true_positive']:,}** حالة بنسبة استدعاء {tm['recall'] * 100:.1f}%.",
                        lang,
                    )
                )

            with col_b:
                imp_method = metadata.get("importance_method", "Feature Importance")
                st.markdown(
                    f"#### {tr(f'Feature Importances ({imp_method})', f'أهمية المتغيرات المؤثرة ({imp_method})', lang)}"
                )
                feat_df = pd.DataFrame(metadata["feature_importances"]).head(8)
                fig_feat = px.bar(
                    feat_df,
                    x="importance",
                    y="feature",
                    orientation="h",
                    color_discrete_sequence=["#0284c7"],
                )
                fig_feat.update_layout(
                    yaxis={
                        "autorange": "reversed",
                        "title": tr("Feature", "المتغير", lang),
                    },
                    xaxis_title=tr("Importance", "درجة الأهمية", lang),
                    height=320,
                    margin={"l": 20, "r": 20, "t": 30, "b": 20},
                    showlegend=False,
                )
                st.plotly_chart(fig_feat, width="stretch")
                st.caption(
                    tr(
                        "Lead days between booking and visit date is the strongest predictive driver, "
                        "followed by age, SMS status, and day of week.",
                        "عدد أيام الانتظار بين الحجز والموعد هو أقوى متغير مؤثر، يليه العمر وتذكير SMS ويوم الزيارة.",
                        lang,
                    )
                )

            # ROC and PR Curves if present
            curves = metadata.get("curves", {})
            if curves.get("roc") and curves.get("pr"):
                col_c1, col_c2 = st.columns([1, 1], gap="large")
                with col_c1:
                    st.markdown(f"#### {tr('ROC Curve', 'منحنى ROC', lang)}")
                    fig_roc = go.Figure()
                    fig_roc.add_trace(
                        go.Scatter(
                            x=curves["roc"]["fpr"],
                            y=curves["roc"]["tpr"],
                            mode="lines",
                            name=f"ROC (AUC={tm['roc_auc']:.3f})",
                            line={"color": "#0284c7", "width": 3},
                        )
                    )
                    fig_roc.add_trace(
                        go.Scatter(
                            x=[0, 1],
                            y=[0, 1],
                            mode="lines",
                            name=tr("Random Baseline", "الخط العشوائي", lang),
                            line={"color": "#94a3b8", "dash": "dash"},
                        )
                    )
                    fig_roc.update_layout(
                        height=300,
                        margin={"l": 20, "r": 20, "t": 20, "b": 20},
                        xaxis_title=tr(
                            "False Positive Rate", "معدل الإنذار الكاذب", lang
                        ),
                        yaxis_title=tr("True Positive Rate", "معدل الكشف الصحيح", lang),
                    )
                    st.plotly_chart(fig_roc, width="stretch")

                with col_c2:
                    st.markdown(
                        f"#### {tr('Precision-Recall Curve', 'منحنى الدقة والاستدعاء (PR)', lang)}"
                    )
                    fig_pr = go.Figure()
                    fig_pr.add_trace(
                        go.Scatter(
                            x=curves["pr"]["recall"],
                            y=curves["pr"]["precision"],
                            mode="lines",
                            name=f"PR (AUC={tm['pr_auc']:.3f})",
                            line={"color": "#10b981", "width": 3},
                        )
                    )
                    fig_pr.add_hline(
                        y=metadata["no_show_base_rate"],
                        line_dash="dash",
                        line_color="#94a3b8",
                        annotation_text=tr(
                            "Base No-Show Rate", "معدل الغياب الأساسي", lang
                        ),
                    )
                    fig_pr.update_layout(
                        height=300,
                        margin={"l": 20, "r": 20, "t": 20, "b": 20},
                        xaxis_title=tr("Recall", "الاستدعاء", lang),
                        yaxis_title=tr("Precision", "الدقة", lang),
                    )
                    st.plotly_chart(fig_pr, width="stretch")

            st.markdown("---")
            st.markdown(
                f"#### {tr('Clinical Operating-Point & Cost-Benefit Audit', 'تحليل نقطة التشغيل السريرية وجدوى التكلفة', lang)}"
            )
            cm_val = tm["confusion_matrix"]
            st.info(
                tr(
                    f"📌 **Clinical Decision Trade-Off:** Out of **{metadata['test_samples']:,}** unseen visits, "
                    f"the classifier flags **{cm_val['true_positive']:,}** actual no-shows (`{tm['recall'] * 100:.1f}%` recall) "
                    f"while letting only **{cm_val['false_negative']:,}** slip past unflagged. "
                    f"The **{cm_val['false_positive']:,}** false alarms only trigger low-cost automated SMS reminders, "
                    "whereas preventing missed consultations preserves high-value physician chair time.",
                    f"📌 **الموازنة السريرية للقرار:** من أصل **{metadata['test_samples']:,}** زيارة لم يرها النموذج، "
                    f"ينجح في رصد **{cm_val['true_positive']:,}** حالة غياب حقيقية (استدعاء `{tm['recall'] * 100:.1f}%`) "
                    f"بينما تفوته **{cm_val['false_negative']:,}** حالة فقط. "
                    f"أما حالات الإنذار الاحتياطي ({cm_val['false_positive']:,}) فتكلفتها مجرد رسالة SMS بسيطة، مقابل إنقاذ وقت الطبيب والعيادة من الهدر.",
                    lang,
                )
            )

            st.markdown(
                f"#### {tr('Dataset & Methodology Transparency', 'شفافية البيانات ومنهجية التدريب', lang)}"
            )
            if lang == "ar":
                st.markdown(
                    f"""
                    - **مجموعة بيانات التدريب**: {metadata["dataset_name"]} ({metadata["total_samples"]:,} سجل سريري).
                    - **بروتوكول التقسيم**: تقسيم طبقي 80/20 للتدريب والاختبار ({metadata["train_samples"]:,} تدريب، {metadata["test_samples"]:,} اختبار).
                    - **معدل الغياب الأساسي**: {metadata["no_show_base_rate"] * 100:.1f}%.
                    - **معالجة عدم توازن الفئات**: وزن الفئات الحساس للتكلفة (`class_weight="balanced"`).
                    - **تنويه الحوكمة السريرية**: {metadata["clinical_disclaimer"]}
                    """
                )
            else:
                st.markdown(
                    f"""
                    - **Training Dataset**: {metadata["dataset_name"]} ({metadata["total_samples"]:,} clinical records).
                    - **Split Protocol**: Stratified 80/20 train/test split ({metadata["train_samples"]:,} train, {metadata["test_samples"]:,} test).
                    - **Base No-Show Rate**: {metadata["no_show_base_rate"] * 100:.1f}%.
                    - **Class Imbalance Strategy**: Cost-sensitive class weighting (`class_weight="balanced"`).
                    - **Clinical Governance Disclaimer**: {metadata["clinical_disclaimer"]}
                    """
                )

    with tab3:
        st.subheader(
            tr(
                "Upcoming Active Appointments Risk Audit",
                "تدقيق مخاطر المواعيد القادمة النشطة",
                lang,
            )
        )
        st.caption(
            tr(
                "Review all active upcoming appointments sorted by predicted no-show risk and dispatch SMS reminders.",
                "مراجعة كافة المواعيد القادمة مرتبة حسب خطورة الغياب المتوقعة وإرسال تذكيرات SMS فورية.",
                lang,
            )
        )
        all_appts = get_appointments()
        today_str = date.today().strftime("%Y-%m-%d")
        active_upcoming = [
            a
            for a in all_appts
            if a["status"] in ("scheduled", "confirmed")
            and a["appointment_date"] >= today_str
        ]

        if not active_upcoming:
            st.info(
                tr(
                    "No upcoming active appointments found.",
                    "لا توجد مواعيد نشطة قادمة حالياً.",
                    lang,
                )
            )
        else:
            active_upcoming.sort(
                key=lambda x: x.get("predicted_noshow_prob") or 0.0, reverse=True
            )
            audit_rows = [
                {
                    tr("Appt ID", "رقم الموعد", lang): f"#{a['id']}",
                    tr("Date", "التاريخ", lang): a["appointment_date"],
                    tr("Time", "الوقت", lang): a["appointment_time"],
                    tr(
                        "Patient", "المريض", lang
                    ): f"{a['patient_first_name']} {a['patient_last_name']}",
                    tr("Doctor", "الطبيب", lang): a["doctor_name"],
                    tr("Risk Tier", "مستوى المخاطرة", lang): t_risk(
                        a.get("risk_category"), lang
                    ),
                    tr("Probability", "الاحتمالية", lang): (
                        f"{(a['predicted_noshow_prob'] or 0) * 100:.1f}%"
                        if a.get("predicted_noshow_prob") is not None
                        else "—"
                    ),
                    tr("SMS Sent", "تم إرسال SMS", lang): tr("Yes", "نعم", lang)
                    if a.get("sms_sent")
                    else tr("No", "لا", lang),
                }
                for a in active_upcoming
            ]
            st.dataframe(pd.DataFrame(audit_rows), width="stretch", hide_index=True)

            # One-click SMS reminder action for unsent or high-risk appointments
            unsent = [a for a in active_upcoming if not a.get("sms_sent")]
            if unsent:
                st.markdown(
                    f"#### {tr('Quick Intervention: Trigger SMS Reminder & Re-Score', 'تدخل سريع: إرسال تذكير SMS وإعادة التقييم', lang)}"
                )
                opt_map = {
                    f"#{a['id']} - {a['patient_first_name']} {a['patient_last_name']} ({a['appointment_date']} {a['appointment_time']}) — {tr('Risk:', 'المخاطرة:', lang)} {t_risk(a.get('risk_category'), lang)}": a
                    for a in unsent
                }
                sel_u = st.selectbox(
                    tr(
                        "Select Appointment Missing SMS:",
                        "اختر الموعد الذي ينقصه تذكير SMS:",
                        lang,
                    ),
                    list(opt_map.keys()),
                )
                target_a = opt_map[sel_u]
                if st.button(
                    tr(
                        "📲 Mark SMS Reminder Sent & Re-Evaluate Risk",
                        "📲 تأكيد إرسال SMS وإعادة تقييم المخاطرة",
                        lang,
                    ),
                    type="primary",
                ):
                    pat = get_patient_by_id(target_a["patient_id"])
                    if pat:
                        new_pred = predict_noshow(
                            patient=pat,
                            appointment_date=target_a["appointment_date"],
                            scheduled_date=date.today().strftime("%Y-%m-%d"),
                            sms_received=1,
                        )
                        ok, err = update_appointment(
                            target_a["id"],
                            {
                                "patient_id": target_a["patient_id"],
                                "doctor_id": target_a["doctor_id"],
                                "appointment_date": target_a["appointment_date"],
                                "appointment_time": target_a["appointment_time"],
                                "end_time": target_a["end_time"],
                                "duration_minutes": target_a["duration_minutes"],
                                "status": target_a["status"],
                                "predicted_noshow_prob": new_pred["probability"],
                                "risk_category": new_pred["risk_category"],
                                "reason_for_visit": target_a.get("reason_for_visit"),
                                "sms_sent": 1,
                                "notes": target_a.get("notes"),
                            },
                        )
                        if ok:
                            st.success(
                                tr(
                                    f"SMS marked sent for Appointment #{target_a['id']}. "
                                    f"Updated risk: **{new_pred['risk_category']}** ({new_pred['probability'] * 100:.1f}%).",
                                    f"تم تسجيل إرسال SMS للموعد #{target_a['id']}. "
                                    f"المخاطرة المحدثة: **{t_risk(new_pred['risk_category'], lang)}** ({new_pred['probability'] * 100:.1f}%).",
                                    lang,
                                )
                            )
                            st.rerun()
                        else:
                            st.error(
                                tr(
                                    "Could not update appointment: ",
                                    "تعذر تحديث الموعد: ",
                                    lang,
                                )
                                + (err or "")
                            )
