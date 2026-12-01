import csv
import io
import uuid
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.timezone import format_vn_iso, now_utc, to_vn
from app.models.entities import (
    AdministrativeArea,
    Alert,
    AuditLog,
    Case,
    ContactFollowup,
    DailyMonitoring,
    Exposure,
    Outbreak,
    Task,
)
from app.modules.auth.deps import CurrentUser, assert_org_access, get_current_user, require_permission
from app.schemas.common import TaskUpdateRequest

router = APIRouter(tags=["Dashboard, Nhiệm vụ, Cảnh báo & Kiểm toán"])


@router.get("/dashboard/summary")
def get_dashboard_summary(
    outbreak_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Aggregate de-identified surveillance dashboard (strictly separated from PII)."""
    require_permission(db, current, "dashboard:read", entity_type="dashboard")

    cases_q = db.query(Case).filter(Case.organization_id.in_(current.accessible_org_ids))
    followups_q = db.query(ContactFollowup).filter(ContactFollowup.organization_id.in_(current.accessible_org_ids))
    alerts_q = db.query(Alert).filter(Alert.organization_id.in_(current.accessible_org_ids))
    tasks_q = db.query(Task).filter(Task.organization_id.in_(current.accessible_org_ids))

    if outbreak_id:
        cases_q = cases_q.filter(Case.outbreak_id == outbreak_id)
        followups_q = followups_q.filter(ContactFollowup.outbreak_id == outbreak_id)
        alerts_q = alerts_q.filter(Alert.outbreak_id == outbreak_id)
        tasks_q = tasks_q.filter(Task.outbreak_id == outbreak_id)

    cases = cases_q.all()
    followups = followups_q.all()
    alerts = alerts_q.all()
    tasks = tasks_q.all()

    classification_counts = Counter(c.classification for c in cases)
    followup_counts = Counter(f.monitoring_status for f in followups)

    # Epi curve by symptom onset date in Asia/Ho_Chi_Minh
    epi_curve_map: dict[str, dict[str, int]] = {}
    for c in cases:
        dt = to_vn(c.symptom_onset_at or c.reported_at)
        day_str = dt.strftime("%Y-%m-%d")
        bucket = epi_curve_map.setdefault(day_str, {"confirmed": 0, "probable": 0, "suspected": 0, "discarded": 0})
        if c.classification in bucket:
            bucket[c.classification] += 1

    epi_curve = [{"date": d, **epi_curve_map[d]} for d in sorted(epi_curve_map.keys())]

    # Area distribution (de-identified counts only)
    area_map: dict[str, int] = {}
    areas = {a.id: a.name for a in db.query(AdministrativeArea).all()}
    for c in cases:
        area_name = areas.get(c.administrative_area_id, "Chưa phân vùng")
        area_map[area_name] = area_map.get(area_name, 0) + 1

    pending_exposures = (
        db.query(Exposure)
        .filter(Exposure.verification_status.in_(["pending_review", "uncertain"]))
        .count()
    )
    total_logs = db.query(DailyMonitoring).count()

    return {
        "demo_mode": get_settings().DEMO_MODE,
        "totals": {
            "cases": len(cases),
            "confirmed": classification_counts.get("confirmed", 0),
            "probable": classification_counts.get("probable", 0),
            "suspected": classification_counts.get("suspected", 0),
            "discarded": classification_counts.get("discarded", 0),
            "contacts_total": len(followups),
            "contacts_active": followup_counts.get("active", 0),
            "contacts_converted": followup_counts.get("converted_to_case", 0),
            "escalated_contacts": sum(1 for f in followups if f.escalation_flag),
            "pending_exposure_reviews": pending_exposures,
            "open_alerts": sum(1 for a in alerts if not a.is_acknowledged),
            "open_tasks": sum(1 for t in tasks if t.status in {"open", "in_progress"}),
            "daily_monitoring_logs": total_logs,
        },
        "epi_curve": epi_curve,
        "by_area": [{"area": k, "count": v} for k, v in area_map.items()],
        "followup_status_breakdown": dict(followup_counts),
        "privacy_notice": "Dữ liệu bảng điều khiển được tổng hợp phi định danh theo phân quyền đơn vị.",
    }


@router.get("/tasks")
def list_tasks(
    outbreak_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "dashboard:read", entity_type="task")
    q = db.query(Task).filter(Task.organization_id.in_(current.accessible_org_ids))
    if outbreak_id:
        q = q.filter(Task.outbreak_id == outbreak_id)
    tasks = q.order_by(Task.created_at.desc()).all()
    return [
        {
            "id": str(t.id),
            "title": t.title,
            "description": t.description,
            "task_type": t.task_type,
            "priority": t.priority,
            "status": t.status,
            "related_person_id": str(t.related_person_id) if t.related_person_id else None,
            "related_case_id": str(t.related_case_id) if t.related_case_id else None,
            "due_at": format_vn_iso(t.due_at),
            "created_at": format_vn_iso(t.created_at),
        }
        for t in tasks
    ]


@router.patch("/tasks/{task_id}")
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdateRequest,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:write", entity_type="task", entity_id=str(task_id))
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhiệm vụ.")
    assert_org_access(db, current, t.organization_id, entity_type="task", entity_id=str(t.id))
    t.status = payload.status
    if payload.status == "done":
        t.completed_at = now_utc()
    db.commit()
    return {"id": str(t.id), "status": t.status}


@router.get("/alerts")
def list_alerts(
    outbreak_id: uuid.UUID | None = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "dashboard:read", entity_type="alert")
    q = db.query(Alert).filter(Alert.organization_id.in_(current.accessible_org_ids))
    if outbreak_id:
        q = q.filter(Alert.outbreak_id == outbreak_id)
    alerts = q.order_by(Alert.created_at.desc()).all()
    return [
        {
            "id": str(a.id),
            "alert_type": a.alert_type,
            "severity": a.severity,
            "title": a.title,
            "message": a.message,
            "related_entity_type": a.related_entity_type,
            "related_entity_id": a.related_entity_id,
            "is_acknowledged": a.is_acknowledged,
            "created_at": format_vn_iso(a.created_at),
        }
        for a in alerts
    ]


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: uuid.UUID,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "case:write", entity_type="alert", entity_id=str(alert_id))
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Không tìm thấy cảnh báo.")
    assert_org_access(db, current, a.organization_id, entity_type="alert", entity_id=str(a.id))
    a.is_acknowledged = True
    a.acknowledged_by = current.user.id
    a.acknowledged_at = now_utc()
    db.commit()
    return {"id": str(a.id), "is_acknowledged": True}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 100,
    request: Request = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_permission(db, current, "audit:read", entity_type="audit_log", request=request)
    q = db.query(AuditLog)
    if current.role_code != "system_admin":
        q = q.filter(
            (AuditLog.organization_id.in_(current.accessible_org_ids)) | (AuditLog.organization_id.is_(None))
        )
    logs = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": str(l.id),
            "actor_username": l.actor_username,
            "organization_id": str(l.organization_id) if l.organization_id else None,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "before_state": l.before_state,
            "after_state": l.after_state,
            "reason": l.reason,
            "created_at": format_vn_iso(l.created_at),
        }
        for l in logs
    ]


@router.get("/reports/export")
def export_report(
    scope: str = "summary",
    outbreak_id: uuid.UUID | None = None,
    request: Request = None,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if scope == "linelist":
        require_permission(
            db,
            current,
            "export:linelist",
            entity_type="report_export",
            audit_action="EXPORT_DENIED",
            request=request,
        )
    else:
        require_permission(
            db,
            current,
            "export:summary",
            entity_type="report_export",
            audit_action="EXPORT_DENIED",
            request=request,
        )

    cases_q = db.query(Case).filter(Case.organization_id.in_(current.accessible_org_ids))
    if outbreak_id:
        cases_q = cases_q.filter(Case.outbreak_id == outbreak_id)
    cases = cases_q.all()
    areas = {a.id: a.name for a in db.query(AdministrativeArea).all()}

    buf = io.StringIO()
    writer = csv.writer(buf)
    if scope == "linelist":
        writer.writerow(["MaCa", "MaAnDanh", "PhanLoai", "NgayKhoiPhat_VN", "DiaBan", "KetQua"])
        for c in cases:
            writer.writerow(
                [
                    c.case_code,
                    c.person.anonymous_code if c.person else "",
                    c.classification,
                    format_vn_iso(c.symptom_onset_at) or "",
                    areas.get(c.administrative_area_id, ""),
                    c.outcome,
                ]
            )
    else:
        counts = Counter(c.classification for c in cases)
        writer.writerow(["PhanLoai", "SoLuong"])
        for cls in ["confirmed", "probable", "suspected", "discarded"]:
            writer.writerow([cls, counts.get(cls, 0)])

    record_audit_log(
        db,
        action="REPORT_EXPORTED",
        entity_type="report_export",
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=current.organization_id,
        after_state={"scope": scope, "row_count": len(cases)},
        ip_address=request.client.host if request and request.client else None,
    )
    db.commit()
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="epitrace_{scope}.csv"'},
    )
