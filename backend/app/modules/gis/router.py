import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.timezone import ensure_utc, format_vn_iso, now_utc
from app.models.entities import (
    AdministrativeArea,
    Case,
    ContactFollowup,
    Event,
    EventParticipant,
    Exposure,
    Location,
    LocationVisit,
    Person,
)
from app.modules.auth.deps import CurrentUser, assert_org_access, get_current_user, require_permission
from app.schemas.common import EventCreate, EventParticipantAdd, LocationCreate, LocationVisitCreate

router = APIRouter(tags=["GIS, Địa điểm & Lịch sử di chuyển"])


@router.get("/locations")
def list_locations(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:read", entity_type="location", audit_action="MAP_ACCESS_DENIED")
    locs = (
        db.query(Location)
        .filter(Location.organization_id.in_(current.accessible_org_ids))
        .order_by(Location.location_code)
        .all()
    )
    can_view_pii = current.has_permission("pii:read")
    return [
        {
            "id": str(loc.id),
            "location_code": loc.location_code,
            "name": loc.name if (not loc.is_confidential_address or can_view_pii) else f"Địa điểm hạn chế ({loc.location_code})",
            "location_type": loc.location_type,
            "sublocation_label": loc.sublocation_label,
            "address_text": loc.address_text if (not loc.is_confidential_address or can_view_pii) else "Đã ẩn địa chỉ chi tiết",
            "is_confidential_address": loc.is_confidential_address,
            "administrative_area_id": str(loc.administrative_area_id) if loc.administrative_area_id else None,
            "organization_id": str(loc.organization_id),
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "coordinate_accuracy": loc.coordinate_accuracy,
            "uncertainty_radius_m": loc.uncertainty_radius_m,
            "provenance": loc.provenance,
        }
        for loc in locs
    ]


@router.post("/locations", status_code=status.HTTP_201_CREATED)
def create_location(
    payload: LocationCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:write", entity_type="location", request=request)
    count = db.query(Location).count() + 1
    loc = Location(
        id=uuid.uuid4(),
        location_code=f"DD-{count:04d}",
        name=payload.name,
        location_type=payload.location_type,
        sublocation_label=payload.sublocation_label,
        address_text=payload.address_text,
        is_confidential_address=payload.is_confidential_address,
        administrative_area_id=payload.administrative_area_id,
        organization_id=current.organization_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        geom=f"SRID=4326;POINT({payload.longitude} {payload.latitude})",
        coordinate_accuracy=payload.coordinate_accuracy,
        uncertainty_radius_m=payload.uncertainty_radius_m,
        provenance=payload.provenance,
        created_at=now_utc(),
    )
    db.add(loc)
    record_audit_log(
        db,
        action="LOCATION_CREATED",
        entity_type="location",
        entity_id=loc.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=current.organization_id,
        after_state={"location_code": loc.location_code, "name": loc.name},
    )
    db.commit()
    return {
        "id": str(loc.id),
        "location_code": loc.location_code,
        "name": loc.name,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
    }


@router.get("/location-visits")
def list_location_visits(
    person_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:read", entity_type="location_visit", audit_action="MAP_ACCESS_DENIED")
    q = (
        db.query(LocationVisit)
        .join(Person, Person.id == LocationVisit.person_id)
        .filter(Person.organization_id.in_(current.accessible_org_ids))
    )
    if person_id:
        q = q.filter(LocationVisit.person_id == person_id)
    if case_id:
        q = q.filter(LocationVisit.case_id == case_id)

    visits = q.order_by(LocationVisit.arrived_at.asc().nulls_last(), LocationVisit.sequence_order.asc()).all()
    return [
        {
            "id": str(v.id),
            "person_id": str(v.person_id),
            "case_id": str(v.case_id) if v.case_id else None,
            "location_id": str(v.location_id),
            "location_name": v.location.name if v.location else None,
            "sublocation_detail": v.sublocation_detail,
            "latitude": v.location.latitude if v.location else None,
            "longitude": v.location.longitude if v.location else None,
            "arrived_at": format_vn_iso(v.arrived_at),
            "departed_at": format_vn_iso(v.departed_at),
            "time_precision": v.time_precision,
            "sequence_order": v.sequence_order,
            "is_inferred": v.is_inferred,
            "visit_purpose": v.visit_purpose,
            "verification_status": v.verification_status,
            "provenance": v.provenance,
        }
        for v in visits
    ]


@router.post("/location-visits", status_code=status.HTTP_201_CREATED)
def create_location_visit(
    payload: LocationVisitCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:write", entity_type="location_visit", request=request)
    person = db.query(Person).filter(Person.id == payload.person_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ cá nhân.")
    assert_org_access(db, current, person.organization_id, entity_type="person", entity_id=str(person.id), request=request)
    loc = db.query(Location).filter(Location.id == payload.location_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Không tìm thấy địa điểm.")
    assert_org_access(db, current, loc.organization_id, entity_type="location", entity_id=str(loc.id), request=request)

    visit = LocationVisit(
        id=uuid.uuid4(),
        person_id=payload.person_id,
        case_id=payload.case_id,
        location_id=payload.location_id,
        sublocation_detail=payload.sublocation_detail,
        arrived_at=ensure_utc(payload.arrived_at),
        departed_at=ensure_utc(payload.departed_at),
        time_precision=payload.time_precision,
        sequence_order=payload.sequence_order,
        is_inferred=payload.is_inferred,
        visit_purpose=payload.visit_purpose,
        verification_status="verified",
        provenance=payload.provenance,
        created_at=now_utc(),
    )
    db.add(visit)
    record_audit_log(
        db,
        action="LOCATION_VISIT_CREATED",
        entity_type="location_visit",
        entity_id=visit.id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=person.organization_id,
        after_state={"person_id": str(person.id), "location_id": str(payload.location_id), "is_inferred": payload.is_inferred},
    )
    db.commit()
    return {"id": str(visit.id)}


@router.get("/events")
def list_events(
    outbreak_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:read", entity_type="event", audit_action="MAP_ACCESS_DENIED")
    q = db.query(Event).filter(Event.organization_id.in_(current.accessible_org_ids))
    if outbreak_id:
        q = q.filter(Event.outbreak_id == outbreak_id)
    events = q.order_by(Event.start_at.desc()).all()
    out = []
    for ev in events:
        participants = db.query(EventParticipant).filter(EventParticipant.event_id == ev.id).all()
        out.append(
            {
                "id": str(ev.id),
                "event_code": ev.event_code,
                "name": ev.name,
                "event_type": ev.event_type,
                "outbreak_id": str(ev.outbreak_id),
                "location_id": str(ev.location_id),
                "location_name": ev.location.name if ev.location else None,
                "latitude": ev.location.latitude if ev.location else None,
                "longitude": ev.location.longitude if ev.location else None,
                "start_at": format_vn_iso(ev.start_at),
                "end_at": format_vn_iso(ev.end_at),
                "time_precision": ev.time_precision,
                "participant_count": len(participants),
                "participant_person_ids": [str(p.person_id) for p in participants],
                "description": ev.description,
            }
        )
    return out


@router.post("/events", status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:write", entity_type="event", request=request)
    count = db.query(Event).count() + 1
    ev = Event(
        id=uuid.uuid4(),
        event_code=f"SK-{count:04d}",
        name=payload.name,
        event_type=payload.event_type,
        outbreak_id=payload.outbreak_id,
        location_id=payload.location_id,
        organization_id=current.organization_id,
        start_at=ensure_utc(payload.start_at),
        end_at=ensure_utc(payload.end_at),
        time_precision=payload.time_precision,
        expected_participants_count=payload.expected_participants_count,
        description=payload.description,
        created_at=now_utc(),
    )
    db.add(ev)
    db.commit()
    return {"id": str(ev.id), "event_code": ev.event_code}


@router.post("/events/{event_id}/participants", status_code=status.HTTP_201_CREATED)
def add_event_participant(
    event_id: uuid.UUID,
    payload: EventParticipantAdd,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:write", entity_type="event_participant", request=request)
    ev = db.query(Event).filter(Event.id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Không tìm thấy sự kiện.")
    assert_org_access(db, current, ev.organization_id, entity_type="event", entity_id=str(ev.id), request=request)
    ep = EventParticipant(
        id=uuid.uuid4(),
        event_id=ev.id,
        person_id=payload.person_id,
        case_id=payload.case_id,
        role_in_event=payload.role_in_event,
        arrived_at=ensure_utc(payload.arrived_at),
        departed_at=ensure_utc(payload.departed_at),
        time_precision=payload.time_precision,
        verification_status="verified",
    )
    db.add(ep)
    db.commit()
    return {"id": str(ep.id)}


@router.get("/gis/workspace")
def get_gis_workspace(
    request: Request,
    outbreak_id: uuid.UUID | None = None,
    disease_id: uuid.UUID | None = None,
    administrative_area_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    from_time: datetime | None = None,
    to_time: datetime | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(
        db,
        current,
        "gis:read",
        entity_type="gis_workspace",
        audit_action="MAP_ACCESS_DENIED",
        request=request,
    )
    if organization_id is not None:
        assert_org_access(
            db,
            current,
            organization_id,
            entity_type="gis_workspace",
            entity_id=str(organization_id),
            audit_action="MAP_ACCESS_DENIED",
            request=request,
        )
        allowed_orgs = {organization_id}
    else:
        allowed_orgs = current.accessible_org_ids

    include_pii = current.has_permission("pii:read")
    from_utc = ensure_utc(from_time)
    to_utc = ensure_utc(to_time)

    cases_q = db.query(Case).filter(Case.organization_id.in_(allowed_orgs))
    if outbreak_id:
        cases_q = cases_q.filter(Case.outbreak_id == outbreak_id)
    if disease_id:
        cases_q = cases_q.filter(Case.disease_id == disease_id)
    if administrative_area_id:
        cases_q = cases_q.filter(Case.administrative_area_id == administrative_area_id)
    cases = cases_q.all()
    case_person_ids = {c.person_id for c in cases}

    followups_q = db.query(ContactFollowup).filter(ContactFollowup.organization_id.in_(allowed_orgs))
    if outbreak_id:
        followups_q = followups_q.filter(ContactFollowup.outbreak_id == outbreak_id)
    followups = followups_q.all()
    contact_person_ids = {f.person_id for f in followups if f.person_id not in case_person_ids}

    visits_q = (
        db.query(LocationVisit)
        .join(Person, Person.id == LocationVisit.person_id)
        .join(Location, Location.id == LocationVisit.location_id)
        .filter(Person.organization_id.in_(allowed_orgs))
    )
    if administrative_area_id:
        visits_q = visits_q.filter(Location.administrative_area_id == administrative_area_id)
    visits = visits_q.order_by(LocationVisit.person_id, LocationVisit.sequence_order).all()

    case_locations_features = []
    contact_locations_features = []
    reported_paths_by_person: dict[str, list[dict]] = {}
    inferred_paths_by_person: dict[str, list[dict]] = {}

    for v in visits:
        if from_utc and v.departed_at and ensure_utc(v.departed_at) < from_utc:
            continue
        if to_utc and v.arrived_at and ensure_utc(v.arrived_at) > to_utc:
            continue
        if v.person_id not in case_person_ids and v.person_id not in contact_person_ids:
            continue

        loc = v.location
        person = db.query(Person).filter(Person.id == v.person_id).first()
        label_name = (
            person.identity.full_name
            if (include_pii and person and person.identity)
            else (person.anonymous_code if person else str(v.person_id))
        )
        loc_title = loc.name if (not loc.is_confidential_address or can_show(include_pii)) else f"Vùng lân cận {loc.location_code}"
        feat = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [loc.longitude, loc.latitude]},
            "properties": {
                "visit_id": str(v.id),
                "person_id": str(v.person_id),
                "case_id": str(v.case_id) if v.case_id else None,
                "person_label": label_name,
                "location_id": str(loc.id),
                "location_name": loc_title,
                "sublocation_detail": v.sublocation_detail,
                "arrived_at": format_vn_iso(v.arrived_at),
                "departed_at": format_vn_iso(v.departed_at),
                "time_precision": v.time_precision,
                "coordinate_accuracy": loc.coordinate_accuracy,
                "is_inferred": v.is_inferred,
                "sequence_order": v.sequence_order,
                "role_type": "case" if v.person_id in case_person_ids else "contact",
            },
        }
        if v.person_id in case_person_ids:
            case_locations_features.append(feat)
        else:
            contact_locations_features.append(feat)

        entry = {
            "coords": [loc.longitude, loc.latitude],
            "seq": v.sequence_order,
            "person_id": str(v.person_id),
            "person_label": label_name,
            "arrived_at": format_vn_iso(v.arrived_at),
        }
        if v.is_inferred:
            inferred_paths_by_person.setdefault(str(v.person_id), []).append(entry)
        else:
            reported_paths_by_person.setdefault(str(v.person_id), []).append(entry)

    movement_features = []
    for pid, pts in reported_paths_by_person.items():
        if len(pts) >= 2:
            pts_sorted = sorted(pts, key=lambda x: x["seq"])
            movement_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [p["coords"] for p in pts_sorted]},
                    "properties": {
                        "person_id": pid,
                        "person_label": pts_sorted[0]["person_label"],
                        "path_kind": "reported",
                        "label": "Chuỗi di chuyển đã báo cáo",
                    },
                }
            )
    for pid, pts in inferred_paths_by_person.items():
        if len(pts) >= 2:
            pts_sorted = sorted(pts, key=lambda x: x["seq"])
            movement_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [p["coords"] for p in pts_sorted]},
                    "properties": {
                        "person_id": pid,
                        "person_label": pts_sorted[0]["person_label"],
                        "path_kind": "inferred",
                        "label": "Chuỗi di chuyển suy diễn (cần kiểm chứng)",
                    },
                }
            )

    exposures_q = db.query(Exposure).join(Person, Person.id == Exposure.target_person_id).filter(
        Person.organization_id.in_(allowed_orgs)
    )
    if outbreak_id:
        exposures_q = exposures_q.filter(Exposure.outbreak_id == outbreak_id)
    exposure_features = []
    for exp in exposures_q.all():
        if not exp.location_id:
            continue
        loc = db.query(Location).filter(Location.id == exp.location_id).first()
        if not loc:
            continue
        exposure_features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [loc.longitude, loc.latitude]},
                "properties": {
                    "exposure_id": str(exp.id),
                    "location_id": str(loc.id),
                    "location_name": loc.name,
                    "exposure_type": exp.exposure_type,
                    "verification_status": exp.verification_status,
                    "target_person_id": str(exp.target_person_id),
                    "source_person_id": str(exp.source_person_id) if exp.source_person_id else None,
                    "exposure_start_at": format_vn_iso(exp.exposure_start_at),
                },
            }
        )

    events_q = db.query(Event).filter(Event.organization_id.in_(allowed_orgs))
    if outbreak_id:
        events_q = events_q.filter(Event.outbreak_id == outbreak_id)
    event_features = []
    for ev in events_q.all():
        if ev.location:
            event_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [ev.location.longitude, ev.location.latitude]},
                    "properties": {
                        "event_id": str(ev.id),
                        "event_code": ev.event_code,
                        "name": ev.name,
                        "event_type": ev.event_type,
                        "start_at": format_vn_iso(ev.start_at),
                        "end_at": format_vn_iso(ev.end_at),
                    },
                }
            )

    areas = db.query(AdministrativeArea).all()
    boundary_features = []
    for area in areas:
        if area.geojson_boundary:
            boundary_features.append(
                {
                    "type": "Feature",
                    "geometry": area.geojson_boundary,
                    "properties": {
                        "area_id": str(area.id),
                        "code": area.code,
                        "name": area.name,
                        "level": area.level,
                    },
                }
            )

    return {
        "layers": {
            "case_locations": {"type": "FeatureCollection", "features": case_locations_features},
            "contact_locations": {"type": "FeatureCollection", "features": contact_locations_features},
            "exposure_sites": {"type": "FeatureCollection", "features": exposure_features},
            "event_locations": {"type": "FeatureCollection", "features": event_features},
            "movement_paths": {"type": "FeatureCollection", "features": movement_features},
            "administrative_boundaries": {"type": "FeatureCollection", "features": boundary_features},
        },
        "disclaimer": "Cảnh báo dịch tễ: Trùng lặp vị trí trên bản đồ không đồng nghĩa xác nhận lây truyền; mọi ứng viên phơi nhiễm đều phải được điều tra viên thẩm định.",
    }


def can_show(include_pii: bool) -> bool:
    return include_pii
