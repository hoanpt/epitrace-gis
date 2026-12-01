import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.timezone import ensure_utc, format_vn_iso, now_utc
from app.models.entities import Disease, DiseaseRuleVersion, Outbreak
from app.modules.auth.deps import CurrentUser, assert_org_access, get_current_user, require_permission
from app.schemas.common import DiseaseRuleCreate, OutbreakCreate, RuleApproveRequest

router = APIRouter(tags=["Bệnh, Quy tắc & Ổ dịch"])


def _serialize_rule(rule: DiseaseRuleVersion) -> dict:
    return {
        "id": str(rule.id),
        "disease_id": str(rule.disease_id),
        "disease_code": rule.disease.code if rule.disease else None,
        "disease_name_vi": rule.disease.name_vi if rule.disease else None,
        "version_code": rule.version_code,
        "status": rule.status,
        "source_references": rule.source_references,
        "case_definitions": rule.case_definitions,
        "source_investigation_window_days": rule.source_investigation_window_days,
        "incubation_min_days": rule.incubation_min_days,
        "incubation_max_days": rule.incubation_max_days,
        "infectious_onset_offset_days": rule.infectious_onset_offset_days,
        "infectious_end_criteria": rule.infectious_end_criteria,
        "exposure_criteria": rule.exposure_criteria,
        "environmental_persistence_hours": rule.environmental_persistence_hours,
        "followup_duration_days": rule.followup_duration_days,
        "followup_frequency_hours": rule.followup_frequency_hours,
        "escalation_criteria": rule.escalation_criteria,
        "preventive_review_rules": rule.preventive_review_rules,
        "outbreak_closure_days": rule.outbreak_closure_days,
        "approved_by": str(rule.approved_by) if rule.approved_by else None,
        "approved_at": format_vn_iso(rule.approved_at),
        "approval_notes": rule.approval_notes,
        "created_at": format_vn_iso(rule.created_at),
    }


