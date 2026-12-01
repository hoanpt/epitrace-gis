import uuid
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.security import decrypt_sensitive, encrypt_sensitive
from app.core.timezone import ensure_utc, format_vn_iso, now_utc
from app.models.entities import (
    Case,
    Investigation,
    LabResult,
    Outbreak,
    Person,
    PersonIdentity,
)
from app.modules.auth.deps import CurrentUser, assert_org_access, get_current_user, require_permission
from app.schemas.common import (
    CaseClassificationUpdate,
    CaseCreate,
    InvestigationCreate,
    LabResultCreate,
    PersonCreate,
)

router = APIRouter(tags=["Người, Ca bệnh & Điều tra"])


def _compute_age_group(birth_year: int | None) -> str | None:
    if not birth_year:
        return None
    age = 2026 - birth_year
    if age < 18:
        return "<18"
    if age < 30:
        return "18-29"
    if age < 45:
        return "30-44"
    if age < 60:
        return "45-59"
    return "60+"


def _serialize_person(person: Person, include_pii: bool) -> dict:
    identity = person.identity
    data = {
        "id": str(person.id),
        "person_code": person.person_code,
        "anonymous_code": person.anonymous_code,
        "display_name": identity.full_name if (include_pii and identity) else person.anonymous_code,
        "sex": person.sex,
        "birth_year": person.birth_year,
        "age_group": person.age_group,
        "occupation_group": person.occupation_group,
        "organization_id": str(person.organization_id),
        "administrative_area_id": str(person.administrative_area_id) if person.administrative_area_id else None,
        "duplicate_status": person.duplicate_status,
        "duplicate_candidate_of": str(person.duplicate_candidate_of) if person.duplicate_candidate_of else None,
        "provenance": person.provenance,
    }
    if include_pii and identity:
        data["pii"] = {
            "full_name": identity.full_name,
            "national_id": decrypt_sensitive(identity.national_id_encrypted),
            "phone": decrypt_sensitive(identity.phone_encrypted),
            "address_detail": identity.address_detail,
        }
    return data


def _serialize_case(c: Case, include_pii: bool) -> dict:
    person = c.person
    identity = person.identity if person else None
    return {
        "id": str(c.id),
        "case_code": c.case_code,
        "person_id": str(c.person_id),
        "person_code": person.person_code if person else None,
        "anonymous_code": person.anonymous_code if person else None,
        "person_display_name": identity.full_name if (include_pii and identity) else (person.anonymous_code if person else None),
        "outbreak_id": str(c.outbreak_id),
        "disease_id": str(c.disease_id),
        "organization_id": str(c.organization_id),
        "administrative_area_id": str(c.administrative_area_id) if c.administrative_area_id else None,
        "classification": c.classification,
        "classification_history": c.classification_history,
        "symptom_onset_at": format_vn_iso(c.symptom_onset_at),
        "symptom_onset_precision": c.symptom_onset_precision,
        "reported_at": format_vn_iso(c.reported_at),
        "infectious_start_at": format_vn_iso(c.infectious_start_at),
        "infectious_end_at": format_vn_iso(c.infectious_end_at),
        "outcome": c.outcome,
        "converted_from_followup_id": str(c.converted_from_followup_id) if c.converted_from_followup_id else None,
        "rule_version_id": str(c.rule_version_id),
        "verification_status": c.verification_status,
        "provenance": c.provenance,
        "created_at": format_vn_iso(c.created_at),
    }


@router.get("/persons")
def list_persons(
    q: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "person:read", entity_type="person")
    include_pii = current.has_permission("pii:read")
    persons = (
        db.query(Person)
        .filter(Person.organization_id.in_(current.accessible_org_ids))
        .order_by(Person.person_code)
        .all()
    )
    results = []
    for p in persons:
        item = _serialize_person(p, include_pii=include_pii)
        if q:
            needle = q.lower()
            haystack = f"{item['person_code']} {item['anonymous_code']} {item['display_name']}".lower()
            if needle not in haystack:
                continue
        results.append(item)
    return results


