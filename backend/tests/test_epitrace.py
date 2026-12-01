from datetime import datetime, timedelta
from pathlib import Path
from alembic.config import Config
from alembic import command

from app.core.timezone import VN_TZ, format_vn_iso, vn_end_of_day_after
from app.models.entities import AuditLog, Case, ContactFollowup, Disease, DiseaseRuleVersion, Exposure, Location, LocationVisit, Outbreak, Person
from tests.conftest import login_token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_demo_dataset_counts(client):
    token = login_token(client, "admin")
    cases = client.get("/api/v1/cases", headers=_auth(token)).json()
    followups = client.get("/api/v1/followups", headers=_auth(token)).json()
    locations = client.get("/api/v1/locations", headers=_auth(token)).json()
    dups = client.get("/api/v1/persons/duplicates", headers=_auth(token)).json()
    assert len(cases) == 12
    assert len(followups) >= 40
    assert len(locations) == 30
    assert len(dups) == 2


def test_person_with_several_exposures(client, db_session):
    """TC-01: One person with several verified/pending exposures from different sources."""
    token = login_token(client, "dieutravien_hcm")
    p13 = db_session.query(Person).filter(Person.person_code == "NG-0013").first()
    resp = client.get(f"/api/v1/exposures?person_id={p13.id}", headers=_auth(token))
    assert resp.status_code == 200
    exps = resp.json()
    assert len(exps) >= 2
    source_ids = {e["source_person_id"] for e in exps}
    assert len(source_ids) >= 2


def test_contact_to_case_preserves_relationships(client, db_session):
    """TC-02: Contact-to-case conversion preserves all previous exposure relationships."""
    token = login_token(client, "dieutravien_hcm")
    # Pick NG-0014 (active contact with verified exposure)
    p14 = db_session.query(Person).filter(Person.person_code == "NG-0014").first()
    fu = db_session.query(ContactFollowup).filter(ContactFollowup.person_id == p14.id).first()
    exps_before = db_session.query(Exposure).filter(Exposure.target_person_id == p14.id).all()
    assert len(exps_before) >= 1

    conv_resp = client.post(
        f"/api/v1/followups/{fu.id}/convert-to-case",
        json={"classification": "confirmed", "notes": "PCR dương tính sau khi có sốt"},
        headers=_auth(token),
    )
    assert conv_resp.status_code == 201, conv_resp.text
    data = conv_resp.json()
    assert data["person_id"] == str(p14.id)
    assert data["followup_status"] == "converted_to_case"

    exps_after = db_session.query(Exposure).filter(Exposure.target_person_id == p14.id).all()
    assert len(exps_after) == len(exps_before)
    assert {e.id for e in exps_after} == {e.id for e in exps_before}


def test_dynamic_f_level_changes_on_root_switch(client, db_session):
    """TC-03: Dynamic F0..Fn graph degrees change when selecting another root case."""
    token = login_token(client, "dieutravien_hcm")
    c1 = db_session.query(Case).filter(Case.case_code == "MPX-0001").first()
    c3 = db_session.query(Case).filter(Case.case_code == "MPX-0003").first()

    g1 = client.get(f"/api/v1/graph?root_case_id={c1.id}&max_depth=4", headers=_auth(token)).json()
    g3 = client.get(f"/api/v1/graph?root_case_id={c3.id}&max_depth=4", headers=_auth(token)).json()

    f_map_1 = {n["person_id"]: n["f_level"] for n in g1["nodes"] if n.get("person_id")}
    f_map_3 = {n["person_id"]: n["f_level"] for n in g3["nodes"] if n.get("person_id")}

    assert f_map_1[str(c1.person_id)] == 0
    assert f_map_3[str(c3.person_id)] == 0
    assert f_map_1[str(c3.person_id)] != 0
    assert f_map_3[str(c1.person_id)] != 0