@router.get("/diseases")
def list_diseases(current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    diseases = db.query(Disease).filter(Disease.is_active.is_(True)).order_by(Disease.name_vi).all()
    return [
        {
            "id": str(d.id),
            "code": d.code,
            "name_vi": d.name_vi,
            "name_en": d.name_en,
            "icd_code": d.icd_code,
            "description": d.description,
        }
        for d in diseases
    ]


@router.get("/rules")
def list_rules(
    disease_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(DiseaseRuleVersion)
    if disease_id:
        q = q.filter(DiseaseRuleVersion.disease_id == disease_id)
    if status_filter:
        q = q.filter(DiseaseRuleVersion.status == status_filter)
    rules = q.order_by(DiseaseRuleVersion.created_at.desc()).all()
    return [_serialize_rule(r) for r in rules]


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_draft_rule(
    payload: DiseaseRuleCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "rule:manage", entity_type="disease_rule_version", request=request)
    disease = db.query(Disease).filter(Disease.id == payload.disease_id).first()
    if not disease:
        raise HTTPException(status_code=404, detail="Không tìm thấy danh mục bệnh.")

    rule = DiseaseRuleVersion(
        id=uuid.uuid4(),
        disease_id=payload.disease_id,
        version_code=payload.version_code,
        status="draft",  # Always starts as draft; cannot activate operationally until approved
        source_references=payload.source_references,
        case_definitions=payload.case_definitions,
        source_investigation_window_days=payload.source_investigation_window_days,
        incubation_min_days=payload.incubation_min_days,
        incubation_max_days=payload.incubation_max_days,
        infectious_onset_offset_days=payload.infectious_onset_offset_days,
        infectious_end_criteria=payload.infectious_end_criteria,
        exposure_criteria=payload.exposure_criteria,
        environmental_persistence_hours=payload.environmental_persistence_hours,
        followup_duration_days=payload.followup_duration_days,
        followup_frequency_hours=payload.followup_frequency_hours,
        escalation_criteria=payload.escalation_criteria,
        preventive_review_rules=payload.preventive_review_rules,
        outbreak_closure_days=payload.outbreak_closure_days,
        created_by=current.user.id,
        created_at=now_utc(),
    )
    db.add(rule)
    record_audit_log(
        db,
        action="RULE_DRAFT_CREATED",
        entity_type="disease_rule_version",
        entity_id=rule.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=current.organization_id,
        after_state={"version_code": rule.version_code, "status": "draft"},
    )
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.post("/rules/{rule_id}/approve")
def approve_rule(
    rule_id: uuid.UUID,
    payload: RuleApproveRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(
        db,
        current,
        "rule:approve",
        entity_type="disease_rule_version",
        entity_id=str(rule_id),
        audit_action="RULE_APPROVAL_DENIED",
        request=request,
    )
    rule = db.query(DiseaseRuleVersion).filter(DiseaseRuleVersion.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên bản quy tắc.")

    before_status = rule.status
    if payload.retire_previous:
        prev_approved = (
            db.query(DiseaseRuleVersion)
            .filter(
                DiseaseRuleVersion.disease_id == rule.disease_id,
                DiseaseRuleVersion.status == "approved",
                DiseaseRuleVersion.id != rule.id,
            )
            .all()
        )
        for prev in prev_approved:
            prev.status = "retired"

    rule.status = "approved"
    rule.approved_by = current.user.id
    rule.approved_at = now_utc()
    rule.approval_notes = payload.approval_notes

    if payload.assign_outbreak_id:
        outbreak = db.query(Outbreak).filter(Outbreak.id == payload.assign_outbreak_id).first()
        if not outbreak:
            raise HTTPException(status_code=404, detail="Không tìm thấy ổ dịch để gán quy tắc.")
        assert_org_access(db, current, outbreak.organization_id, entity_type="outbreak", entity_id=str(outbreak.id))
        outbreak.active_rule_version_id = rule.id

    record_audit_log(
        db,
        action="RULE_APPROVED",
        entity_type="disease_rule_version",
        entity_id=rule.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=current.organization_id,
        before_state={"status": before_status},
        after_state={"status": "approved", "version_code": rule.version_code},
        reason=payload.approval_notes,
    )
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.get("/outbreaks")
def list_outbreaks(
    disease_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Outbreak).filter(Outbreak.organization_id.in_(current.accessible_org_ids))
    if disease_id:
        q = q.filter(Outbreak.disease_id == disease_id)
    outbreaks = q.order_by(Outbreak.start_date.desc()).all()
    return [
        {
            "id": str(ob.id),
            "code": ob.code,
            "name": ob.name,
            "disease_id": str(ob.disease_id),
            "disease_name_vi": ob.disease.name_vi if ob.disease else None,
            "active_rule_version_id": str(ob.active_rule_version_id),
            "active_rule_version_code": ob.active_rule_version.version_code if ob.active_rule_version else None,
            "active_rule_status": ob.active_rule_version.status if ob.active_rule_version else None,
            "organization_id": str(ob.organization_id),
            "administrative_area_id": str(ob.administrative_area_id) if ob.administrative_area_id else None,
            "status": ob.status,
            "start_date": format_vn_iso(ob.start_date),
            "closed_at": format_vn_iso(ob.closed_at),
        }
        for ob in outbreaks
    ]


@router.post("/outbreaks", status_code=status.HTTP_201_CREATED)
def create_outbreak(
    payload: OutbreakCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "outbreak:write", entity_type="outbreak", request=request)
    org_id = payload.organization_id or current.organization_id
    assert_org_access(db, current, org_id, entity_type="outbreak", request=request)

    rule = db.query(DiseaseRuleVersion).filter(DiseaseRuleVersion.id == payload.active_rule_version_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên bản quy tắc bệnh.")
    if rule.status != "approved":
        raise HTTPException(
            status_code=400,
            detail="Không được phép kích hoạt ổ dịch với quy tắc ở trạng thái dự thảo (draft) hoặc đã ngừng (retired).",
        )

    outbreak = Outbreak(
        id=uuid.uuid4(),
        code=payload.code,
        name=payload.name,
        disease_id=payload.disease_id,
        active_rule_version_id=rule.id,
        organization_id=org_id,
        administrative_area_id=payload.administrative_area_id,
        status="active",
        start_date=ensure_utc(payload.start_date),
        created_at=now_utc(),
    )
    db.add(outbreak)
    record_audit_log(
        db,
        action="OUTBREAK_CREATED",
        entity_type="outbreak",
        entity_id=outbreak.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=org_id,
        after_state={"code": outbreak.code, "rule_version_id": str(rule.id)},
    )
    db.commit()
    db.refresh(outbreak)
    return {
        "id": str(outbreak.id),
        "code": outbreak.code,
        "name": outbreak.name,
        "active_rule_version_id": str(outbreak.active_rule_version_id),
        "start_date": format_vn_iso(outbreak.start_date),
    }
