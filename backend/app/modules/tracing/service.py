import uuid
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.timezone import ensure_utc, format_vn_iso, now_utc, vn_end_of_day_after
from app.models.entities import Case, ContactFollowup, Exposure, Outbreak


def sync_followup_for_verified_exposure(
    db: Session,
    exposure: Exposure,
    *,
    actor_user_id: uuid.UUID | None = None,
    actor_username: str | None = None,
) -> ContactFollowup | None:
    """Create or update 21-day contact follow-up ONLY when an exposure is verified."""
    if exposure.verification_status != "verified":
        return None

    # Do not create a contact follow-up if the target already has a case in this outbreak
    existing_case = (
        db.query(Case)
        .filter(
            Case.person_id == exposure.target_person_id,
            Case.outbreak_id == exposure.outbreak_id,
            Case.classification != "discarded",
        )
        .first()
    )
    if existing_case:
        return None

    outbreak = db.query(Outbreak).filter(Outbreak.id == exposure.outbreak_id).first()
    if not outbreak:
        return None
    rule = outbreak.active_rule_version
    duration_days = rule.followup_duration_days if rule else 21

    exp_time = ensure_utc(exposure.exposure_end_at or exposure.exposure_start_at or now_utc())
    new_end_at = vn_end_of_day_after(exp_time, duration_days)

    followup = (
        db.query(ContactFollowup)
        .filter(
            ContactFollowup.person_id == exposure.target_person_id,
            ContactFollowup.outbreak_id == exposure.outbreak_id,
        )
        .first()
    )
    if not followup:
        followup = ContactFollowup(
            id=uuid.uuid4(),
            person_id=exposure.target_person_id,
            outbreak_id=exposure.outbreak_id,
            disease_id=exposure.disease_id,
            organization_id=outbreak.organization_id,
            primary_exposure_id=exposure.id,
            monitoring_status="active",
            last_exposure_at=exp_time,
            monitoring_start_at=exp_time,
            monitoring_end_at=new_end_at,
            preventive_review_status="pending",
            rule_version_id=exposure.rule_version_id,
            created_at=now_utc(),
            updated_at=now_utc(),
        )
        db.add(followup)
        record_audit_log(
            db,
            action="FOLLOWUP_CREATED",
            entity_type="contact_followup",
            entity_id=followup.id,
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            organization_id=outbreak.organization_id,
            after_state={
                "person_id": str(followup.person_id),
                "monitoring_end_at": format_vn_iso(new_end_at),
                "duration_days": duration_days,
            },
        )
        return followup

    existing_last = ensure_utc(followup.last_exposure_at)
    if exp_time > existing_last:
        before_end = format_vn_iso(followup.monitoring_end_at)
        followup.last_exposure_at = exp_time
        followup.monitoring_end_at = new_end_at
        followup.primary_exposure_id = exposure.id
        followup.rule_version_id = exposure.rule_version_id
        followup.updated_at = now_utc()
        if followup.monitoring_status == "completed":
            followup.monitoring_status = "active"
        record_audit_log(
            db,
            action="FOLLOWUP_DEADLINE_RECALCULATED",
            entity_type="contact_followup",
            entity_id=followup.id,
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            organization_id=followup.organization_id,
            before_state={"last_exposure_at": format_vn_iso(existing_last), "monitoring_end_at": before_end},
            after_state={"last_exposure_at": format_vn_iso(exp_time), "monitoring_end_at": format_vn_iso(new_end_at)},
            reason="Phát hiện phơi nhiễm hợp lệ mới muộn hơn, đặt lại hạn theo dõi",
        )
    return followup