def test_cyclic_graph_traversal(client, db_session):
    """TC-04: BFS terminates cleanly on cyclic exposure graphs and preserves cycle edges."""
    token = login_token(client, "dieutravien_hcm")
    c1 = db_session.query(Case).filter(Case.case_code == "MPX-0001").first()
    c3 = db_session.query(Case).filter(Case.case_code == "MPX-0003").first()
    c5 = db_session.query(Case).filter(Case.case_code == "MPX-0005").first()

    # Demo has c1 -> c3 -> c5 -> c1 cycle!
    resp = client.get(f"/api/v1/graph?root_case_id={c1.id}&max_depth=5", headers=_auth(token))
    assert resp.status_code == 200
    graph = resp.json()
    node_pids = {n["person_id"] for n in graph["nodes"] if n.get("person_id")}
    assert str(c1.person_id) in node_pids
    assert str(c3.person_id) in node_pids
    assert str(c5.person_id) in node_pids
    # Cycle edge back to c1 exists
    assert any(
        e["source"] == f"person:{c5.person_id}" and e["target"] == f"person:{c1.person_id}"
        for e in graph["edges"]
    )


def test_spatial_overlap_without_qualifying_exposure(client, db_session):
    """TC-05: Same venue in different rooms/sublocations does NOT auto-confirm exposure and records rejection."""
    token = login_token(client, "truongnhom_hcm")
    outbreak = db_session.query(Outbreak).filter(Outbreak.code == "OD-MPX-HCM-2026").first()
    resp = client.post(
        "/api/v1/spatial-temporal/analyze",
        json={"outbreak_id": str(outbreak.id), "distance_threshold_m": 100.0, "persist_candidates": False},
        headers=_auth(token),
    )
    assert resp.status_code == 200
    candidates = resp.json()["candidates"]
    # MPX-0003 and MPX-0011 both visited Hotel DD-0007 in different rooms -> sublocation_conflict & previously_rejected
    hotel_match = [
        c for c in candidates if c["source_case_code"] == "MPX-0003" and "Khách sạn Bến Thành" in c["location_name"]
    ]
    assert len(hotel_match) >= 1
    assert hotel_match[0]["sublocation_conflict"] is True
    assert hotel_match[0]["candidate_status"] == "previously_rejected"
    assert hotel_match[0]["requires_human_review"] is True


def test_unknown_or_incomplete_time_yields_uncertain(client, db_session):
    """TC-06: Missing / day_only time information produces 'uncertain', never definitive positive/negative."""
    token = login_token(client, "truongnhom_hcm")
    outbreak = db_session.query(Outbreak).filter(Outbreak.code == "OD-MPX-HCM-2026").first()
    resp = client.post(
        "/api/v1/spatial-temporal/analyze",
        json={"outbreak_id": str(outbreak.id), "distance_threshold_m": 100.0, "persist_candidates": False},
        headers=_auth(token),
    )
    assert resp.status_code == 200
    candidates = resp.json()["candidates"]
    uncertain = [c for c in candidates if c["target_person_code"] == "NG-0022"]
    assert len(uncertain) >= 1
    assert all(c["candidate_status"] == "uncertain" for c in uncertain)
    assert all(len(c["missing_information"]) >= 1 for c in uncertain)


def test_recalculation_after_new_qualifying_exposure(client, db_session):
    """TC-07: Verifying a newer qualifying exposure resets the 21-day monitoring deadline."""
    token = login_token(client, "truongnhom_hcm")
    p14 = db_session.query(Person).filter(Person.person_code == "NG-0014").first()
    c1 = db_session.query(Case).filter(Case.case_code == "MPX-0001").first()
    fu = db_session.query(ContactFollowup).filter(ContactFollowup.person_id == p14.id).first()
    old_end = fu.monitoring_end_at

    new_exp_time = datetime(2026, 11, 28, 14, 0, 0, tzinfo=VN_TZ)
    create_resp = client.post(
        "/api/v1/exposures",
        json={
            "outbreak_id": str(c1.outbreak_id),
            "source_person_id": str(c1.person_id),
            "source_case_id": str(c1.id),
            "target_person_id": str(p14.id),
            "exposure_type": "direct_physical",
            "exposure_start_at": (new_exp_time - timedelta(hours=1)).isoformat(),
            "exposure_end_at": new_exp_time.isoformat(),
            "verification_status": "verified",
        },
        headers=_auth(token),
    )
    assert create_resp.status_code == 201, create_resp.text

    db_session.refresh(fu)
    expected_end = vn_end_of_day_after(new_exp_time, 21)
    assert fu.monitoring_end_at > old_end
    assert abs((fu.monitoring_end_at.replace(tzinfo=None) - expected_end.replace(tzinfo=None)).total_seconds()) < 2


