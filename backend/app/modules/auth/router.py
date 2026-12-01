from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token, verify_password
from app.models.entities import AdministrativeArea, Organization, Permission, RolePermission, User
from app.modules.auth.deps import CurrentUser, get_current_user
from app.schemas.common import LoginRequest, LoginResponse, UserSummary

router = APIRouter(tags=["Xác thực & Tổ chức"])


def _build_user_summary(db: Session, user: User) -> UserSummary:
    settings = get_settings()
    perm_rows = (
        db.query(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id == user.role_id)
        .all()
    )
    return UserSummary(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        email=user.email,
        role_code=user.role.code,
        role_name=user.role.name,
        organization_id=user.organization_id,
        organization_name=user.organization.name,
        permissions=sorted([r[0] for r in perm_rows]),
        demo_mode=settings.DEMO_MODE,
    )


@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            action="LOGIN_FAILED",
            entity_type="user",
            actor_username=payload.username,
            reason="Sai tên đăng nhập hoặc mật khẩu",
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không đúng.",
        )

    token = create_access_token(
        user_id=str(user.id),
        username=user.username,
        role_code=user.role.code,
        organization_id=str(user.organization_id),
    )
    record_audit_log(
        db,
        action="LOGIN_SUCCESS",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_username=user.username,
        organization_id=user.organization_id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return LoginResponse(access_token=token, user=_build_user_summary(db, user))


@router.get("/auth/me", response_model=UserSummary)
def get_me(current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_user_summary(db, current.user)


@router.get("/organizations")
def list_organizations(current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    orgs = db.query(Organization).order_by(Organization.level, Organization.name).all()
    return [
        {
            "id": str(o.id),
            "code": o.code,
            "name": o.name,
            "level": o.level,
            "parent_id": str(o.parent_id) if o.parent_id else None,
            "accessible": o.id in current.accessible_org_ids,
        }
        for o in orgs
    ]


@router.get("/administrative-areas")
def list_administrative_areas(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    areas = db.query(AdministrativeArea).order_by(AdministrativeArea.level, AdministrativeArea.name).all()
    return [
        {
            "id": str(a.id),
            "code": a.code,
            "name": a.name,
            "level": a.level,
            "parent_id": str(a.parent_id) if a.parent_id else None,
            "organization_id": str(a.organization_id) if a.organization_id else None,
            "centroid_lat": a.centroid_lat,
            "centroid_lon": a.centroid_lon,
            "geojson_boundary": a.geojson_boundary,
        }
        for a in areas
    ]
