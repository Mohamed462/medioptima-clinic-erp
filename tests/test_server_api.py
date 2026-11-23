"""End-to-end API, SSR SEO, RBAC, and clinical workflow tests for the Starlette ASGI app."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta

from starlette.testclient import TestClient

from database.db import create_waiting_entry, get_appointment_by_id
import server as server_module
from server import app


def test_ssr_seo_routes_and_metadata() -> None:
    with TestClient(app) as client:
        res_ar = client.get("/?lang=ar")
        assert res_ar.status_code == 200
        html_ar = res_ar.text
        assert '<html lang="ar" dir="rtl">' in html_ar
        assert '<meta name="description"' in html_ar
        assert '<link rel="canonical"' in html_ar
        assert "application/ld+json" in html_ar

        ld_match = re.search(
            r'<script type="application/ld\+json">(.*?)</script>', html_ar, re.DOTALL
        )
        assert ld_match is not None
        parsed_ld = json.loads(ld_match.group(1))
        assert "@graph" in parsed_ld

        res_en = client.get("/?lang=en")
        assert res_en.status_code == 200
        assert '<html lang="en" dir="ltr">' in res_en.text

        assert client.get("/robots.txt").status_code == 200
        assert "Sitemap:" in client.get("/robots.txt").text
        assert client.get("/sitemap.xml").status_code == 200
        assert client.get("/static/css/main.css").status_code == 200
        assert client.get("/static/js/app.js").status_code == 200


def test_rbac_enforcement_and_demo_login_flows() -> None:
    with TestClient(app) as client:
        # Unauthenticated dashboard fails cleanly with 401
        unauth = client.get("/api/dashboard")
        assert unauth.status_code == 401

        # Patient demo login cannot access admin governance or doctors directory
        p_login = client.post("/api/auth/demo-login", json={"username": "patient"})
        assert p_login.status_code == 200
        assert p_login.json()["user"]["role"] == "patient"

        assert client.get("/api/admin/users").status_code == 403
        assert client.get("/api/dashboard").status_code == 403
        assert client.get("/api/appointments").status_code == 200

        # Admin login unlocks full governance, patients, AI, waiting, optimizer
        a_login = client.post("/api/auth/demo-login", json={"username": "admin"})
        assert a_login.status_code == 200
        assert a_login.json()["user"]["role"] == "admin"

        dash = client.get("/api/dashboard")
        assert dash.status_code == 200
        assert "kpis" in dash.json()
        assert "charts" in dash.json()

        users = client.get("/api/admin/users")
        assert users.status_code == 200
        assert len(users.json()["users"]) >= 4


def test_patient_and_physician_creation_from_workspace_forms() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        patient = client.post(
            "/api/patients",
            json={
                "first_name": "Flow",
                "last_name": "Verification",
                "phone": "+20 100 123 4567",
                "email": "flow.verification@example.test",
                "age": 35,
                "gender": "F",
                "diabetes": True,
                "scholarship": True,
                "preferred_language": "ar",
            },
        )
        assert patient.status_code == 200
        patient_id = patient.json()["id"]
        patient_row = next(
            row for row in client.get("/api/patients").json()["patients"]
            if row["id"] == patient_id
        )
        assert patient_row["diabetes"] == 1
        assert patient_row["scholarship"] == 1

        physician = client.post(
            "/api/doctors",
            json={
                "name": "Dr. Flow Verification",
                "specialization": "Cardiology",
                "phone": "+20 100 765 4321",
                "email": "flow.verification@clinic.example.test",
                "working_days": "Monday,Wednesday,Friday",
                "start_time": "09:00",
                "end_time": "17:00",
                "break_start": "12:30",
                "break_end": "13:30",
                "slot_duration_minutes": 30,
                "room_number": "QA-1",
            },
        )
        assert physician.status_code == 200, physician.text
        physician_id = physician.json()["id"]
        physician_row = next(
            row for row in client.get("/api/doctors").json()["doctors"]
            if row["id"] == physician_id
        )
        assert physician_row["phone"] == "+20 100 765 4321"
        assert physician_row["email"] == "flow.verification@clinic.example.test"

        invalid_schedule = client.post(
            "/api/doctors",
            json={"name": "Invalid Schedule", "phone": "555", "start_time": "10:00", "end_time": "09:00"},
        )
        assert invalid_schedule.status_code == 400


def test_clinical_engines_ai_waiting_optimizer_and_passes() -> None:
    with TestClient(app) as client:
        client.post("/api/auth/demo-login", json={"username": "admin"})
        pats = client.get("/api/patients").json()["patients"]
        docs = client.get("/api/doctors").json()["doctors"]
        assert len(pats) >= 1 and len(docs) >= 1

        target_date = (date.today() + timedelta(days=3)).strftime("%Y-%m-%d")

        # AI risk prediction
        ai_res = client.post(
            "/api/ai/predict",
            json={
                "mode": "existing",
                "patient_id": pats[0]["id"],
                "appointment_date": target_date,
                "sms_received": True,
            },
        )
        assert ai_res.status_code == 200
        ai_json = ai_res.json()
        assert 0.0 <= ai_json["prediction"]["probability"] <= 1.0
        assert len(ai_json["curve"]) == 6

        ai_audit = client.post("/api/ai/audit-upcoming").json()
        evidence = ai_audit["model_evidence"]
        assert evidence["split_method"].startswith("GroupShuffleSplit")
        assert evidence["patient_group_overlap"] == 0
        assert "gender" in evidence["subgroup_metrics"]

        # Waiting time calculator
        wt_res = client.post(
            "/api/waiting/estimate",
            json={
                "doctor_id": docs[0]["id"],
                "appointment_date": target_date,
                "appointment_time": "10:30",
            },
        )
        assert wt_res.status_code == 200
        assert wt_res.json()["estimate"]["estimated_wait_minutes"] >= 0

        # Optimizer recommendation
        opt_res = client.post(
            "/api/optimizer/recommend",
            json={
                "doctor_id": docs[0]["id"],
                "patient_id": pats[0]["id"],
                "preferred_date": target_date,
                "preferred_time_of_day": "any",
                "horizon_days": 5,
            },
        )
        assert opt_res.status_code == 200
        assert isinstance(opt_res.json()["slots"], list)

        # Digital pass & .ics calendar download on an existing appointment
        appts = client.get("/api/appointments").json()["appointments"]
        assert len(appts) >= 1
        aid = appts[0]["id"]
        assert client.get(f"/api/appointments/{aid}/pass.html").status_code == 200
        assert (
            "BEGIN:VCALENDAR" in client.get(f"/api/appointments/{aid}/invite.ics").text
        )


def test_security_headers_and_rate_limiting() -> None:
    with TestClient(app) as client:
        # 1. Security Headers
        res = client.get("/")
        assert res.headers.get("x-content-type-options") == "nosniff"
        assert res.headers.get("x-frame-options") == "DENY"
        assert "strict-origin" in res.headers.get("referrer-policy", "")
        assert "geolocation" in res.headers.get("permissions-policy", "")

        # 2. Rate limiting on auth login (20 requests limit)
        for _ in range(20):
            r = client.post(
                "/api/auth/login", json={"username": "baduser", "password": "bad"}
            )
            assert r.status_code in (401, 429)
        # 21st attempt from same client should hit 429
        r_limited = client.post(
            "/api/auth/login", json={"username": "baduser", "password": "bad"}
        )
        assert r_limited.status_code == 429
        err = r_limited.json()["error"]
        assert "تجاوزت الحد" in err or "too many requests" in err.lower()


def test_health_endpoint_and_production_demo_gate(monkeypatch) -> None:
    monkeypatch.setenv("PRODUCTION", "1")
    monkeypatch.delenv("MEDIOPTIMA_DEMO_MODE", raising=False)
    with TestClient(app) as client:
        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json() == {"ok": True}

        demo_login = client.post(
            "/api/auth/demo-login", json={"username": "admin"}
        )
        assert demo_login.status_code == 404


def test_local_workspace_entry_does_not_show_a_role_picker_event() -> None:
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/local-workspace",
            json={"username": "admin", "local_workspace": True},
        )
        assert login.status_code == 200
        logs = client.get("/api/admin/audit-logs").json()["logs"]
        assert logs[0]["action"] == "LOGIN"
        assert logs[0]["details"] == "Opened local clinic workspace."


def test_patient_can_only_see_own_appointments_and_remove_own_waitlist_item() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        patients = client.get("/api/patients").json()["patients"]
        linked_patient_id = next(
            user["patient_id"]
            for user in client.get("/api/admin/users").json()["users"]
            if user["role"] == "patient"
        )
        other_patient_id = next(p["id"] for p in patients if p["id"] != linked_patient_id)
        foreign_waiting_id = create_waiting_entry(
            {"patient_id": other_patient_id, "priority": "normal"}
        )

        assert client.post("/api/auth/demo-login", json={"username": "patient"}).status_code == 200
        appointments = client.get("/api/appointments").json()["appointments"]
        assert all(a["patient_id"] == linked_patient_id for a in appointments)
        denied = client.delete(f"/api/waitlist/{foreign_waiting_id}")
        assert denied.status_code == 403


def test_unlinked_patient_and_physician_accounts_fail_closed(monkeypatch) -> None:
    for role, route in (("patient", "/api/appointments"), ("doctor", "/api/dashboard")):
        monkeypatch.setattr(
            server_module,
            "_current_user",
            lambda _request, account_role=role: {
                "id": 990,
                "username": "unlinked",
                "role": account_role,
                "patient_id": None,
                "doctor_id": None,
                "is_active": True,
            },
        )
        with TestClient(app) as client:
            assert client.get(route).status_code == 403


def test_physician_views_are_scoped_to_linked_clinic_track() -> None:
    with TestClient(app) as client:
        login = client.post("/api/auth/demo-login", json={"username": "dr.sarah"})
        assert login.status_code == 200
        doctor_id = login.json()["user"]["doctor_id"]
        appointments = client.get("/api/appointments").json()["appointments"]
        assert all(int(a["doctor_id"]) == int(doctor_id) for a in appointments)
        doctors = client.get("/api/doctors").json()["doctors"]
        assert [int(d["id"]) for d in doctors] == [int(doctor_id)]
        patient_ids = {int(a["patient_id"]) for a in appointments}
        listed_patients = client.get("/api/patients").json()["patients"]
        assert {int(p["id"]) for p in listed_patients} <= patient_ids
        risk_audit = client.post("/api/ai/audit-upcoming").json()["audit"]
        own_ids = {int(a["id"]) for a in appointments}
        assert {int(a["id"]) for a in risk_audit} <= own_ids


def test_model_and_delivery_settings_reject_unsafe_values() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        assert client.put("/api/admin/settings", json={"high_risk_threshold": "NaN"}).status_code == 400
        assert client.put("/api/admin/settings", json={"high_risk_threshold": 1.2}).status_code == 400
        assert client.put("/api/admin/settings", json={"consultation_fee": -5}).status_code == 400
        sms = client.put("/api/admin/settings", json={"auto_sms_enabled": True})
        assert sms.status_code == 501


def test_sms_endpoints_do_not_claim_delivery() -> None:
    with TestClient(app) as client:
        login = client.post("/api/auth/demo-login", json={"username": "admin"})
        assert login.status_code == 200

        bulk = client.post("/api/dashboard/bulk-sms")
        assert bulk.status_code == 501
        assert "no messages were sent" in bulk.json()["error"].lower()

        appointments = client.get("/api/appointments").json()["appointments"]
        if appointments:
            single = client.post(f"/api/ai/send-sms/{appointments[0]['id']}")
            assert single.status_code == 501
            assert "no message was sent" in single.json()["error"].lower()


def test_appointment_booking_and_backfill_allocation() -> None:
    with TestClient(app) as client:
        client.post("/api/auth/demo-login", json={"username": "admin"})

        pats = client.get("/api/patients").json()["patients"]
        docs = client.get("/api/doctors").json()["doctors"]
        assert len(pats) > 0 and len(docs) > 0

        doc = docs[0]
        opt_res = client.post(
            "/api/optimizer/recommend",
            json={
                "doctor_id": doc["id"],
                "patient_id": pats[0]["id"],
                "preferred_date": (date.today() + timedelta(days=20)).strftime(
                    "%Y-%m-%d"
                ),
                "preferred_time_of_day": "morning",
                "horizon_days": 10,
            },
        )
        assert opt_res.status_code == 200
        available_slots = opt_res.json()["slots"]
        assert len(available_slots) > 0
        slot = available_slots[0]
        target_date = slot["date"]
        slot_time = slot["start_time"]

        # 1. Booking an appointment via POST /api/appointments
        book_res = client.post(
            "/api/appointments",
            json={
                "patient_id": pats[0]["id"],
                "doctor_id": doc["id"],
                "appointment_date": target_date,
                "appointment_time": slot_time,
                "duration_minutes": 30,
                "reason_for_visit": "Follow up consultation",
                "sms_sent": True,
            },
        )
        assert book_res.status_code == 200, book_res.json()
        new_appt = book_res.json()
        assert "id" in new_appt
        assert new_appt["id"] > 0
        appt_id = new_appt["id"]
        assert get_appointment_by_id(appt_id)["sms_sent"] == 0

        # Cancel the appointment to create backfill opportunity
        cancel_res = client.patch(
            f"/api/appointments/{appt_id}/status", json={"status": "cancelled"}
        )
        assert cancel_res.status_code == 200

        # Create waitlist entry with preferred specialization
        wl_res = client.post(
            "/api/waitlist",
            json={
                "patient_id": pats[0]["id"],
                "preferred_specialization": doc["specialization"],
                "preferred_date": target_date,
                "priority": "urgent",
            },
        )
        assert wl_res.status_code == 200
        wl_id = wl_res.json()["id"]

        # Allocate slot via POST /api/optimizer/backfill/allocate
        alloc_res = client.post(
            "/api/optimizer/backfill/allocate",
            json={
                "waitlist_id": wl_id,
                "doctor_id": doc["id"],
                "patient_id": pats[0]["id"],
                "appointment_date": target_date,
                "appointment_time": slot_time,
                "duration_minutes": 30,
                "reason_for_visit": "Backfill priority slot",
            },
        )
        assert alloc_res.status_code == 200
        assert alloc_res.json().get("ok") is True
        assert alloc_res.json().get("appointment_id", 0) > 0
        allocated = get_appointment_by_id(alloc_res.json()["appointment_id"])
        assert allocated["sms_sent"] == 0

        # Check waitlist status is 'matched'
        wl_list = client.get("/api/waitlist?status=All").json()["waitlist"]
        entry = next((e for e in wl_list if e["id"] == wl_id), None)
        assert entry is not None
        assert entry["status"] == "matched"
        assert entry["preferred_specialization"] == doc["specialization"]


def test_governance_self_demotion_and_doctor_delay_permissions() -> None:
    with TestClient(app) as client:
        # Admin cannot demote self
        client.post("/api/auth/demo-login", json={"username": "admin"})
        users = client.get("/api/admin/users").json()["users"]
        admin_user = next(u for u in users if u["username"] == "admin")
        demote_res = client.patch(
            f"/api/admin/users/{admin_user['id']}",
            json={"role": "receptionist"},
        )
        assert demote_res.status_code == 400
        demote_err = demote_res.json()["error"]
        assert "لا يمكنك" in demote_err or "demote" in demote_err.lower()

        # Doctor delay permission: Doctor can only update their own delay
        docs = client.get("/api/doctors").json()["doctors"]
        client.post("/api/auth/demo-login", json={"username": "doctor"})
        curr_user = client.get("/api/bootstrap").json()["user"]

        other_doc = next(
            (d for d in docs if d["id"] != curr_user.get("doctor_id")), None
        )
        if other_doc and curr_user.get("doctor_id"):
            delay_other = client.patch(
                f"/api/doctors/{other_doc['id']}/delay",
                json={"delay_minutes": 15},
            )
            assert delay_other.status_code == 403

        if curr_user.get("doctor_id"):
            delay_own = client.patch(
                f"/api/doctors/{curr_user['doctor_id']}/delay",
                json={"delay_minutes": 15},
            )
            assert delay_own.status_code == 200


def test_prevent_deletion_of_entities_with_active_appointments() -> None:
    with TestClient(app) as client:
        client.post("/api/auth/demo-login", json={"username": "admin"})
        pats = client.get("/api/patients").json()["patients"]
        docs = client.get("/api/doctors").json()["doctors"]

        doc = docs[0]
        working_days = [w.strip() for w in doc["working_days"].split(",")]
        target_d = date.today() + timedelta(days=3)
        while target_d.strftime("%A") not in working_days:
            target_d += timedelta(days=1)
        target_date = target_d.strftime("%Y-%m-%d")
        slot_time = doc.get("start_time", "09:00")

        # Create active appointment
        client.post(
            "/api/appointments",
            json={
                "patient_id": pats[0]["id"],
                "doctor_id": doc["id"],
                "appointment_date": target_date,
                "appointment_time": slot_time,
                "duration_minutes": 30,
            },
        )

        del_doc = client.delete(f"/api/doctors/{doc['id']}")
        assert del_doc.status_code == 400
        del_doc_err = del_doc.json()["error"]
        assert "لا يمكن حذف" in del_doc_err or "active upcoming" in del_doc_err.lower()

        del_pat = client.delete(f"/api/patients/{pats[0]['id']}")
        assert del_pat.status_code == 400
        del_pat_err = del_pat.json()["error"]
        assert "لا يمكن حذف" in del_pat_err or "active upcoming" in del_pat_err.lower()