@router.get("/persons/duplicates")
def list_duplicate_candidates(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "person:read", entity_type="person")
    include_pii = current.has_permission("pii:read")
    dups = (
        db.query(Person)
        .filter(
            Person.organization_id.in_(current.accessible_org_ids),
            Person.duplicate_status == "suspected",
        )
        .all()
    )
    out = []
    for p in dups:
        target = db.query(Person).filter(Person.id == p.duplicate_candidate_of).first() if p.duplicate_candidate_of else None
        out.append(
            {
                "candidate": _serialize_person(p, include_pii),
                "matched_with": _serialize_person(target, include_pii) if target else None,
                "reason": "Trùng họ tên/năm sinh hoặc số điện thoại trong hệ thống — cần xác minh trước khi gộp hồ sơ.",
            }
        )
    return out


@router.post("/persons", status_code=status.HTTP_201_CREATED)
def create_person(
    payload: PersonCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "person:write", entity_type="person", request=request)
    org_id = payload.organization_id or current.organization_id
    assert_org_access(db, current, org_id, entity_type="person", request=request)

    # Check duplicate candidate by full_name + birth_year inside accessible orgs
    existing = (
        db.query(Person)
        .join(PersonIdentity, PersonIdentity.person_id == Person.id)
        .filter(
            Person.organization_id == org_id,
            PersonIdentity.full_name == payload.full_name,
            Person.birth_year == payload.birth_year,
        )
        .first()
    )
    count = db.query(Person).count() + 1
    pid = uuid.uuid4()
    person = Person(
        id=pid,
        person_code=f"NG-{count:04d}",
        anonymous_code=f"BN-ANON-{str(pid)[:6].upper()}",
        sex=payload.sex,
        birth_year=payload.birth_year,
        age_group=_compute_age_group(payload.birth_year),
        occupation_group=payload.occupation_group,
        organization_id=org_id,
        administrative_area_id=payload.administrative_area_id,
        duplicate_candidate_of=existing.id if existing else None,
        duplicate_status="suspected" if existing else "none",
        provenance=payload.provenance,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    identity = PersonIdentity(
        person_id=pid,
        full_name=payload.full_name,
        national_id_encrypted=encrypt_sensitive(payload.national_id),
        phone_encrypted=encrypt_sensitive(payload.phone),
        address_detail=payload.address_detail,
        updated_at=now_utc(),
    )
    db.add(person)
    db.add(identity)
    record_audit_log(
        db,
        action="PERSON_CREATED",
        entity_type="person",
        entity_id=person.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=org_id,
        after_state={"person_code": person.person_code, "duplicate_status": person.duplicate_status},
    )
    db.commit()
    db.refresh(person)
    return _serialize_person(person, include_pii=current.has_permission("pii:read"))


@router.get("/cases")
def list_cases(
    outbreak_id: uuid.UUID | None = None,
    disease_id: uuid.UUID | None = None,
    classification: str | None = None,
    administrative_area_id: uuid.UUID | None = None,
    q: str | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:read", entity_type="case")
    include_pii = current.has_permission("pii:read")
    query = db.query(Case).filter(Case.organization_id.in_(current.accessible_org_ids))
    if outbreak_id:
        query = query.filter(Case.outbreak_id == outbreak_id)
    if disease_id:
        query = query.filter(Case.disease_id == disease_id)
    if classification:
        query = query.filter(Case.classification == classification)
    if administrative_area_id:
        query = query.filter(Case.administrative_area_id == administrative_area_id)

    cases = query.order_by(Case.reported_at.desc()).all()
    items = []
    for c in cases:
        serialized = _serialize_case(c, include_pii=include_pii)
        if q:
            needle = q.lower()
            haystack = f"{serialized['case_code']} {serialized['person_code']} {serialized['person_display_name']}".lower()
            if needle not in haystack:
                continue
        items.append(serialized)
    return items


@router.post("/cases", status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:write", entity_type="case", request=request)
    person = db.query(Person).filter(Person.id == payload.person_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ cá nhân.")
    assert_org_access(db, current, person.organization_id, entity_type="person", entity_id=str(person.id), request=request)

    outbreak = db.query(Outbreak).filter(Outbreak.id == payload.outbreak_id).first()
    if not outbreak:
        raise HTTPException(status_code=404, detail="Không tìm thấy ổ dịch.")
    assert_org_access(db, current, outbreak.organization_id, entity_type="outbreak", entity_id=str(outbreak.id), request=request)

    existing_active = (
        db.query(Case)
        .filter(
            Case.person_id == person.id,
            Case.outbreak_id == outbreak.id,
            Case.classification != "discarded",
        )
        .first()
    )
    if existing_active:
        raise HTTPException(
            status_code=409,
            detail=f"Cá nhân này đã có hồ sơ ca bệnh ({existing_active.case_code}) trong cùng ổ dịch.",
        )

    rule = outbreak.active_rule_version
    onset_utc = ensure_utc(payload.symptom_onset_at)
    inf_start = None
    inf_end = None
    if onset_utc:
        inf_start = onset_utc - timedelta(days=rule.infectious_onset_offset_days)
        inf_end = onset_utc + timedelta(days=21)

    count = db.query(Case).count() + 1
    now_ts = now_utc()
    case = Case(
        id=uuid.uuid4(),
        case_code=f"MPX-{count:04d}",
        person_id=person.id,
        outbreak_id=outbreak.id,
        disease_id=outbreak.disease_id,
        organization_id=person.organization_id,
        administrative_area_id=payload.administrative_area_id or person.administrative_area_id,
        classification=payload.classification,
        classification_history=[
            {
                "classification": payload.classification,
                "changed_at": format_vn_iso(now_ts),
                "changed_by": current.user.username,
                "rule_version_id": str(rule.id),
                "reason": "Khởi tạo hồ sơ ca bệnh",
            }
        ],
        symptom_onset_at=onset_utc,
        symptom_onset_precision=payload.symptom_onset_precision,
        reported_at=now_ts,
        infectious_start_at=inf_start,
        infectious_end_at=inf_end,
        rule_version_id=rule.id,
        verification_status="verified" if payload.classification == "confirmed" else "pending_review",
        provenance=payload.provenance,
        created_at=now_ts,
    )
    db.add(case)
    record_audit_log(
        db,
        action="CASE_CREATED",
        entity_type="case",
        entity_id=case.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=case.organization_id,
        after_state={"case_code": case.case_code, "classification": case.classification},
    )
    db.commit()
    db.refresh(case)
    return _serialize_case(case, include_pii=current.has_permission("pii:read"))


@router.get("/cases/{case_id}")
def get_case_detail(
    case_id: uuid.UUID,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:read", entity_type="case", entity_id=str(case_id), request=request)
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Không tìm thấy ca bệnh.")
    assert_org_access(db, current, case.organization_id, entity_type="case", entity_id=str(case.id), request=request)

    include_pii = current.has_permission("pii:read")
    investigations = (
        db.query(Investigation).filter(Investigation.case_id == case.id).order_by(Investigation.created_at.desc()).all()
    )
    labs = db.query(LabResult).filter(LabResult.case_id == case.id).order_by(LabResult.collected_at.desc()).all()

    return {
        "case": _serialize_case(case, include_pii=include_pii),
        "person": _serialize_person(case.person, include_pii=include_pii),
        "investigations": [
            {
                "id": str(inv.id),
                "investigation_date": format_vn_iso(inv.investigation_date),
                "symptoms": inv.symptoms,
                "clinical_notes": inv.clinical_notes,
                "travel_history": inv.travel_history,
                "risk_exposures": inv.risk_exposures,
                "unknown_source_flag": inv.unknown_source_flag,
                "source_investigation_notes": inv.source_investigation_notes,
                "completeness_status": inv.completeness_status,
            }
            for inv in investigations
        ],
        "lab_results": [
            {
                "id": str(lab.id),
                "sample_code": lab.sample_code,
                "sample_type": lab.sample_type,
                "test_method": lab.test_method,
                "result": lab.result,
                "ct_value": lab.ct_value,
                "collected_at": format_vn_iso(lab.collected_at),
                "reported_at": format_vn_iso(lab.reported_at),
                "lab_name": lab.lab_name,
            }
            for lab in labs
        ],
    }


@router.patch("/cases/{case_id}/classification")
def update_case_classification(
    case_id: uuid.UUID,
    payload: CaseClassificationUpdate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:write", entity_type="case", entity_id=str(case_id), request=request)
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Không tìm thấy ca bệnh.")
    assert_org_access(db, current, case.organization_id, entity_type="case", entity_id=str(case.id), request=request)

    before = {"classification": case.classification}
    history = list(case.classification_history or [])
    history.append(
        {
            "classification": payload.classification,
            "changed_at": format_vn_iso(now_utc()),
            "changed_by": current.user.username,
            "rule_version_id": str(case.rule_version_id),
            "reason": payload.reason,
        }
    )
    case.classification = payload.classification
    case.classification_history = history
    case.reviewed_by = current.user.id
    case.reviewed_at = now_utc()
    case.verification_status = "verified"

    record_audit_log(
        db,
        action="CASE_CLASSIFICATION_UPDATED",
        entity_type="case",
        entity_id=case.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=case.organization_id,
        before_state=before,
        after_state={"classification": payload.classification},
        reason=payload.reason,
    )
    db.commit()
    db.refresh(case)
    return _serialize_case(case, include_pii=current.has_permission("pii:read"))


@router.post("/cases/{case_id}/investigations", status_code=status.HTTP_201_CREATED)
def add_investigation(
    case_id: uuid.UUID,
    payload: InvestigationCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:write", entity_type="investigation", request=request)
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Không tìm thấy ca bệnh.")
    assert_org_access(db, current, case.organization_id, entity_type="case", entity_id=str(case.id), request=request)

    inv = Investigation(
        id=uuid.uuid4(),
        case_id=case.id,
        investigator_id=current.user.id,
        investigation_date=now_utc(),
        symptoms=payload.symptoms,
        clinical_notes=payload.clinical_notes,
        travel_history=payload.travel_history,
        risk_exposures=payload.risk_exposures,
        unknown_source_flag=payload.unknown_source_flag,
        source_investigation_notes=payload.source_investigation_notes,
        completeness_status=payload.completeness_status,
        rule_version_id=case.rule_version_id,
        created_at=now_utc(),
    )
    db.add(inv)
    record_audit_log(
        db,
        action="INVESTIGATION_SAVED",
        entity_type="investigation",
        entity_id=inv.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=case.organization_id,
        after_state={"case_id": str(case.id), "unknown_source_flag": payload.unknown_source_flag},
    )
    db.commit()
    return {"id": str(inv.id), "case_id": str(case.id), "completeness_status": inv.completeness_status}


@router.post("/cases/{case_id}/lab-results", status_code=status.HTTP_201_CREATED)
def add_lab_result(
    case_id: uuid.UUID,
    payload: LabResultCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "lab:write", entity_type="lab_result", request=request)
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Không tìm thấy ca bệnh.")
    assert_org_access(db, current, case.organization_id, entity_type="case", entity_id=str(case.id), request=request)

    lab = LabResult(
        id=uuid.uuid4(),
        case_id=case.id,
        sample_code=payload.sample_code,
        sample_type=payload.sample_type,
        test_method=payload.test_method,
        result=payload.result,
        ct_value=payload.ct_value,
        collected_at=ensure_utc(payload.collected_at),
        reported_at=ensure_utc(payload.reported_at) or now_utc(),
        lab_name=payload.lab_name,
        verified_by=current.user.id,
        created_at=now_utc(),
    )
    db.add(lab)
    record_audit_log(
        db,
        action="LAB_RESULT_ADDED",
        entity_type="lab_result",
        entity_id=lab.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=case.organization_id,
        after_state={"sample_code": lab.sample_code, "result": lab.result},
    )
    db.commit()
    return {"id": str(lab.id), "sample_code": lab.sample_code, "result": lab.result}
