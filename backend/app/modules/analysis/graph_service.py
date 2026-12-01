import uuid
from collections import deque
from datetime import datetime
from sqlalchemy.orm import Session

from app.core.timezone import ensure_utc, format_vn_iso
from app.models.entities import (
    Case,
    ContactFollowup,
    Event,
    EventParticipant,
    Exposure,
    Person,
    TransmissionHypothesis,
)


def build_dynamic_contact_graph(
    db: Session,
    *,
    root_case_id: uuid.UUID,
    allowed_org_ids: set[uuid.UUID],
    include_pii: bool,
    max_depth: int = 3,
    outbreak_id: uuid.UUID | None = None,
    disease_id: uuid.UUID | None = None,
    verification_statuses: set[str] | None = None,
    from_time: datetime | None = None,
    to_time: datetime | None = None,
) -> dict:
    """
    Compute dynamic BFS F-levels (F0..Fn) relative to the selected root case.
    F-levels are NEVER permanent person attributes and do NOT assert transmission generation.
    Supports cycles, duplicate edges, forward/backward tracing, unknown direction, and shared event nodes.
    """
    root_case = db.query(Case).filter(Case.id == root_case_id).first()
    if not root_case:
        raise ValueError("Không tìm thấy ca bệnh gốc.")

    target_outbreak_id = outbreak_id or root_case.outbreak_id
    from_utc = ensure_utc(from_time)
    to_utc = ensure_utc(to_time)
    allowed_statuses = verification_statuses or {"verified", "pending_review", "uncertain", "rejected"}

    # Preload cases & followups in accessible orgs for node metadata
    cases = (
        db.query(Case)
        .filter(Case.organization_id.in_(allowed_org_ids), Case.outbreak_id == target_outbreak_id)
        .all()
    )
    case_by_person: dict[uuid.UUID, Case] = {c.person_id: c for c in cases}

    followups = (
        db.query(ContactFollowup)
        .filter(ContactFollowup.organization_id.in_(allowed_org_ids), ContactFollowup.outbreak_id == target_outbreak_id)
        .all()
    )
    followup_by_person: dict[uuid.UUID, ContactFollowup] = {f.person_id: f for f in followups}

    exposures_q = db.query(Exposure).filter(Exposure.outbreak_id == target_outbreak_id)
    if disease_id:
        exposures_q = exposures_q.filter(Exposure.disease_id == disease_id)
    exposures = exposures_q.all()

    # Filter edges & build undirected adjacency for BFS F0..Fn exploration
    adj: dict[str, list[tuple[str, dict]]] = {}
    all_edge_records: list[dict] = []

    def add_adj(u: str, v: str, edge_payload: dict):
        adj.setdefault(u, []).append((v, edge_payload))
        adj.setdefault(v, []).append((u, edge_payload))

    for exp in exposures:
        if exp.verification_status not in allowed_statuses:
            continue
        if from_utc and exp.exposure_end_at and ensure_utc(exp.exposure_end_at) < from_utc:
            continue
        if to_utc and exp.exposure_start_at and ensure_utc(exp.exposure_start_at) > to_utc:
            continue

        target_p = db.query(Person).filter(Person.id == exp.target_person_id).first()
        if not target_p or target_p.organization_id not in allowed_org_ids:
            continue

        target_node = f"person:{exp.target_person_id}"
        style_kind = "unknown_direction" if exp.directionality == "unknown" else exp.verification_status

        if exp.source_person_id:
            source_p = db.query(Person).filter(Person.id == exp.source_person_id).first()
            if not source_p or source_p.organization_id not in allowed_org_ids:
                continue
            source_node = f"person:{exp.source_person_id}"
            edge_data = {
                "id": f"exp:{exp.id}",
                "source": source_node,
                "target": target_node,
                "edge_kind": "exposure",
                "style_kind": style_kind,
                "verification_status": exp.verification_status,
                "directionality": exp.directionality,
                "exposure_type": exp.exposure_type,
                "exposure_start_at": format_vn_iso(exp.exposure_start_at),
                "rejection_reason": exp.rejection_reason,
                "label": _edge_label(exp.exposure_type, style_kind),
            }
            all_edge_records.append(edge_data)
            add_adj(source_node, target_node, edge_data)
        elif exp.event_id:
            event_node = f"event:{exp.event_id}"
            edge_data = {
                "id": f"exp:{exp.id}",
                "source": event_node,
                "target": target_node,
                "edge_kind": "event_exposure",
                "style_kind": style_kind,
                "verification_status": exp.verification_status,
                "directionality": exp.directionality,
                "exposure_type": exp.exposure_type,
                "exposure_start_at": format_vn_iso(exp.exposure_start_at),
                "label": _edge_label(exp.exposure_type, style_kind),
            }
            all_edge_records.append(edge_data)
            add_adj(event_node, target_node, edge_data)

    # Also include shared event participants so common events connect cases & contacts cleanly
    events = db.query(Event).filter(Event.outbreak_id == target_outbreak_id, Event.organization_id.in_(allowed_org_ids)).all()
    event_map = {f"event:{ev.id}": ev for ev in events}
    for ev in events:
        event_node = f"event:{ev.id}"
        parts = db.query(EventParticipant).filter(EventParticipant.event_id == ev.id).all()
        for pt in parts:
            person = db.query(Person).filter(Person.id == pt.person_id).first()
            if not person or person.organization_id not in allowed_org_ids:
                continue
            p_node = f"person:{pt.person_id}"
            edge_data = {
                "id": f"ep:{pt.id}",
                "source": event_node,
                "target": p_node,
                "edge_kind": "event_participation",
                "style_kind": "unknown_direction" if pt.verification_status == "pending_review" else pt.verification_status,
                "verification_status": pt.verification_status,
                "directionality": "unknown",
                "exposure_type": "shared_event",
                "label": "Tham gia sự kiện chung",
            }
            all_edge_records.append(edge_data)
            add_adj(event_node, p_node, edge_data)

    # Include transmission hypotheses as dashed hypothesized edges
    hypotheses = (
        db.query(TransmissionHypothesis)
        .filter(TransmissionHypothesis.outbreak_id == target_outbreak_id)
        .all()
    )
    for hyp in hypotheses:
        if hyp.source_case_id and hyp.target_case_id:
            src_c = db.query(Case).filter(Case.id == hyp.source_case_id).first()
            tgt_c = db.query(Case).filter(Case.id == hyp.target_case_id).first()
            if src_c and tgt_c and src_c.organization_id in allowed_org_ids and tgt_c.organization_id in allowed_org_ids:
                u = f"person:{src_c.person_id}"
                v = f"person:{tgt_c.person_id}"
                edge_data = {
                    "id": f"hyp:{hyp.id}",
                    "source": u,
                    "target": v,
                    "edge_kind": "hypothesis",
                    "style_kind": "hypothesized" if hyp.hypothesis_status != "rejected" else "rejected",
                    "verification_status": hyp.hypothesis_status,
                    "directionality": "forward",
                    "exposure_type": "hypothesis",
                    "label": "Giả thuyết lây truyền",
                }
                all_edge_records.append(edge_data)
                add_adj(u, v, edge_data)

    # BFS from root person node
    root_node = f"person:{root_case.person_id}"
    distances: dict[str, int] = {root_node: 0}
    queue = deque([(root_node, 0)])

    while queue:
        curr, dist = queue.popleft()
        if dist >= max_depth:
            continue
        for nxt, _ in adj.get(curr, []):
            # Event nodes act as hubs; stepping person -> event -> person counts carefully or increments by 1
            step_cost = 0 if nxt.startswith("event:") else 1
            next_dist = dist + step_cost
            if next_dist > max_depth:
                continue
            if nxt not in distances or next_dist < distances[nxt]:
                distances[nxt] = next_dist
                queue.append((nxt, next_dist))

    included_nodes = set(distances.keys())
    nodes = []
    for node_id in sorted(included_nodes):
        f_lvl = distances[node_id]
        if node_id.startswith("event:"):
            ev = event_map.get(node_id)
            if not ev:
                continue
            nodes.append(
                {
                    "id": node_id,
                    "node_type": "event",
                    "label": ev.name,
                    "event_code": ev.event_code,
                    "f_level": None,
                    "f_label": "Sự kiện chung",
                    "classification": "event",
                }
            )
            continue

        pid = uuid.UUID(node_id.split(":", 1)[1])
        person = db.query(Person).filter(Person.id == pid).first()
        if not person:
            continue
        c = case_by_person.get(pid)
        fu = followup_by_person.get(pid)
        display_name = (
            person.identity.full_name if (include_pii and person.identity) else person.anonymous_code
        )
        nodes.append(
            {
                "id": node_id,
                "node_type": "case" if c else "contact",
                "person_id": str(person.id),
                "person_code": person.person_code,
                "case_id": str(c.id) if c else None,
                "case_code": c.case_code if c else None,
                "label": f"F{f_lvl} · {c.case_code if c else person.person_code}\n{display_name}",
                "display_name": display_name,
                "f_level": f_lvl,
                "f_label": f"F{f_lvl}",
                "classification": c.classification if c else "contact",
                "monitoring_status": fu.monitoring_status if fu else None,
                "is_root": node_id == root_node,
            }
        )

    # Preserve all edges (including cycles and duplicate relationships) among included nodes
    seen_edge_ids = set()
    edges = []
    for e in all_edge_records:
        if e["source"] in included_nodes and e["target"] in included_nodes and e["id"] not in seen_edge_ids:
            seen_edge_ids.add(e["id"])
            edges.append(e)

    return {
        "root_case_id": str(root_case.id),
        "root_person_id": str(root_case.person_id),
        "max_depth": max_depth,
        "nodes": nodes,
        "edges": edges,
        "disclaimer": "Lưu ý dịch tễ: Cấp F (F0, F1, F2... Fn) là bậc khoảng cách động trên đồ thị tính từ ca gốc đang chọn, không đồng nghĩa thế hệ lây truyền sinh học và không tự khẳng định chiều lây.",
    }


def _edge_label(exposure_type: str, style_kind: str) -> str:
    type_map = {
        "direct_physical": "Tiếp xúc trực tiếp",
        "indirect_fomite": "Vật dụng ô nhiễm",
        "face_to_face": "Mặt đối mặt",
        "healthcare_exposure": "Phơi nhiễm y tế",
        "shared_event": "Sự kiện chung",
        "spatial_temporal_candidate": "Ứng viên GIS-TG",
        "unknown": "Chưa rõ loại",
    }
    status_map = {
        "verified": "Đã xác minh",
        "pending_review": "Chờ thẩm định",
        "hypothesized": "Giả thuyết",
        "rejected": "Đã từ chối",
        "unknown_direction": "Chưa rõ chiều",
        "uncertain": "Chưa chắc chắn",
    }
    return f"{type_map.get(exposure_type, exposure_type)} ({status_map.get(style_kind, style_kind)})"
