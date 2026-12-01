import uuid
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.timezone import ensure_utc, format_vn_iso, now_utc
from app.models.entities import (
    Alert,
    Case,
    ContactFollowup,
    DailyMonitoring,
    Exposure,
    Location,
    Outbreak,
    Person,
    Task,
    TransmissionHypothesis,
)
from app.modules.auth.deps import CurrentUser, assert_org_access, get_current_user, require_permission
from app.modules.tracing.service import sync_followup_for_verified_exposure
from app.schemas.common import (
    ConvertToCaseRequest,
    DailyMonitoringCreate,
    ExposureCreate,
    ExposureReviewRequest,
    FollowupOverrideRequest,
)

router = APIRouter(tags=["Phơi nhiễm & Theo dõi Tiếp xúc"])


def _person_label(db: Session, person_id: uuid.UUID | None, include_pii: bool) -> str | None:
    if not person_id:
        return None
    person = db.query(Person).filter(Person.id == person_id).first()
    if not person:
        return None
    if include_pii and person.identity:
        return f"{person.identity.full_name} ({person.person_code})"
    return f"{person.anonymous_code} ({person.person_code})"


def _serialize_exposure(db: Session, exp: Exposure, include_pii: bool) -> dict:
    loc = db.query(Location).filter(Location.id == exp.location_id).first() if exp.location_id else None
    return {
        "id": str(exp.id),
        "outbreak_id": str(exp.outbreak_id),
        "disease_id": str(exp.disease_id),
        "source_person_id": str(exp.source_person_id) if exp.source_person_id else None,
        "source_label": _person_label(db, exp.source_person_id, include_pii),
        "source_case_id": str(exp.source_case_id) if exp.source_case_id else None,
        "target_person_id": str(exp.target_person_id),
        "target_label": _person_label(db, exp.target_person_id, include_pii),
        "location_id": str(exp.location_id) if exp.location_id else None,
        "location_name": loc.name if loc else None,
        "event_id": str(exp.event_id) if exp.event_id else None,
        "exposure_type": exp.exposure_type,
        "directionality": exp.directionality,
        "exposure_start_at": format_vn_iso(exp.exposure_start_at),
        "exposure_end_at": format_vn_iso(exp.exposure_end_at),
        "time_precision": exp.time_precision,
        "coordinate_accuracy": exp.coordinate_accuracy,
        "verification_status": exp.verification_status,
        "confidence_level": exp.confidence_level,
        "evidence_summary": exp.evidence_summary,
        "rejection_reason": exp.rejection_reason,
        "is_spatial_candidate": exp.is_spatial_candidate,
        "rule_version_id": str(exp.rule_version_id),
        "reviewed_by": str(exp.reviewed_by) if exp.reviewed_by else None,
        "reviewed_at": format_vn_iso(exp.reviewed_at),
        "provenance": exp.provenance,
    }


@router.get("/exposures")
def list_exposures(
    outbreak_id: uuid.UUID | None = None,
    person_id: uuid.UUID | None = None,
    verification_status: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "exposure:read", entity_type="exposure")
    include_pii = current.has_permission("pii:read")
    q = (
        db.query(Exposure)
        .join(Person, Person.id == Exposure.target_person_id)
        .filter(Person.organization_id.in_(current.accessible_org_ids))
    )
    if outbreak_id:
        q = q.filter(Exposure.outbreak_id == outbreak_id)
    if person_id:
        q = q.filter((Exposure.target_person_id == person_id) | (Exposure.source_person_id == person_id))
    if verification_status:
        q = q.filter(Exposure.verification_status == verification_status)

    items = q.order_by(Exposure.created_at.desc()).all()
    return [_serialize_exposure(db, e, include_pii) for e in items]


