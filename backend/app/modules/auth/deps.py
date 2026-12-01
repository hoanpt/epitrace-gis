import uuid
from dataclasses import dataclass
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.entities import Organization, Permission, RolePermission, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    user: User
    role_code: str
    organization_id: uuid.UUID
    permissions: set[str]
    accessible_org_ids: set[uuid.UUID]

    def has_permission(self, perm_code: str) -> bool:
        return perm_code in self.permissions or self.role_code == "system_admin"


def compute_accessible_org_ids(db: Session, root_org_id: uuid.UUID) -> set[uuid.UUID]:
    """Return root_org_id and all descendant organizations in its hierarchy."""
    orgs = db.query(Organization).all()
    children_map: dict[uuid.UUID | None, list[uuid.UUID]] = {}
    for org in orgs:
        children_map.setdefault(org.parent_id, []).append(org.id)

    accessible: set[uuid.UUID] = set()
    queue = [root_org_id]
    while queue:
        current = queue.pop(0)
        if current in accessible:
            continue
        accessible.add(current)
        queue.extend(children_map.get(current, []))
    return accessible


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu đăng nhập để truy cập tài nguyên này.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
        )

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tài khoản không tồn tại hoặc đã bị khóa.",
        )

    perm_rows = (
        db.query(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id == user.role_id)
        .all()
    )
    permissions = {row[0] for row in perm_rows}
    accessible_orgs = compute_accessible_org_ids(db, user.organization_id)
    if user.role.code == "system_admin":
        accessible_orgs = {org.id for org in db.query(Organization).all()}

    return CurrentUser(
        user=user,
        role_code=user.role.code,
        organization_id=user.organization_id,
        permissions=permissions,
        accessible_org_ids=accessible_orgs,
    )


def require_permission(
    db: Session,
    current: CurrentUser,
    perm_code: str,
    *,
    entity_type: str = "system",
    entity_id: str | None = None,
    audit_action: str = "ACCESS_DENIED",
    request: Request | None = None,
) -> None:
    if current.has_permission(perm_code):
        return
    record_audit_log(
        db,
        action=audit_action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=current.organization_id,
        reason=f"Thiếu quyền: {perm_code} (vai trò: {current.role_code})",
        ip_address=request.client.host if request and request.client else None,
    )
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Không có quyền thực hiện thao tác ({perm_code}).",
    )


def assert_org_access(
    db: Session,
    current: CurrentUser,
    target_org_id: uuid.UUID,
    *,
    entity_type: str,
    entity_id: str | None = None,
    audit_action: str = "ORG_ACCESS_DENIED",
    request: Request | None = None,
) -> None:
    if target_org_id in current.accessible_org_ids:
        return
    record_audit_log(
        db,
        action=audit_action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=current.user.id,
        actor_username=current.user.username,
        organization_id=current.organization_id,
        reason=f"Truy cập trái phép ngoài phạm vi đơn vị tới tổ chức {target_org_id}",
        ip_address=request.client.host if request and request.client else None,
    )
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Từ chối truy cập dữ liệu thuộc đơn vị khác.",
    )
