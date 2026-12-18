"""Run from project root with python -m scripts.demo_visits in a demo workspace."""

from datetime import date, timedelta
import os

from database.db import create_appointment, create_waiting_entry, get_db_connection
from database.billing import add_payment, create_invoice


def populate():
    if os.getenv("MEDIOPTIMA_DEMO_MODE") != "1":
        raise SystemExit("Enable demo mode first.")
    with get_db_connection() as db:
        doctors = db.execute(
            "SELECT id FROM doctors WHERE email LIKE 'demo.physician.%@medioptima.example' ORDER BY id"
        ).fetchall()
        patients = db.execute(
            "SELECT id FROM patients WHERE email LIKE 'demo.patient.%@medioptima.example' ORDER BY id"
        ).fetchall()
        if len(doctors) < 4 or len(patients) < 40:
            raise SystemExit("Start the demo workspace first.")
        today = date.today()
        days = [
            today + timedelta(days=i)
            for i in range(-5, 9)
            if (today + timedelta(days=i)).weekday() < 5
        ]
        days = [max(d for d in days if d < today)] + [d for d in days if d >= today][:3]
        for n, day in enumerate(days):
            for i in range(8):
                tag = f"DEMO-{day}-{i}"
                doctor = doctors[i % 4][0]
                patient = patients[n * 8 + i][0]
                state = (
                    ("no-show" if i == 7 else "completed")
                    if not n
                    else ("confirmed", "scheduled", "scheduled", "cancelled")[i % 4]
                )
                row = db.execute(
                    "SELECT id FROM appointments WHERE notes=?", (tag,)
                ).fetchone()
                if row:
                    continue
                data = dict(
                    patient_id=patient,
                    doctor_id=doctor,
                    appointment_date=day.isoformat(),
                    appointment_time=f"{9 + i // 2:02}:00"
                    if i < 6
                    else f"{14 + i % 2}:00",
                    status=state,
                    reason_for_visit=("كشف أول", "متابعة", "استشارة")[i % 3],
                    risk_category=("High", "Medium", "Low")[i % 3],
                    predicted_noshow_prob=(0.78, 0.44, 0.16)[i % 3],
                    notes=tag,
                )
                if n:
                    visit, error = create_appointment(data)
                else:
                    # Historical fixtures are not bookable through the live scheduler.
                    data["end_time"] = data["appointment_time"][:2] + ":30"
                    visit = db.execute(
                        """
                        INSERT INTO appointments(patient_id,doctor_id,appointment_date,appointment_time,end_time,
                        duration_minutes,status,reason_for_visit,risk_category,predicted_noshow_prob,notes)
                        SELECT :patient_id,:doctor_id,:appointment_date,:appointment_time,:end_time,
                        30,:status,:reason_for_visit,:risk_category,:predicted_noshow_prob,:notes
                        WHERE NOT EXISTS (SELECT 1 FROM appointments WHERE appointment_date=:appointment_date
                        AND (doctor_id=:doctor_id OR patient_id=:patient_id)
                        AND appointment_time<:end_time AND end_time>:appointment_time)
                    """,
                        data,
                    )
                    db.commit()
                    if not visit.rowcount:
                        continue
                    visit, error = visit.lastrowid, None
                if error:
                    print(tag, error)
                    continue
                if n and i == 3:
                    create_waiting_entry(
                        dict(
                            patient_id=patients[32 + n][0],
                            doctor_id=doctor,
                            preferred_date=day.isoformat(),
                            priority="urgent",
                            notes=tag,
                        )
                    )
                if not n and i < 4:
                    bill = create_invoice(
                        patient_id=patient,
                        doctor_id=doctor,
                        appointment_id=visit,
                        items=[
                            dict(description="كشف طبي", quantity=1, unit_price=300),
                            dict(description="خدمة إضافية", quantity=2, unit_price=50),
                        ],
                        discount=50,
                        tax_rate=0,
                        currency="EGP",
                        issue_date=day.isoformat(),
                        due_date=(
                            day if i == 0 else today + timedelta(days=3)
                        ).isoformat(),
                        invoice_prefix="DEMO",
                        notes=tag,
                    )
                    if i in (1, 2):
                        add_payment(
                            bill["id"],
                            amount=150 if i == 1 else 350,
                            method="cash" if i == 1 else "card",
                        )
                    print(bill["invoice_number"])


if __name__ == "__main__":
    populate()
