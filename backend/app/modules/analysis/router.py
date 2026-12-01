import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Case
from app.modules.analysis.cluster_service import analyze_potential_clusters
from app.modules.analysis.graph_service import build_dynamic_contact_graph
from app.modules.analysis.spatial_temporal_service import analyze_spatial_temporal_candidates
from app.modules.auth.deps import CurrentUser, assert_org_access, get_current_user, require_permission
from app.schemas.common import SpatialAnalyzeRequest

router = APIRouter(tags=["Đồ thị BFS, Phân tích Không gian-Thời gian & Cụm ca"])


@router.get("/graph")
def get_contact_graph(
    root_case_id: uuid.UUID,
    max_depth: int = Query(default=3, ge=1, le=6),
    outbreak_id: uuid.UUID | None = None,
    disease_id: uuid.UUID | None = None,
    verification_status: str | None = None,
    from_time: datetime | None = None,
    to_time: datetime | None = None,
    request: Request = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:read", entity_type="graph", request=request)
    root_case = db.query(Case).filter(Case.id == root_case_id).first()
    if not root_case:
        raise HTTPException(status_code=404, detail="Không tìm thấy ca bệnh gốc.")
    assert_org_access(db, current, root_case.organization_id, entity_type="case", entity_id=str(root_case.id), request=request)

    statuses = None
    if verification_status:
        statuses = {s.strip() for s in verification_status.split(",") if s.strip()}

    return build_dynamic_contact_graph(
        db,
        root_case_id=root_case_id,
        allowed_org_ids=current.accessible_org_ids,
        include_pii=current.has_permission("pii:read"),
        max_depth=max_depth,
        outbreak_id=outbreak_id,
        disease_id=disease_id,
        verification_statuses=statuses,
        from_time=from_time,
        to_time=to_time,
    )


@router.post("/spatial-temporal/analyze")
def run_spatial_temporal_analysis(
    payload: SpatialAnalyzeRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "gis:read", entity_type="spatial_temporal", audit_action="MAP_ACCESS_DENIED", request=request)
    if payload.persist_candidates:
        require_permission(db, current, "exposure:write", entity_type="exposure", request=request)

    return analyze_spatial_temporal_candidates(
        db,
        outbreak_id=payload.outbreak_id,
        allowed_org_ids=current.accessible_org_ids,
        include_pii=current.has_permission("pii:read"),
        distance_threshold_m=payload.distance_threshold_m,
        persist_candidates=payload.persist_candidates,
    )


@router.get("/clusters")
def get_potential_clusters(
    outbreak_id: uuid.UUID,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:read", entity_type="cluster", request=request)
    return analyze_potential_clusters(
        db,
        outbreak_id=outbreak_id,
        allowed_org_ids=current.accessible_org_ids,
    )
