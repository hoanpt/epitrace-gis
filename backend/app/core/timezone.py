from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
UTC_TZ = timezone.utc


def now_utc() -> datetime:
    return datetime.now(UTC_TZ)


def now_vn() -> datetime:
    return datetime.now(VN_TZ)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Treat naive timestamps from local input as Asia/Ho_Chi_Minh before converting to UTC
        return dt.replace(tzinfo=VN_TZ).astimezone(UTC_TZ)
    return dt.astimezone(UTC_TZ)


def to_vn(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC_TZ).astimezone(VN_TZ)
    return dt.astimezone(VN_TZ)


def format_vn_iso(dt: datetime | None) -> str | None:
    vn_dt = to_vn(dt)
    return vn_dt.isoformat() if vn_dt else None


def vn_end_of_day_after(anchor_dt: datetime, days: int) -> datetime:
    """Compute monitoring deadline aligned to end-of-day (23:59:59) in Asia/Ho_Chi_Minh."""
    vn_anchor = to_vn(anchor_dt)
    target_date = (vn_anchor + timedelta(days=days)).date()
    vn_deadline = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59, tzinfo=VN_TZ)
    return vn_deadline.astimezone(UTC_TZ)
