import uuid
from sqlalchemy.orm import Session

from app.core.timezone import format_vn_iso
from app.models.entities import AdministrativeArea, Case, Event, EventParticipant, Location, LocationVisit


def analyze_potential_clusters(
    db: Session,
    *,
    outbreak_id: uuid.UUID,
    allowed_org_ids: set[uuid.UUID],
) -> dict:
    """Detect potential epidemiological clusters by shared events, shared venues, and area aggregation."""
    cases = (
        db.query(Case)
        .filter(
            Case.outbreak_id == outbreak_id,
            Case.organization_id.in_(allowed_org_ids),
            Case.classification != "discarded",
        )
        .all()
    )
    case_by_person = {c.person_id: c for c in cases}

    clusters: list[dict] = []

    # 1. Event-based clusters (>= 2 cases or >= 3 participants linked to outbreak)
    events = (
        db.query(Event)
        .filter(Event.outbreak_id == outbreak_id, Event.organization_id.in_(allowed_org_ids))
        .all()
    )
    for ev in events:
        parts = db.query(EventParticipant).filter(EventParticipant.event_id == ev.id).all()
        linked_cases = [case_by_person[p.person_id] for p in parts if p.person_id in case_by_person]
        if len(linked_cases) >= 2 or len(parts) >= 3:
            clusters.append(
                {
                    "cluster_id": f"event-cluster:{ev.id}",
                    "cluster_type": "shared_event",
                    "title": f"Cụm liên quan sự kiện: {ev.name}",
                    "location_name": ev.location.name if ev.location else None,
                    "latitude": ev.location.latitude if ev.location else None,
                    "longitude": ev.location.longitude if ev.location else None,
                    "case_count": len(linked_cases),
                    "participant_count": len(parts),
                    "case_codes": [c.case_code for c in linked_cases],
                    "window_start": format_vn_iso(ev.start_at),
                    "window_end": format_vn_iso(ev.end_at),
                    "status": "needs_epidemiologist_review",
                }
            )

    # 2. Location-based clusters (>= 2 distinct cases visiting same location)
    visits = (
        db.query(LocationVisit)
        .filter(LocationVisit.person_id.in_(list(case_by_person.keys())))
        .all()
    )
    cases_per_loc: dict[uuid.UUID, set[uuid.UUID]] = {}
    for v in visits:
        cases_per_loc.setdefault(v.location_id, set()).add(v.person_id)

    for loc_id, person_ids in cases_per_loc.items():
        if len(person_ids) >= 2:
            loc = db.query(Location).filter(Location.id == loc_id).first()
            if not loc:
                continue
            linked_cases = [case_by_person[pid] for pid in person_ids if pid in case_by_person]
            clusters.append(
                {
                    "cluster_id": f"location-cluster:{loc.id}",
                    "cluster_type": "shared_location",
                    "title": f"Cụm điểm đến chung: {loc.name}",
                    "location_name": loc.name,
                    "latitude": loc.latitude,
                    "longitude": loc.longitude,
                    "case_count": len(linked_cases),
                    "participant_count": len(linked_cases),
                    "case_codes": [c.case_code for c in linked_cases],
                    "status": "needs_epidemiologist_review",
                }
            )

    # 3. Area aggregation summary
    area_counts: dict[uuid.UUID, list[Case]] = {}
    for c in cases:
        if c.administrative_area_id:
            area_counts.setdefault(c.administrative_area_id, []).append(c)

    area_hotspots = []
    for area_id, area_cases in area_counts.items():
        area = db.query(AdministrativeArea).filter(AdministrativeArea.id == area_id).first()
        if area and len(area_cases) >= 2:
            area_hotspots.append(
                {
                    "administrative_area_id": str(area.id),
                    "area_name": area.name,
                    "case_count": len(area_cases),
                    "centroid_lat": area.centroid_lat,
                    "centroid_lon": area.centroid_lon,
                }
            )

    return {
        "outbreak_id": str(outbreak_id),
        "clusters": clusters,
        "area_hotspots": area_hotspots,
        "disclaimer": "Phân tích cụm ca chỉ mang tính gợi ý điều tra dịch tễ; cần xác minh phơi nhiễm thực địa trước khi kết luận ổ dịch thứ phát.",
    }
