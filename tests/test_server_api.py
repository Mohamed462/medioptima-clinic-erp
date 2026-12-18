"""End-to-end API, SSR SEO, RBAC, and clinical workflow tests for the Starlette ASGI app."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

import pytest
from starlette.testclient import TestClient

import server as server_module
from database.billing import DuplicateInvoiceNumberError
from database.db import (
    create_appointment,
    create_waiting_entry,
    get_appointment_by_id,
    get_doctors,
    get_patients,
    update_appointment_status,
)
from server import app


@pytest.fixture(autouse=True)
def reset_rate_limits_between_api_tests():
    server_module._RATE_LIMIT_STORE.clear()
    yield
    server_module._RATE_LIMIT_STORE.clear()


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
        correlated = client.get("/robots.txt", headers={"X-Request-ID": "campaign-check-1"})
        assert correlated.headers["x-request-id"] == "campaign-check-1"
        generated = client.get("/robots.txt", headers={"X-Request-ID": "not a safe id"})
        assert re.fullmatch(r"[a-f0-9]{24}", generated.headers["x-request-id"])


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


def test_reception_can_check_in_appointment_without_changing_its_status() -> None:
    with TestClient(app, client=("198.51.100.99", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        appointments = client.get("/api/appointments").json()["appointments"]
        appointment = next(
            row for row in appointments if row["status"] in {"scheduled", "confirmed"}
        )
        original_status = appointment["status"]

        checked_in = client.post(f"/api/appointments/{appointment['id']}/check-in")

        assert checked_in.status_code == 200
        refreshed = client.get("/api/appointments").json()["appointments"]
        refreshed_appointment = next(row for row in refreshed if row["id"] == appointment["id"])
        assert refreshed_appointment["status"] == original_status
        assert refreshed_appointment["checked_in_at"]
        assert client.post("/api/lang", json={"lang": "en"}).status_code == 200
        history = client.get(f"/api/appointments/{appointment['id']}/history").json()["history"]
        assert history[0]["new_status"] == "arrived"
        assert history[0]["new_status_label"] == "Arrived"

        duplicate = client.post(f"/api/appointments/{appointment['id']}/check-in")
        assert duplicate.status_code == 409

        client.post("/api/auth/demo-login", json={"username": "patient"})
        forbidden = client.post(f"/api/appointments/{appointment['id']}/check-in")
        assert forbidden.status_code == 403


def test_patient_and_physician_creation_from_workspace_forms() -> None:
    with TestClient(app, client=("198.51.100.48", 12345)) as client:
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
        updated_patient = client.put(
            f"/api/patients/{patient_id}",
            json={
                "first_name": "Flow",
                "last_name": "Verification",
                "phone": "+20 100 000 0000",
                "email": "updated.flow@example.test",
                "age": 35,
                "gender": "F",
                "diabetes": True,
                "scholarship": True,
                "preferred_language": "ar",
            },
        )
        assert updated_patient.status_code == 200
        assert any(
            row["action"] == "UPDATE_PATIENT" and f"#{patient_id}" in row["details"]
            for row in client.get("/api/admin/audit-logs").json()["logs"]
        )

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

        invalid_update = client.put(
            f"/api/doctors/{physician_id}",
            json={"start_time": "18:00", "end_time": "09:00"},
        )
        assert invalid_update.status_code == 400
        unchanged = next(row for row in client.get("/api/doctors").json()["doctors"] if row["id"] == physician_id)
        assert unchanged["start_time"] == "09:00"
        valid_update = client.put(
            f"/api/doctors/{physician_id}",
            json={"room_number": "QA-2"},
        )
        assert valid_update.status_code == 200
        assert next(row for row in client.get("/api/doctors").json()["doctors"] if row["id"] == physician_id)["room_number"] == "QA-2"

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
        assert evidence["model_type"] == "HistGradientBoostingClassifier"
        assert len(evidence["model_artifact_sha256"]) == 64
        assert evidence["training_timestamp"].startswith("2026-")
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

        assert client.get("/api/bootstrap").json()["local_workspace_enabled"] is False
        for username in ("admin", "dr.sarah", "receptionist", "patient"):
            demo_login = client.post(
                "/api/auth/demo-login", json={"username": username}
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
    with TestClient(app, client=("198.51.100.47", 12345)) as client:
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
        for appointment in appointments:
            assert not {"notes", "predicted_noshow_prob", "risk_category", "risk_label", "prob_pct"} & appointment.keys()
        profile = client.get(f"/api/patients/{linked_patient_id}/profile")
        assert profile.status_code == 200
        assert "notes" not in profile.json()["patient"]
        for appointment in profile.json()["appointments"]:
            assert not {"notes", "predicted_noshow_prob", "risk_category"} & appointment.keys()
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
        missing_reason = client.patch(
            f"/api/appointments/{appt_id}/status", json={"status": "cancelled"}
        )
        assert missing_reason.status_code == 400
        cancel_res = client.patch(
            f"/api/appointments/{appt_id}/status",
            json={"status": "cancelled", "reason": "Patient requested a different date"},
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


def test_admin_can_reset_team_password_and_non_admin_cannot() -> None:
    username = "reset_flow_staff"
    new_password = "SaferTemporaryPass123!"
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        created = client.post(
            "/api/admin/users",
            json={
                "username": username,
                "password": "InitialPass123!",
                "full_name": "Reset Flow Staff",
                "role": "receptionist",
            },
        )
        assert created.status_code == 200
        user_id = created.json()["id"]

        reset = client.post(
            f"/api/admin/users/{user_id}/reset-password",
            json={"new_password": new_password},
        )
        assert reset.status_code == 200
        assert any(
            row["action"] == "RESET_PASSWORD"
            for row in client.get("/api/admin/audit-logs").json()["logs"]
        )

        # Use a separate client IP so this auth assertion is independent of
        # login attempts made by the rest of the suite's shared process.
        with TestClient(app, client=("192.0.2.54", 50001)) as staff_client:
            login = staff_client.post(
                "/api/auth/login",
                json={"username": username, "password": new_password},
            )
            assert login.status_code == 200
            forbidden = staff_client.post(
                f"/api/admin/users/{user_id}/reset-password",
                json={"new_password": "AnotherTemporaryPass123!"},
            )
            assert forbidden.status_code == 403




def test_schedule_grid_returns_lane_and_block_shape() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        response = client.get("/api/appointments/schedule-grid", params={"date": date.today().isoformat()})
        assert response.status_code == 200
        payload = response.json()
        assert isinstance(payload.get("lanes"), list)
        for lane in payload["lanes"]:
            assert {"doctor_id", "doctor_name", "room_number", "shift_start", "shift_end", "blocks"} <= lane.keys()
            for block in lane["blocks"]:
                assert {"start", "end", "type", "label"} <= block.keys()

def test_appointment_search_query_filters_rows_and_export_scope() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        appointments = client.get("/api/appointments").json()["appointments"]
        if not appointments:
            return
        first = appointments[0]
        query = first.get("patient_name") or first.get("patient_first_name") or str(first["id"])
        filtered = client.get("/api/appointments", params={"q": query}).json()["appointments"]
        assert filtered
        assert all(
            query.casefold() in " ".join(str(row.get(key) or "") for key in (
                "id", "patient_name", "patient_first_name", "patient_last_name",
                "patient_phone", "doctor_name", "appointment_date", "appointment_time", "status",
            )).casefold()
            for row in filtered
        )
        assert client.get("/api/appointments", params={"q": "no-such-clinic-visit"}).json()["appointments"] == []
        export = client.get("/api/appointments/export.csv", params={"q": query})
        assert export.status_code == 200
        assert query.encode() in export.content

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


def test_invoice_due_date_and_payment_audit_actor() -> None:
    with TestClient(app, client=("198.51.100.49", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        patient = client.get("/api/patients").json()["patients"][0]
        doctor = client.get("/api/doctors").json()["doctors"][0]
        unsupported_settings = client.put("/api/admin/settings", json={"currency": "XYZ"})
        assert unsupported_settings.status_code == 400
        assert client.put("/api/admin/settings", json={"invoice_number_prefix": "CLINIC"}).status_code == 200
        assert client.put("/api/admin/settings", json={"invoice_number_prefix": "BAD PREFIX"}).status_code == 400
        payload = {
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "issue_date": "2099-01-10",
            "due_date": "2099-01-09",
            "currency": "EGP",
            "items": [{"description": "Consultation", "quantity": 1, "unit_price": "100.00"}],
        }
        invalid = client.post("/api/invoices", json=payload)
        assert invalid.status_code == 400
        assert "earlier than issue date" in invalid.json()["error"]
        malformed_date = {**payload, "issue_date": 20990110}
        assert client.post("/api/invoices", json=malformed_date).status_code == 400

        payload["due_date"] = "2099-01-10"
        invalid_line = {**payload, "items": [{"description": "Consultation", "quantity": 0, "unit_price": "100.00"}]}
        assert client.post("/api/invoices", json=invalid_line).status_code == 400
        negative_price = {**payload, "items": [{"description": "Consultation", "quantity": 1, "unit_price": "-0.01"}]}
        assert client.post("/api/invoices", json=negative_price).status_code == 400
        malformed_lines = {**payload, "items": {"description": "not-a-list"}}
        assert client.post("/api/invoices", json=malformed_lines).status_code == 400
        unsupported_currency = {**payload, "currency": "XYZ"}
        assert client.post("/api/invoices", json=unsupported_currency).status_code == 400
        created = client.post("/api/invoices", json=payload)
        assert created.status_code == 201, created.text
        assert created.json()["invoice"]["invoice_number"].startswith("CLINIC-")
        invoice_id = created.json()["invoice"]["id"]
        payment = client.post(
            f"/api/invoices/{invoice_id}/payments",
            json={"amount": "60.00", "method": "cash", "reference": "QA-RECEIPT-1"},
        )
        assert payment.status_code == 200, payment.text
        invoice = payment.json()["invoice"]
        assert invoice["paid_cents"] == 6000
        assert invoice["payments"][0]["recorded_by_username"] == "admin"
        assert invoice["payments"][0]["reference"] == "QA-RECEIPT-1"

        final_payment = client.post(
            f"/api/invoices/{invoice_id}/payments",
            json={"amount": "40.00", "method": "cash"},
        )
        assert final_payment.status_code == 200
        generated_reference = final_payment.json()["invoice"]["payments"][0]["reference"]
        generated_payment_id = final_payment.json()["invoice"]["payments"][0]["id"]
        assert generated_reference.startswith(f"RCT-{invoice_id:05d}-")
        summary = client.get(f"/api/billing/cash-summary?date={date.today().isoformat()}")
        assert summary.status_code == 200
        cash_row = next(row for row in summary.json()["collections"] if row["method"] == "cash")
        assert cash_row["collected_cents"] >= 10000
        assert cash_row["payment_count"] >= 2
        assert client.get("/api/billing/cash-summary?date=invalid").status_code == 400

        client.post("/api/auth/demo-login", json={"username": "patient"})
        assert client.get(f"/api/billing/cash-summary?date={date.today().isoformat()}").status_code == 403
        client.post("/api/auth/demo-login", json={"username": "admin"})

        overpayment = client.post(
            f"/api/invoices/{invoice_id}/payments",
            json={"amount": "0.01", "method": "cash"},
        )
        assert overpayment.status_code == 400
        assert "exceeds" in overpayment.json()["error"].lower()
        void_paid = client.post(f"/api/invoices/{invoice_id}/void")
        assert void_paid.status_code == 400
        client.post("/api/auth/demo-login", json={"username": "patient"})
        denied_reversal = client.post(f"/api/invoices/{invoice_id}/payments/{generated_payment_id}/reverse", json={"reason": "duplicate"})
        assert denied_reversal.status_code == 403
        client.post("/api/auth/demo-login", json={"username": "admin"})
        no_reason = client.post(f"/api/invoices/{invoice_id}/payments/{generated_payment_id}/reverse", json={})
        assert no_reason.status_code == 400
        reversed = client.post(f"/api/invoices/{invoice_id}/payments/{generated_payment_id}/reverse", json={"reason": "Recorded in error"})
        assert reversed.status_code == 200
        reversed_invoice = reversed.json()["invoice"]
        assert reversed_invoice["paid_cents"] == 6000
        rows = client.get(f"/api/billing/cash-summary?date={date.today().isoformat()}").json()["collections"]
        net = next(row for row in rows if row["method"] == "cash" and row["currency"] == cash_row["currency"])
        assert net["collected_cents"] == cash_row["collected_cents"] - 4000
        assert net["payment_count"] == cash_row["payment_count"] - 1
        original_payment = next(row for row in reversed_invoice["payments"] if row["id"] == generated_payment_id)
        assert original_payment["reversal_reason"] == "Recorded in error"
        repeated = client.post(f"/api/invoices/{invoice_id}/payments/{generated_payment_id}/reverse", json={"reason": "duplicate request"})
        assert repeated.status_code == 400
        assert client.put("/api/admin/settings", json={"invoice_number_prefix": "MO"}).status_code == 200


def test_invoice_number_collision_returns_conflict(monkeypatch) -> None:
    def duplicate_invoice_number(**kwargs):
        raise DuplicateInvoiceNumberError("Invoice number already exists.")

    monkeypatch.setattr(server_module, "create_invoice", duplicate_invoice_number)
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        patient = client.get("/api/patients").json()["patients"][0]
        doctor = client.get("/api/doctors").json()["doctors"][0]
        response = client.post(
            "/api/invoices",
            json={
                "patient_id": patient["id"],
                "doctor_id": doctor["id"],
                "items": [{"description": "Consultation", "quantity": 1, "unit_price": "10.00"}],
            },
        )
    assert response.status_code == 409
    assert response.json()["error_code"] == "DUPLICATE_INVOICE_NUMBER"


def test_patient_cannot_choose_staff_only_status_for_new_appointment() -> None:
    with TestClient(app, client=("198.51.100.50", 12345)) as client:
        login = client.post("/api/auth/demo-login", json={"username": "patient"})
        assert login.status_code == 200
        doctors = client.get("/api/bootstrap").json().get("public_doctors", [])
        assert doctors
        doctor = doctors[0]
        target = date.today() + timedelta(days=30)
        working_days = {day.strip() for day in doctor["days"].split(",")}
        while target.strftime("%A") not in working_days:
            target += timedelta(days=1)
        result = client.post(
            "/api/appointments",
            json={
                "doctor_id": doctor["id"],
                "appointment_date": target.isoformat(),
                "appointment_time": doctor["hours"].split(" - ")[0],
                "status": "completed",
            },
        )
        assert result.status_code == 200, result.text
        created = next(row for row in client.get("/api/appointments").json()["appointments"] if row["id"] == result.json()["id"])
        assert created["status"] == "confirmed"


def test_blocked_period_can_be_created_listed_and_removed_with_audit() -> None:
    with TestClient(app, client=("198.51.100.51", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        doctor = client.get("/api/doctors").json()["doctors"][0]
        response = client.post(
            "/api/doctors/blocked-slots",
            json={
                "doctor_id": doctor["id"],
                "blocked_date": "2098-03-04",
                "start_time": "09:00",
                "end_time": "09:30",
                "reason": "QA block",
            },
        )
        assert response.status_code == 200, response.text
        block_id = response.json()["id"]
        listed = client.get("/api/doctors").json()["blocked_slots"]
        assert any(row["id"] == block_id and row["reason"] == "QA block" for row in listed)
        assert client.delete(f"/api/doctors/blocked-slots/{block_id}").status_code == 200
        assert all(row["id"] != block_id for row in client.get("/api/doctors").json()["blocked_slots"])
        assert any(
            row["action"] == "BLOCK_SLOT" and f"#{block_id}" in row["details"]
            for row in client.get("/api/admin/audit-logs").json()["logs"]
        )


def test_blocked_period_rejects_overlap_with_booked_visit() -> None:
    with TestClient(app, client=("198.51.100.54", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        doctor = client.get("/api/doctors").json()["doctors"][0]
        patient = client.post(
            "/api/patients",
            json={"first_name": "Blocked", "last_name": "Check", "phone": "+20 100 111 2298", "age": 30, "gender": "F"},
        )
        assert patient.status_code == 200
        patient_id = patient.json()["id"]
        found = None
        for offset in range(14, 366):
            target = date.today() + timedelta(days=offset)
            slots = server_module.get_candidate_slots_for_day(doctor, target)
            if slots:
                found = (target, slots[0])
                break
        assert found is not None
        target, slot = found
        booking = client.post(
            "/api/appointments",
            json={"patient_id": patient_id, "doctor_id": doctor["id"], "appointment_date": target.isoformat(), "appointment_time": slot["start_time"], "duration_minutes": doctor["slot_duration_minutes"]},
        )
        assert booking.status_code == 200, booking.text
        blocked = client.post(
            "/api/doctors/blocked-slots",
            json={"doctor_id": doctor["id"], "blocked_date": target.isoformat(), "start_time": slot["start_time"], "end_time": slot["end_time"], "reason": "Conflicting request"},
        )
        assert blocked.status_code == 400
        assert "appointment" in blocked.json()["error"].lower()


def test_physician_cannot_reassign_visit_to_unrelated_patient() -> None:
    with TestClient(app, client=("198.51.100.52", 12345)) as client:
        doctor_login = client.post("/api/auth/demo-login", json={"username": "dr.sarah"})
        assert doctor_login.status_code == 200
        doctor_id = doctor_login.json()["user"]["doctor_id"]
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        appointments = client.get("/api/appointments").json()["appointments"]
        own_visits = [row for row in appointments if row["doctor_id"] == doctor_id]
        assert own_visits
        visit = own_visits[0]
        all_patient_ids = {row["id"] for row in client.get("/api/patients").json()["patients"]}
        own_patient_ids = {row["patient_id"] for row in own_visits}
        unrelated = next(iter(all_patient_ids - own_patient_ids))
        assert client.post("/api/auth/demo-login", json={"username": "dr.sarah"}).status_code == 200
        response = client.put(
            f"/api/appointments/{visit['id']}",
            json={
                "patient_id": unrelated,
                "doctor_id": doctor_id,
                "appointment_date": visit["appointment_date"],
                "appointment_time": visit["appointment_time"],
                "duration_minutes": visit["duration_minutes"],
            },
        )
        assert response.status_code == 403


def test_patient_cannot_hold_overlapping_active_visits_with_different_physicians() -> None:
    with TestClient(app, client=("198.51.100.53", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        patients = client.post(
            "/api/patients",
            json={"first_name": "Overlap", "last_name": "Check", "phone": "+20 100 111 2299", "age": 30, "gender": "F"},
        )
        assert patients.status_code == 200
        patient_id = patients.json()["id"]
        doctors = client.get("/api/doctors").json()["doctors"]
        found = None
        for first_index, first_doctor in enumerate(doctors):
            for second_doctor in doctors[first_index + 1:]:
                for offset in range(14, 366):
                    target = date.today() + timedelta(days=offset)
                    first_slots = server_module.get_candidate_slots_for_day(first_doctor, target)
                    second_slots = server_module.get_candidate_slots_for_day(second_doctor, target)
                    second_times = {(slot["start_time"], slot["end_time"]) for slot in second_slots}
                    shared = next((slot for slot in first_slots if (slot["start_time"], slot["end_time"]) in second_times), None)
                    if shared:
                        found = (target, first_doctor, second_doctor, shared)
                        break
                if found:
                    break
            if found:
                break
        assert found is not None, "The synthetic fixture should provide one shared physician slot."
        target, first_doctor, second_doctor, slot = found
        first = client.post(
            "/api/appointments",
            json={"patient_id": patient_id, "doctor_id": first_doctor["id"], "appointment_date": target.isoformat(), "appointment_time": slot["start_time"], "duration_minutes": first_doctor["slot_duration_minutes"]},
        )
        assert first.status_code == 200, first.text
        second = client.post(
            "/api/appointments",
            json={"patient_id": patient_id, "doctor_id": second_doctor["id"], "appointment_date": target.isoformat(), "appointment_time": slot["start_time"], "duration_minutes": second_doctor["slot_duration_minutes"]},
        )
        assert second.status_code == 400
        assert "patient already has" in second.json()["error"].lower()


def test_audit_csv_export_is_admin_only_and_honors_search_filters() -> None:
    with TestClient(app, client=("198.51.100.55", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "patient"}).status_code == 200
        assert client.get("/api/admin/audit-logs/export.csv").status_code == 403
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        created = client.post(
            "/api/patients",
            json={"first_name": "AuditExport", "last_name": "Fixture", "phone": "+20 100 111 2297", "age": 31, "gender": "F"},
        )
        assert created.status_code == 200
        response = client.get(
            "/api/admin/audit-logs/export.csv",
            params={"action": "CREATE_PATIENT", "q": "AuditExport"},
        )
        assert response.status_code == 200
        assert "text/csv" in response.headers["content-type"]
        assert b"AuditExport" in response.content
        assert b"DELETE_PATIENT" not in response.content


def test_staff_profile_panels_return_patient_and_physician_context() -> None:
    with TestClient(app, client=("198.51.100.56", 12345)) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        patient = client.get("/api/patients").json()["patients"][0]
        doctor = client.get("/api/doctors").json()["doctors"][0]
        patient_profile = client.get(f"/api/patients/{patient['id']}/profile")
        doctor_profile = client.get(f"/api/doctors/{doctor['id']}/profile")
        assert patient_profile.status_code == doctor_profile.status_code == 200
        assert {"phone", "email"} <= patient_profile.json()["patient"].keys()
        assert "appointments" in patient_profile.json()
        assert {"specialization", "working_days", "start_time", "end_time"} <= doctor_profile.json()["doctor"].keys()
        assert {"patient_count", "appointment_count", "appointments"} <= doctor_profile.json().keys()



def test_patient_can_review_only_own_status_history_without_staff_reasons() -> None:
    with TestClient(app) as client:
        patient_login = client.post("/api/auth/demo-login", json={"username": "patient"})
        assert patient_login.status_code == 200
        patient_id = int(patient_login.json()["user"]["patient_id"])

        client.post("/api/auth/demo-login", json={"username": "admin"})
        doctors = get_doctors()
        patients = get_patients()
        assert doctors and len(patients) > 1
        doctor = doctors[0]
        doctor_id = int(doctor["id"])
        other_patient_id = next(int(row["id"]) for row in patients if int(row["id"]) != patient_id)
        working_days = set(str(doctor["working_days"]).split(","))
        available_dates = [
            (date(2099, 1, 5) + timedelta(days=offset)).isoformat()
            for offset in range(14)
            if (date(2099, 1, 5) + timedelta(days=offset)).strftime("%A") in working_days
        ]
        assert len(available_dates) >= 2

        own_id, error = create_appointment({
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "appointment_date": available_dates[0],
            "appointment_time": str(doctor["start_time"]),
            "duration_minutes": 30,
            "status": "confirmed",
            "notes": "private staff visit note",
        })
        assert error is None and own_id is not None
        assert update_appointment_status(int(own_id), "cancelled", "private staff cancellation reason")
        other_id, other_error = create_appointment({
            "patient_id": other_patient_id,
            "doctor_id": doctor_id,
            "appointment_date": available_dates[1],
            "appointment_time": str(doctor["start_time"]),
            "duration_minutes": 30,
            "status": "confirmed",
        })
        assert other_error is None and other_id is not None

        client.post("/api/auth/demo-login", json={"username": "patient"})
        own_history = client.get(f"/api/appointments/{own_id}/history")
        assert own_history.status_code == 200
        history = own_history.json()["history"]
        assert [row["new_status"] for row in history][:2] == ["cancelled", "confirmed"]
        assert all("reason" not in row for row in history)
        assert client.get(f"/api/appointments/{other_id}/history").status_code == 403
        assert client.get("/api/appointments/99999999/history").status_code == 404

    with TestClient(app) as anonymous:
        assert anonymous.get(f"/api/appointments/{own_id}/history").status_code == 401


def test_patient_and_physician_profile_validation_is_field_scoped_and_non_mutating() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        invalid_patient = client.post(
            "/api/patients",
            json={"first_name": "A" * 81, "last_name": "Sample", "phone": "+201000000000", "email": "not-an-email"},
        )
        assert invalid_patient.status_code == 400
        assert invalid_patient.json()["error_code"] == "VALIDATION_ERROR"
        assert invalid_patient.json()["field_errors"] == {"first_name": "too_long", "email": "invalid_email"}

        patient = client.post(
            "/api/patients",
            json={"first_name": "Gender", "last_name": "Choice", "phone": "+201000001234", "gender": "Other", "age": 40},
        )
        assert patient.status_code == 200
        patient_id = patient.json()["id"]
        patient_before = next(row for row in client.get("/api/patients").json()["patients"] if row["id"] == patient_id)
        invalid_update = client.put(
            f"/api/patients/{patient_id}",
            json={**patient_before, "phone": "+201000001234", "date_of_birth": "2099-99-99"},
        )
        assert invalid_update.status_code == 400
        assert invalid_update.json()["field_errors"] == {"date_of_birth": "invalid_date"}
        patient_after = next(row for row in client.get("/api/patients").json()["patients"] if row["id"] == patient_id)
        assert patient_after["date_of_birth"] == patient_before["date_of_birth"]
        assert patient_after["gender"] == "Other"

        bad_doctor = client.post(
            "/api/doctors",
            json={"name": "Bad Input", "phone": "555", "email": "bad-email", "current_delay_minutes": "many"},
        )
        assert bad_doctor.status_code == 400
        assert bad_doctor.json()["field_errors"] == {"email": "invalid_email", "current_delay_minutes": "invalid_number"}


def test_possible_patient_duplicates_are_scoped_and_return_minimal_review_fields() -> None:
    with TestClient(app) as client:
        assert client.post("/api/auth/demo-login", json={"username": "patient"}).status_code == 200
        denied = client.post("/api/patients/possible-duplicates", json={"phone": "+1-555-0100"})
        assert denied.status_code == 403

        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        sample = get_patients()[0]
        result = client.post(
            "/api/patients/possible-duplicates",
            json={
                "first_name": sample["first_name"].swapcase(),
                "last_name": sample["last_name"],
                "phone": sample["phone"],
                "email": sample.get("email"),
            },
        )
        assert result.status_code == 200
        candidate = next(row for row in result.json()["candidates"] if row["id"] == sample["id"])
        assert {"phone", "name"}.issubset(set(candidate["matched_on"]))
        assert set(candidate) == {"id", "full_name", "phone", "email", "matched_on"}
        assert "notes" not in candidate and "conditions" not in candidate


def test_reschedule_route_preserves_appointment_id_and_rejects_conflicts() -> None:
    with TestClient(app, client=("198.51.100.82", 12345)) as client:
        patient_login = client.post("/api/auth/demo-login", json={"username": "patient"})
        patient_id = int(patient_login.json()["user"]["patient_id"])
        assert client.post("/api/auth/demo-login", json={"username": "admin"}).status_code == 200
        doctors = get_doctors()
        patients = get_patients()
        doctor = doctors[0]
        doctor_id = int(doctor["id"])
        other_patient = next(int(row["id"]) for row in patients if int(row["id"]) != patient_id)
        working_days = set(str(doctor["working_days"]).split(","))
        dates = [
            (date(2101, 1, 5) + timedelta(days=offset)).isoformat()
            for offset in range(21)
            if (date(2101, 1, 5) + timedelta(days=offset)).strftime("%A") in working_days
        ]
        appointment_time = str(doctor["start_time"])
        original_id, error = create_appointment({
            "patient_id": patient_id, "doctor_id": doctor_id, "appointment_date": dates[0],
            "appointment_time": appointment_time, "duration_minutes": 30, "status": "confirmed",
        })
        assert error is None and original_id is not None
        blocker_id, blocker_error = create_appointment({
            "patient_id": other_patient, "doctor_id": doctor_id, "appointment_date": dates[1],
            "appointment_time": appointment_time, "duration_minutes": 30, "status": "confirmed",
        })
        assert blocker_error is None and blocker_id is not None

        client.post("/api/auth/demo-login", json={"username": "patient"})
        denied = client.post(f"/api/appointments/{original_id}/reschedule", json={"appointment_date": dates[2], "appointment_time": appointment_time})
        assert denied.status_code == 403
        client.post("/api/auth/demo-login", json={"username": "admin"})
        bad = client.post(f"/api/appointments/{original_id}/reschedule", json={"appointment_date": "not-a-date", "appointment_time": appointment_time})
        assert bad.status_code == 400
        conflict = client.post(f"/api/appointments/{original_id}/reschedule", json={"appointment_date": dates[1], "appointment_time": appointment_time})
        assert conflict.status_code == 409
        assert get_appointment_by_id(original_id)["appointment_date"] == dates[0]
        moved = client.post(f"/api/appointments/{original_id}/reschedule", json={"appointment_date": dates[2], "appointment_time": appointment_time})
        assert moved.status_code == 200
        assert moved.json()["appointment"]["id"] == original_id
        assert moved.json()["appointment"]["appointment_date"] == dates[2]
        history = client.get(f"/api/appointments/{original_id}/history").json()["history"]
        assert any("Rescheduled to" in row["reason"] for row in history)


def test_patient_reschedule_request_keeps_current_visit_and_is_private() -> None:
    with TestClient(app, client=("198.51.100.83", 12345)) as client:
        patient_login = client.post("/api/auth/demo-login", json={"username": "patient"})
        patient_id = int(patient_login.json()["user"]["patient_id"])
        client.post("/api/auth/demo-login", json={"username": "admin"})
        doctor = get_doctors()[0]
        weekday = set(str(doctor["working_days"]).split(","))
        target_date = next(
            (date(2101, 1, 5) + timedelta(days=offset)).isoformat()
            for offset in range(30)
            if (date(2101, 1, 5) + timedelta(days=offset)).strftime("%A") in weekday
        )
        appointment_id, error = create_appointment({
            "patient_id": patient_id, "doctor_id": int(doctor["id"]),
            "appointment_date": target_date, "appointment_time": doctor["start_time"],
            "duration_minutes": 30, "status": "confirmed",
        })
        assert error is None and appointment_id is not None
        client.post("/api/auth/demo-login", json={"username": "patient"})
        request_body = {"preferred_date": "2100-01-20", "preferred_time_of_day": "morning"}
        response = client.post(f"/api/appointments/{appointment_id}/reschedule-request", json=request_body)
        assert response.status_code == 201
        assert get_appointment_by_id(appointment_id)["appointment_date"] == target_date
        duplicate = client.post(f"/api/appointments/{appointment_id}/reschedule-request", json=request_body)
        assert duplicate.status_code == 409
        assert duplicate.json()["error_code"] == "REQUEST_ALREADY_OPEN"
        listed = client.get("/api/waitlist?status=waiting").json()["waitlist"]
        linked = next(row for row in listed if row.get("source_appointment_id") == appointment_id)
        assert linked["preferred_date"] == request_body["preferred_date"]
        assert not {"scholarship", "hypertension", "diabetes", "alcoholism", "disability"} & linked.keys()

        client.post("/api/auth/demo-login", json={"username": "admin"})
        staff_denied = client.post(f"/api/appointments/{appointment_id}/reschedule-request", json={})
        assert staff_denied.status_code == 403


def test_patient_cancellation_obeys_admin_configured_window(monkeypatch) -> None:
    with TestClient(app, client=("198.51.100.84", 12345)) as client:
        login = client.post("/api/auth/demo-login", json={"username": "patient"})
        patient_id = int(login.json()["user"]["patient_id"])
        client.post("/api/auth/demo-login", json={"username": "admin"})
        doctor = get_doctors()[0]
        working_days = set(str(doctor["working_days"]).split(","))
        appointment_id = None
        visit_date = ""
        visit_time = ""
        start = datetime.strptime(doctor["start_time"], "%H:%M")
        end = datetime.strptime(doctor["end_time"], "%H:%M")
        for offset in range(1, 31):
            candidate_day = date(2101, 1, 5) + timedelta(days=offset)
            if candidate_day.strftime("%A") not in working_days:
                continue
            slot = start
            while slot + timedelta(minutes=30) <= end:
                candidate_time = slot.strftime("%H:%M")
                candidate_id, error = create_appointment({
                    "patient_id": patient_id, "doctor_id": int(doctor["id"]),
                    "appointment_date": candidate_day.isoformat(), "appointment_time": candidate_time,
                    "duration_minutes": 30, "status": "confirmed",
                })
                if error is None and candidate_id is not None:
                    appointment_id, visit_date, visit_time = candidate_id, candidate_day.isoformat(), candidate_time
                    break
                slot += timedelta(minutes=30)
            if appointment_id is not None:
                break
        assert appointment_id is not None
        appointment_at = datetime.combine(date.fromisoformat(visit_date), datetime.strptime(visit_time, "%H:%M").time())

        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                frozen = appointment_at - timedelta(days=2)
                return frozen.replace(tzinfo=tz) if tz else frozen

        monkeypatch.setattr(server_module, "datetime", FrozenDateTime)
        assert client.put("/api/admin/settings", json={"patient_cancellation_hours": 720}).status_code == 200
        client.post("/api/auth/demo-login", json={"username": "patient"})
        too_late = client.patch(f"/api/appointments/{appointment_id}/status", json={"status": "cancelled"})
        assert too_late.status_code == 409
        assert too_late.json()["error_code"] == "CANCELLATION_WINDOW_CLOSED"
        client.post("/api/auth/demo-login", json={"username": "admin"})
        assert client.put("/api/admin/settings", json={"patient_cancellation_hours": 0}).status_code == 200
        client.post("/api/auth/demo-login", json={"username": "patient"})
        cancelled = client.patch(f"/api/appointments/{appointment_id}/status", json={"status": "cancelled"})
        assert cancelled.status_code == 200
        client.post("/api/auth/demo-login", json={"username": "admin"})
        assert client.put("/api/admin/settings", json={"patient_cancellation_hours": 24}).status_code == 200
