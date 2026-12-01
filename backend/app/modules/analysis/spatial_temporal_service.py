import math
import uuid
from datetime import datetime, timedelta
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.timezone import ensure_utc, format_vn_iso, now_utc
from app.models.entities import Case, Exposure, Location, LocationVisit, Outbreak, Person


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _postgis_distance_m(db: Session, loc1: Location, loc2: Location) -> float:
    if loc1.id == loc2.id:
        return 0.0
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        row = db.execute(
            text(
                """
                SELECT ST_Distance(
                    COALESCE(l1.geom::geography, ST_SetSRID(ST_MakePoint(:lon1, :lat1), 4326)::geography),
                    COALESCE(l2.geom::geography, ST_SetSRID(ST_MakePoint(:lon2, :lat2), 4326)::geography)
                )
                FROM locations l1, locations l2
                WHERE l1.id = :id1 AND l2.id = :id2
                """
            ),
            {
                "id1": loc1.id,
                "id2": loc2.id,
                "lon1": loc1.longitude,
                "lat1": loc1.latitude,
                "lon2": loc2.longitude,
                "lat2": loc2.latitude,
            },
        ).first()
        if row and row[0] is not None:
            return float(row[0])
    return _haversine_m(loc1.latitude, loc1.longitude, loc2.latitude, loc2.longitude)


def _postgis_nearby_location_pairs(db: Session, threshold_m: float) -> dict[tuple[uuid.UUID, uuid.UUID], float]:
    """Use PostGIS ST_DWithin in PostgreSQL to prefilter nearby location pairs efficiently."""
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        rows = db.execute(
            text(
                """
                SELECT l1.id, l2.id,
                       ST_Distance(l1.geom::geography, l2.geom::geography) AS dist_m
                FROM locations l1
                JOIN locations l2 ON l1.id <= l2.id
                WHERE l1.geom IS NOT NULL AND l2.geom IS NOT NULL
                  AND ST_DWithin(
                      l1.geom::geography,
                      l2.geom::geography,
                      :threshold + COALESCE(l1.uncertainty_radius_m, 0) + COALESCE(l2.uncertainty_radius_m, 0)
                  )
                """
            ),
            {"threshold": threshold_m},
        ).all()
        pairs: dict[tuple[uuid.UUID, uuid.UUID], float] = {}
        for id1, id2, dist in rows:
            pairs[(id1, id2)] = float(dist)
            pairs[(id2, id1)] = float(dist)
        return pairs
    return {}