@router.post("/exposures", status_code=status.HTTP_201_CREATED)
def create_exposure(
    payload: ExposureCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "exposure:write", entity_type="exposure", request=request)
    outbreak = db.query(Outbreak).filter(Outbreak.id == payload.outbreak_id).first()
    if not outbreak:
        raise HTTPException(status_code=404, detail="Không tìm thấy ổ dịch.")
    assert_org_access(db, current, outbreak.organization_id, entity_type="outbreak", entity_id=str(outbreak.id), request=request)

    target = db.query(Person).filter(Person.id == payload.target_person_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy người tiếp xúc mục tiêu.")
    assert_org_access(db, current, target.organization_id, entity_type="person", entity_id=str(target.id), request=request)
    if payload.verification_status == "verified":
        require_permission(db, current, "exposure:verify", entity_type="exposure", request=request)

    exp = Exposure(
        id=uuid.uuid4(),
        outbreak_id=outbreak.id,
        disease_id=outbreak.disease_id,
        source_person_id=payload.source_person_id,
        source_case_id=payload.source_case_id,
        target_person_id=payload.target_person_id,
        location_id=payload.location_id,
        event_id=payload.event_id,
        exposure_type=payload.exposure_type,
        directionality=payload.directionality,
        exposure_start_at=ensure_utc(payload.exposure_start_at),
        exposure_end_at=ensure_utc(payload.exposure_end_at),
        time_precision=payload.time_precision,
        coordinate_accuracy=payload.coordinate_accuracy,
        verification_status=payload.verification_status,
        confidence_level=payload.confidence_level,
        evidence_summary=payload.evidence_summary,
        is_spatial_candidate=False,
        rule_version_id=outbreak.active_rule_version_id,
        reviewed_by=current.user.id if payload.verification_status == "verified" else None,
        reviewed_at=now_utc() if payload.verification_status == "verified" else None,
        provenance=payload.provenance,
        created_at=now_utc(),
    )
    db.add(exp)
    db.flush()

    followup = sync_followup_for_verified_exposure(
        db, exp, actor_user_id=current.user.id, actor_username=current.user.username
    )
    record_audit_log(
        db,
        action="EXPOSURE_CREATED",
        entity_type="exposure",
        entity_id=exp.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=outbreak.organization_id,
        after_state={"verification_status": exp.verification_status, "target_person_id": str(exp.target_person_id)},
    )
    db.commit()
    db.refresh(exp)
    res = _serialize_exposure(db, exp, current.has_permission("pii:read"))
    res["followup_id"] = str(followup.id) if followup else None
    return res


@router.post("/exposures/{exposure_id}/review")
def review_exposure(
    exposure_id: uuid.UUID,
    payload: ExposureReviewRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "exposure:verify", entity_type="exposure", entity_id=str(exposure_id), request=request)
    exp = db.query(Exposure).filter(Exposure.id == exposure_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi phơi nhiễm.")
    target = db.query(Person).filter(Person.id == exp.target_person_id).first()
    if target:
        assert_org_access(db, current, target.organization_id, entity_type="exposure", entity_id=str(exp.id), request=request)

    if payload.decision not in {"verified", "rejected", "uncertain"}:
        raise HTTPException(status_code=400, detail="Quyết định thẩm định không hợp lệ.")
    if payload.decision == "rejected" and not payload.reason:
        raise HTTPException(status_code=400, detail="Bắt buộc nhập lý do khi từ chối ứng viên phơi nhiễm.")

    before = {"verification_status": exp.verification_status}
    exp.verification_status = payload.decision
    if payload.exposure_type:
        exp.exposure_type = payload.exposure_type
    if payload.decision == "rejected":
        exp.rejection_reason = payload.reason
    exp.reviewed_by = current.user.id
    exp.reviewed_at = now_utc()

    followup = None
    if payload.decision == "verified":
        followup = sync_followup_for_verified_exposure(
            db, exp, actor_user_id=current.user.id, actor_username=current.user.username
        )

    record_audit_log(
        db,
        action="EXPOSURE_REVIEWED",
        entity_type="exposure",
        entity_id=exp.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=target.organization_id if target else current.organization_id,
        before_state=before,
        after_state={"verification_status": exp.verification_status},
        reason=payload.reason,
    )
    db.commit()
    db.refresh(exp)
    res = _serialize_exposure(db, exp, current.has_permission("pii:read"))
    res["followup_id"] = str(followup.id) if followup else None
    return res


@router.get("/transmission-hypotheses")
def list_transmission_hypotheses(
    outbreak_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "exposure:read", entity_type="transmission_hypothesis")
    q = db.query(TransmissionHypothesis).join(Outbreak, Outbreak.id == TransmissionHypothesis.outbreak_id).filter(
        Outbreak.organization_id.in_(current.accessible_org_ids)
    )
    if outbreak_id:
        q = q.filter(TransmissionHypothesis.outbreak_id == outbreak_id)
    rows = q.order_by(TransmissionHypothesis.created_at.desc()).all()
    return [
        {
            "id": str(h.id),
            "outbreak_id": str(h.outbreak_id),
            "source_case_id": str(h.source_case_id) if h.source_case_id else None,
            "target_case_id": str(h.target_case_id),
            "exposure_id": str(h.exposure_id) if h.exposure_id else None,
            "hypothesis_status": h.hypothesis_status,
            "rationale": h.rationale,
            "evidence": h.evidence,
            "rule_version_id": str(h.rule_version_id),
        }
        for h in rows
    ]


@router.get("/followups")
def list_followups(
    outbreak_id: uuid.UUID | None = None,
    monitoring_status: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "followup:read", entity_type="contact_followup")
    include_pii = current.has_permission("pii:read")
    q = db.query(ContactFollowup).filter(ContactFollowup.organization_id.in_(current.accessible_org_ids))
    if outbreak_id:
        q = q.filter(ContactFollowup.outbreak_id == outbreak_id)
    if monitoring_status:
        q = q.filter(ContactFollowup.monitoring_status == monitoring_status)
    rows = q.order_by(ContactFollowup.monitoring_end_at.asc()).all()
    result = []
    for f in rows:
        person = db.query(Person).filter(Person.id == f.person_id).first()
        logs = (
            db.query(DailyMonitoring)
            .filter(DailyMonitoring.followup_id == f.id)
            .order_by(DailyMonitoring.monitoring_date.desc())
            .all()
        )
        effective_end = f.override_end_at or f.monitoring_end_at
        result.append(
            {
                "id": str(f.id),
                "person_id": str(f.person_id),
                "person_code": person.person_code if person else None,
                "anonymous_code": person.anonymous_code if person else None,
                "display_name": (
                    person.identity.full_name
                    if (include_pii and person and person.identity)
                    else (person.anonymous_code if person else None)
                ),
                "outbreak_id": str(f.outbreak_id),
                "disease_id": str(f.disease_id),
                "organization_id": str(f.organization_id),
                "monitoring_status": f.monitoring_status,
                "last_exposure_at": format_vn_iso(f.last_exposure_at),
                "monitoring_start_at": format_vn_iso(f.monitoring_start_at),
                "monitoring_end_at": format_vn_iso(effective_end),
                "override_end_at": format_vn_iso(f.override_end_at),
                "override_reason": f.override_reason,
                "escalation_flag": f.escalation_flag,
                "preventive_review_status": f.preventive_review_status,
                "rule_version_id": str(f.rule_version_id),
                "daily_logs_count": len(logs),
                "latest_log": {
                    "monitoring_date": logs[0].monitoring_date.isoformat(),
                    "has_symptoms": logs[0].has_symptoms,
                    "temperature_c": logs[0].temperature_c,
                    "symptoms_list": logs[0].symptoms_list,
                }
                if logs
                else None,
            }
        )
    return result


@router.post("/followups/{followup_id}/daily-monitoring", status_code=status.HTTP_201_CREATED)
def add_daily_monitoring(
    followup_id: uuid.UUID,
    payload: DailyMonitoringCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "followup:write", entity_type="daily_monitoring", request=request)
    f = db.query(ContactFollowup).filter(ContactFollowup.id == followup_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ theo dõi tiếp xúc.")
    assert_org_access(db, current, f.organization_id, entity_type="contact_followup", entity_id=str(f.id), request=request)
    if f.monitoring_status == "converted_to_case":
        raise HTTPException(status_code=400, detail="Hồ sơ theo dõi này đã được chuyển đổi thành ca bệnh trước đó.")

    is_febrile = payload.temperature_c is not None and payload.temperature_c >= 38.5
    has_sym = payload.has_symptoms or is_febrile or len(payload.symptoms_list) > 0

    log = DailyMonitoring(
        id=uuid.uuid4(),
        followup_id=f.id,
        monitoring_date=payload.monitoring_date,
        contacted_successfully=payload.contacted_successfully,
        method=payload.method,
        has_symptoms=has_sym,
        temperature_c=payload.temperature_c,
        symptoms_list=payload.symptoms_list,
        notes=payload.notes,
        recorded_by=current.user.id,
        recorded_at=now_utc(),
    )
    db.add(log)

    if has_sym:
        f.escalation_flag = True
        alert = Alert(
            id=uuid.uuid4(),
            outbreak_id=f.outbreak_id,
            organization_id=f.organization_id,
            alert_type="symptom_escalation",
            severity="critical",
            title="Cảnh báo người tiếp xúc xuất hiện triệu chứng nghi ngờ",
            message=f"Người tiếp xúc (hồ sơ theo dõi {f.id}) có triệu chứng trong kỳ theo dõi 21 ngày.",
            related_entity_type="contact_followup",
            related_entity_id=str(f.id),
            created_at=now_utc(),
        )
        task = Task(
            id=uuid.uuid4(),
            outbreak_id=f.outbreak_id,
            organization_id=f.organization_id,
            related_person_id=f.person_id,
            title="Đánh giá ca nghi ngờ từ người tiếp xúc có triệu chứng",
            description="Thực hiện khám sàng lọc, lấy mẫu PCR và xem xét chuyển đổi sang ca bệnh nghi ngờ.",
            task_type="suspect_case_assessment",
            priority="urgent",
            status="open",
            due_at=now_utc() + timedelta(hours=12),
            created_at=now_utc(),
        )
        db.add(alert)
        db.add(task)

    record_audit_log(
        db,
        action="DAILY_MONITORING_LOGGED",
        entity_type="contact_followup",
        entity_id=f.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=f.organization_id,
        after_state={"date": payload.monitoring_date.isoformat(), "has_symptoms": has_sym},
    )
    db.commit()
    return {"id": str(log.id), "escalation_flag": f.escalation_flag}


@router.post("/followups/{followup_id}/override")
def override_followup_deadline(
    followup_id: uuid.UUID,
    payload: FollowupOverrideRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "rule:approve", entity_type="contact_followup", entity_id=str(followup_id), request=request)
    f = db.query(ContactFollowup).filter(ContactFollowup.id == followup_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ theo dõi.")
    assert_org_access(db, current, f.organization_id, entity_type="contact_followup", entity_id=str(f.id), request=request)

    before = {"monitoring_end_at": format_vn_iso(f.override_end_at or f.monitoring_end_at)}
    f.override_end_at = ensure_utc(payload.override_end_at)
    f.override_reason = payload.reason
    f.updated_at = now_utc()

    record_audit_log(
        db,
        action="FOLLOWUP_OVERRIDDEN",
        entity_type="contact_followup",
        entity_id=f.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=f.organization_id,
        before_state=before,
        after_state={"override_end_at": format_vn_iso(f.override_end_at)},
        reason=payload.reason,
    )
    db.commit()
    return {"id": str(f.id), "monitoring_end_at": format_vn_iso(f.override_end_at)}


@router.post("/followups/{followup_id}/convert-to-case", status_code=status.HTTP_201_CREATED)
def convert_followup_to_case(
    followup_id: uuid.UUID,
    payload: ConvertToCaseRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:write", entity_type="contact_followup", entity_id=str(followup_id), request=request)
    f = db.query(ContactFollowup).filter(ContactFollowup.id == followup_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ theo dõi tiếp xúc.")
    assert_org_access(db, current, f.organization_id, entity_type="contact_followup", entity_id=str(f.id), request=request)
    if f.monitoring_status == "converted_to_case":
        raise HTTPException(status_code=400, detail="Hồ sơ theo dõi này đã được chuyển đổi thành ca bệnh trước đó.")

    person = db.query(Person).filter(Person.id == f.person_id).first()
    outbreak = db.query(Outbreak).filter(Outbreak.id == f.outbreak_id).first()
    rule = outbreak.active_rule_version

    onset_utc = ensure_utc(payload.symptom_onset_at) or now_utc()
    inf_start = onset_utc - timedelta(days=rule.infectious_onset_offset_days)
    inf_end = onset_utc + timedelta(days=21)
    count = db.query(Case).count() + 1

    new_case = Case(
        id=uuid.uuid4(),
        case_code=f"MPX-{count:04d}",
        person_id=f.person_id,
        outbreak_id=f.outbreak_id,
        disease_id=f.disease_id,
        organization_id=f.organization_id,
        administrative_area_id=person.administrative_area_id if person else None,
        classification=payload.classification,
        classification_history=[
            {
                "classification": payload.classification,
                "changed_at": format_vn_iso(now_utc()),
                "changed_by": current.user.username,
                "rule_version_id": str(rule.id),
                "reason": payload.notes or "Chuyển đổi từ người tiếp xúc đang theo dõi",
            }
        ],
        symptom_onset_at=onset_utc,
        symptom_onset_precision=payload.symptom_onset_precision,
        reported_at=now_utc(),
        infectious_start_at=inf_start,
        infectious_end_at=inf_end,
        converted_from_followup_id=f.id,
        rule_version_id=rule.id,
        verification_status="verified" if payload.classification == "confirmed" else "pending_review",
        provenance="contact_conversion",
        created_at=now_utc(),
    )
    f.monitoring_status = "converted_to_case"
    f.updated_at = now_utc()
    db.add(new_case)

    record_audit_log(
        db,
        action="CONTACT_CONVERTED_TO_CASE",
        entity_type="case",
        entity_id=new_case.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=f.organization_id,
        before_state={"followup_id": str(f.id), "monitoring_status": "active"},
        after_state={"case_id": str(new_case.id), "case_code": new_case.case_code, "person_id": str(f.person_id)},
        reason=payload.notes or "Chuyển đổi người tiếp xúc thành ca bệnh (bảo toàn toàn bộ quan hệ trước đó)",
    )
    db.commit()
    return {
        "case_id": str(new_case.id),
        "case_code": new_case.case_code,
        "person_id": str(new_case.person_id),
        "followup_status": f.monitoring_status,
    }
