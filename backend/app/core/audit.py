import uuid
from typing import Any
from sqlalchemy.orm import Session

from app.models.entities import AuditLog
from app.core.timezone import now_utc


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: str | uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_username: str | None = None,
    organization_id: uuid.UUID | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    reason: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        id=uuid.uuid4(),
        actor_user_id=actor_user_id,
        actor_username=actor_username,
        organization_id=organization_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        before_state=before_state,
        after_state=after_state,
        reason=reason,
        ip_address=ip_address,
        created_at=now_utc(),
    )
    db.add(entry)
    return entry