def test_rule_version_draft_vs_approved_and_history(client, db_session):
    """TC-08: Draft rules cannot be activated operationally until approved; historical rule versions are preserved."""
    token = login_token(client, "truongnhom_hcm")
    mpox = db_session.query(Disease).filter(Disease.code == "mpox").first()
    draft_rule = db_session.query(DiseaseRuleVersion).filter(DiseaseRuleVersion.version_code == "mpox-v1.0-draft").first()
    old_case = db_session.query(Case).filter(Case.case_code == "MPX-0001").first()
    old_rule_id = old_case.rule_version_id

    # Attempt to create outbreak with draft rule -> MUST fail 400
    bad_ob = client.post(
        "/api/v1/outbreaks",
        json={
            "code": "OD-TEST-DRAFT",
            "name": "Ổ dịch thử nghiệm quy tắc nháp",
            "disease_id": str(mpox.id),
            "active_rule_version_id": str(draft_rule.id),
            "start_date": "2026-11-20T09:00:00+07:00",
        },
        headers=_auth(token),
    )
    assert bad_ob.status_code == 400

    # Approve the draft rule, then activate outbreak
    app_resp = client.post(
        f"/api/v1/rules/{draft_rule.id}/approve",
        json={"approval_notes": "Phê duyệt kiểm thử", "retire_previous": False},
        headers=_auth(token),
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "approved"

    ok_ob = client.post(
        "/api/v1/outbreaks",
        json={
            "code": "OD-TEST-APPROVED",
            "name": "Ổ dịch sau phê duyệt",
            "disease_id": str(mpox.id),
            "active_rule_version_id": str(draft_rule.id),
            "start_date": "2026-11-20T09:00:00+07:00",
        },
        headers=_auth(token),
    )
    assert ok_ob.status_code == 201
    # Old case keeps historical rule_version_id
    db_session.refresh(old_case)
    assert old_case.rule_version_id == old_rule_id


def test_timezone_asia_ho_chi_minh(client, db_session):
    """TC-09: Timestamps are stored timezone-aware and formatted in Asia/Ho_Chi_Minh (+07:00)."""
    token = login_token(client, "dieutravien_hcm")
    cases = client.get("/api/v1/cases", headers=_auth(token)).json()
    assert cases[0]["symptom_onset_at"].endswith("+07:00")
    dt_utc_midnight = datetime(2026, 11, 20, 18, 0, 0)  # 01:00 next day in VN (+07:00)
    formatted = format_vn_iso(dt_utc_midnight)
    assert formatted.startswith("2026-11-21T01:00:00+07:00")


def test_unauthorized_cross_org_record_access(client, db_session):
    """TC-10: Investigator in HCMC cannot access Hanoi organization's case record."""
    token_hcm = login_token(client, "dieutravien_hcm")
    hn_case = db_session.query(Case).filter(Case.case_code == "MPX-0012").first()

    resp = client.get(f"/api/v1/cases/{hn_case.id}", headers=_auth(token_hcm))
    assert resp.status_code == 403

    # Viewer cannot read PII either
    token_viewer = login_token(client, "giam_sat_hcm")
    resp_viewer = client.get("/api/v1/persons", headers=_auth(token_viewer))
    assert resp_viewer.status_code == 403


def test_unauthorized_map_data_access(client, db_session):
    """TC-11: Viewer or cross-org user is denied detailed map workspace access."""
    token_viewer = login_token(client, "giam_sat_hcm")
    resp_v = client.get("/api/v1/gis/workspace", headers=_auth(token_viewer))
    assert resp_v.status_code == 403

    token_hn = login_token(client, "dieutravien_hn")
    hcm_case = db_session.query(Case).filter(Case.case_code == "MPX-0001").first()
    resp_cross = client.get(
        f"/api/v1/gis/workspace?organization_id={hcm_case.organization_id}",
        headers=_auth(token_hn),
    )
    assert resp_cross.status_code == 403


def test_unauthorized_export_attempts(client, db_session):
    """TC-12: Viewer attempting linelist export is blocked (403) and logged."""
    token_viewer = login_token(client, "giam_sat_hcm")
    resp = client.get("/api/v1/reports/export?scope=linelist", headers=_auth(token_viewer))
    assert resp.status_code == 403

    # Summary export IS allowed for viewer (de-identified aggregate)
    resp_ok = client.get("/api/v1/reports/export?scope=summary", headers=_auth(token_viewer))
    assert resp_ok.status_code == 200


def test_audit_logging_on_actions_and_denials(client, db_session):
    """TC-13: Security denials and clinical updates are persisted in audit_logs."""
    token_viewer = login_token(client, "giam_sat_hcm")
    client.get("/api/v1/reports/export?scope=linelist", headers=_auth(token_viewer))
    client.get("/api/v1/gis/workspace", headers=_auth(token_viewer))

    token_admin = login_token(client, "admin")
    logs = client.get("/api/v1/audit-logs?limit=50", headers=_auth(token_admin)).json()
    actions = {l["action"] for l in logs}
    assert "EXPORT_DENIED" in actions
    assert "MAP_ACCESS_DENIED" in actions
    assert "LOGIN_SUCCESS" in actions


def test_alembic_migration_and_docker_compose_files(tmp_path):
    """TC-14: Alembic clean upgrade/downgrade succeeds and Coolify Docker Compose files exist."""
    db_file = tmp_path / "migration_test.db"
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")

    import os
    old_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{db_file}"
    try:
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
    finally:
        if old_url is not None:
            os.environ["DATABASE_URL"] = old_url

    root = Path(__file__).resolve().parents[2]
    assert (root / "docker-compose.yml").exists()
    assert (root / "backend" / "Dockerfile").exists()
    assert (root / "frontend" / "Dockerfile").exists()


def test_validation_and_integrity_constraints(client, db_session):
    """TC-15: Enforce self-exposure guard, time ordering, coordinate bounds, and double-conversion guard."""
    token = login_token(client, "truongnhom_hcm")
    c1 = db_session.query(Case).filter(Case.case_code == "MPX-0001").first()
    loc = db_session.query(Location).first()

    # 1. Self-exposure must be rejected (422)
    self_exp = client.post(
        "/api/v1/exposures",
        json={
            "outbreak_id": str(c1.outbreak_id),
            "source_person_id": str(c1.person_id),
            "target_person_id": str(c1.person_id),
            "exposure_type": "direct_physical",
        },
        headers=_auth(token),
    )
    assert self_exp.status_code == 422

    # 2. Departed before arrived must be rejected (422)
    bad_visit = client.post(
        "/api/v1/location-visits",
        json={
            "person_id": str(c1.person_id),
            "location_id": str(loc.id),
            "arrived_at": "2026-11-20T12:00:00+07:00",
            "departed_at": "2026-11-20T10:00:00+07:00",
        },
        headers=_auth(token),
    )
    assert bad_visit.status_code == 422

    # 3. Invalid coordinates must be rejected (422)
    bad_loc = client.post(
        "/api/v1/locations",
        json={"name": "Tọa độ sai", "location_type": "venue", "latitude": 120.0, "longitude": 106.7},
        headers=_auth(token),
    )
    assert bad_loc.status_code == 422

    # 4. Double conversion of already-converted followup must be rejected (400)
    converted_fu = db_session.query(ContactFollowup).filter(ContactFollowup.monitoring_status == "converted_to_case").first()
    dup_conv = client.post(
        f"/api/v1/followups/{converted_fu.id}/convert-to-case",
        json={"classification": "suspected"},
        headers=_auth(token),
    )
    assert dup_conv.status_code == 400