def analyze_spatial_temporal_candidates(
    db: Session,
    *,
    outbreak_id: uuid.UUID,
    allowed_org_ids: set[uuid.UUID],
    include_pii: bool,
    distance_threshold_m: float = 100.0,
    persist_candidates: bool = False,
) -> dict:
    """
    Identify spatial-temporal exposure candidates using PostGIS spatial queries and approved disease rules.
    - Never automatically confirms transmission or classifies close contacts.
    - Missing time/spatial precision yields 'uncertain' / 'pending_review', never definitive positive/negative.
    - Respects sublocation/room separation and previously rejected candidates.
    """
    outbreak = db.query(Outbreak).filter(Outbreak.id == outbreak_id).first()
    if not outbreak:
        raise ValueError("Không tìm thấy ổ dịch.")
    rule = outbreak.active_rule_version
    persistence_hours = rule.environmental_persistence_hours if rule else 24

    cases = (
        db.query(Case)
        .filter(
            Case.outbreak_id == outbreak_id,
            Case.organization_id.in_(allowed_org_ids),
            Case.classification.in_(["confirmed", "probable", "suspected"]),
        )
        .all()
    )
    case_person_ids = {c.person_id for c in cases}

    visits = (
        db.query(LocationVisit)
        .join(Person, Person.id == LocationVisit.person_id)
        .filter(Person.organization_id.in_(allowed_org_ids))
        .all()
    )
    visits_by_person: dict[uuid.UUID, list[LocationVisit]] = {}
    for v in visits:
        visits_by_person.setdefault(v.person_id, []).append(v)

    existing_exposures = db.query(Exposure).filter(Exposure.outbreak_id == outbreak_id).all()
    existing_status_map: dict[tuple[uuid.UUID | None, uuid.UUID, uuid.UUID | None], str] = {}
    for exp in existing_exposures:
        existing_status_map[(exp.source_person_id, exp.target_person_id, exp.location_id)] = exp.verification_status

    pg_pairs = _postgis_nearby_location_pairs(db, distance_threshold_m)
    candidates: list[dict] = []
    seen_pairs: set[tuple[uuid.UUID, uuid.UUID, uuid.UUID]] = set()

    for case in cases:
        case_visits = visits_by_person.get(case.person_id, [])
        if not case_visits:
            continue

        # Infectious window for case
        inf_start = ensure_utc(case.infectious_start_at or case.symptom_onset_at)
        inf_end = ensure_utc(case.infectious_end_at)
        if inf_start and not inf_end:
            inf_end = inf_start + timedelta(days=21)

        for cv in case_visits:
            loc1 = cv.location
            if not loc1:
                continue

            for other_person_id, other_visits in visits_by_person.items():
                if other_person_id == case.person_id:
                    continue
                other_person = db.query(Person).filter(Person.id == other_person_id).first()
                if not other_person or other_person.organization_id not in allowed_org_ids:
                    continue

                for ov in other_visits:
                    loc2 = ov.location
                    if not loc2:
                        continue

                    pair_key = (case.person_id, other_person_id, loc1.id)
                    if pair_key in seen_pairs:
                        continue

                    if (loc1.id, loc2.id) in pg_pairs:
                        dist_m = pg_pairs[(loc1.id, loc2.id)]
                    else:
                        dist_m = _postgis_distance_m(db, loc1, loc2)

                    effective_radius = distance_threshold_m + (loc1.uncertainty_radius_m or 0) + (loc2.uncertainty_radius_m or 0)
                    if dist_m > effective_radius:
                        continue

                    # Sublocation / room check when at the same venue
                    sub1 = (cv.sublocation_detail or loc1.sublocation_label or "").strip().lower()
                    sub2 = (ov.sublocation_detail or loc2.sublocation_label or "").strip().lower()
                    sublocation_conflict = bool(sub1 and sub2 and sub1 != sub2 and loc1.id == loc2.id)

                    reasons: list[str] = []
                    missing_info: list[str] = []

                    # Time & uncertainty assessment
                    has_missing_time = (
                        cv.arrived_at is None
                        or ov.arrived_at is None
                        or cv.time_precision in {"day_only", "unknown"}
                        or ov.time_precision in {"day_only", "unknown"}
                    )
                    has_spatial_uncertainty = (
                        loc1.coordinate_accuracy in {"ward_centroid", "unknown"}
                        or loc2.coordinate_accuracy in {"ward_centroid", "unknown"}
                    )

                    if cv.time_precision in {"day_only", "unknown"} or cv.arrived_at is None:
                        missing_info.append(f"Thiếu giờ chính xác của ca {case.case_code} ({cv.time_precision})")
                    if ov.time_precision in {"day_only", "unknown"} or ov.arrived_at is None:
                        missing_info.append(f"Thiếu giờ chính xác của {other_person.person_code} ({ov.time_precision})")
                    if has_spatial_uncertainty:
                        missing_info.append("Độ chính xác tọa độ thấp (tâm phường/chưa rõ)")

                    overlap_type = "direct_overlap"
                    time_gap_hours: float | None = None
                    qualifying_time = False

                    if cv.arrived_at and ov.arrived_at:
                        c_start = ensure_utc(cv.arrived_at)
                        c_end = ensure_utc(cv.departed_at) or (c_start + timedelta(hours=2))
                        o_start = ensure_utc(ov.arrived_at)
                        o_end = ensure_utc(ov.departed_at) or (o_start + timedelta(hours=2))

                        # Check whether case visit falls within infectious period if known
                        in_infectious_window = True
                        if inf_start and inf_end:
                            if c_end < inf_start or c_start > inf_end:
                                in_infectious_window = False
                                reasons.append("Lượt đến của ca bệnh nằm ngoài cửa sổ lây nhiễm ước tính.")

                        if in_infectious_window:
                            if max(c_start, o_start) <= min(c_end, o_end):
                                qualifying_time = True
                                overlap_type = "direct_simultaneous"
                                reasons.append(
                                    f"Giao thoa thời gian trực tiếp tại {loc1.name} (khoảng cách ~{dist_m:.0f}m)."
                                )
                            elif o_start > c_end and (o_start - c_end) <= timedelta(hours=persistence_hours):
                                qualifying_time = True
                                overlap_type = "environmental_persistence"
                                time_gap_hours = (o_start - c_end).total_seconds() / 3600.0
                                reasons.append(
                                    f"Đến sau ca bệnh {time_gap_hours:.1f} giờ trong ngưỡng tồn lưu bề mặt {persistence_hours} giờ theo quy tắc {rule.version_code}."
                                )
                            else:
                                # Outside direct & persistence window
                                gap_h = abs((o_start - c_end).total_seconds()) / 3600.0
                                if gap_h > persistence_hours:
                                    continue
                    else:
                        # Incomplete time info: MUST produce uncertain / pending_review, never definitive skip/confirm
                        qualifying_time = True
                        overlap_type = "incomplete_time_uncertain"
                        reasons.append("Thông tin thời gian không đầy đủ — không thể khẳng định hoặc loại trừ tự động.")

                    if not qualifying_time and not has_missing_time:
                        continue

                    if sublocation_conflict:
                        reasons.append(
                            f"Khác khu vực/phòng phụ ({cv.sublocation_detail or loc1.sublocation_label} vs {ov.sublocation_detail or loc2.sublocation_label}) — không đủ điều kiện phơi nhiễm trực tiếp nếu không dùng chung vật dụng/không gian."
                        )

                    prior_status = existing_status_map.get((case.person_id, other_person_id, loc1.id))
                    if prior_status == "rejected":
                        candidate_status = "previously_rejected"
                    elif has_missing_time or has_spatial_uncertainty or sublocation_conflict:
                        candidate_status = "uncertain"
                    else:
                        candidate_status = "pending_review"

                    seen_pairs.add(pair_key)
                    target_label = (
                        other_person.identity.full_name
                        if (include_pii and other_person.identity)
                        else other_person.anonymous_code
                    )
                    source_label = (
                        case.person.identity.full_name
                        if (include_pii and case.person and case.person.identity)
                        else case.person.anonymous_code
                    )

                    candidate_obj = {
                        "source_case_id": str(case.id),
                        "source_case_code": case.case_code,
                        "source_person_id": str(case.person_id),
                        "source_label": source_label,
                        "target_person_id": str(other_person_id),
                        "target_person_code": other_person.person_code,
                        "target_label": target_label,
                        "target_is_case": other_person_id in case_person_ids,
                        "location_id": str(loc1.id),
                        "location_name": loc1.name,
                        "distance_m": round(dist_m, 1),
                        "overlap_type": overlap_type,
                        "sublocation_conflict": sublocation_conflict,
                        "candidate_status": candidate_status,
                        "existing_exposure_status": prior_status,
                        "requires_human_review": True,
                        "rule_version_code": rule.version_code,
                        "reasons": reasons,
                        "missing_information": missing_info,
                        "case_visit_window": {
                            "arrived_at": format_vn_iso(cv.arrived_at),
                            "departed_at": format_vn_iso(cv.departed_at),
                            "time_precision": cv.time_precision,
                        },
                        "target_visit_window": {
                            "arrived_at": format_vn_iso(ov.arrived_at),
                            "departed_at": format_vn_iso(ov.departed_at),
                            "time_precision": ov.time_precision,
                        },
                    }
                    candidates.append(candidate_obj)

                    if persist_candidates and prior_status is None:
                        exp_status = "uncertain" if candidate_status == "uncertain" else "pending_review"
                        new_exp = Exposure(
                            id=uuid.uuid4(),
                            outbreak_id=outbreak_id,
                            disease_id=outbreak.disease_id,
                            source_person_id=case.person_id,
                            source_case_id=case.id,
                            target_person_id=other_person_id,
                            location_id=loc1.id,
                            exposure_type="spatial_temporal_candidate",
                            directionality="unknown" if candidate_status == "uncertain" else "forward",
                            exposure_start_at=cv.arrived_at or ov.arrived_at,
                            exposure_end_at=cv.departed_at or ov.departed_at,
                            time_precision=ov.time_precision if has_missing_time else "hour_window",
                            coordinate_accuracy=loc1.coordinate_accuracy,
                            verification_status=exp_status,
                            confidence_level="low" if candidate_status == "uncertain" else "medium",
                            evidence_summary={"reasons": reasons, "missing_information": missing_info, "distance_m": round(dist_m, 1)},
                            is_spatial_candidate=True,
                            rule_version_id=rule.id,
                            provenance="postgis_spatial_temporal_engine",
                            created_at=now_utc(),
                        )
                        db.add(new_exp)

    if persist_candidates:
        db.commit()

    return {
        "outbreak_id": str(outbreak_id),
        "rule_version_code": rule.version_code,
        "environmental_persistence_hours": persistence_hours,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "disclaimer": "Cảnh báo dịch tễ: Kết quả giao thoa không gian-thời gian chỉ là ỨNG VIÊN gợi ý cho điều tra viên, tuyệt đối không tự động xác nhận lây truyền hoặc tự động phân loại tiếp xúc gần.",
    }
