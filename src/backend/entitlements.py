from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.backend.models import AttendanceDB, MembershipDB, UserMembershipDB, utcnow

FREE_DIRECTIONS = {12, 14}


def available_memberships(
    user_id: int,
    direction_id: int | None,
    db: Session,
    now: datetime | None = None,
    lock_rows: bool = False,
) -> list[UserMembershipDB]:
    now = now or utcnow()
    query = (
        db.query(UserMembershipDB)
        .join(MembershipDB, MembershipDB.id == UserMembershipDB.membership_id)
        .filter(
            UserMembershipDB.user_id == user_id,
            UserMembershipDB.status == "ACTIVE",
            UserMembershipDB.start_date <= now.date(),
            UserMembershipDB.end_date >= now,
        )
    )
    if direction_id is not None:
        query = query.filter(
            (MembershipDB.direction_id == direction_id)
            | (MembershipDB.direction_id.in_(FREE_DIRECTIONS))
        )

    if lock_rows:
        query = query.with_for_update()
    memberships = query.order_by(UserMembershipDB.end_date.asc()).all()
    return [
        item for item in memberships
        if item.visit_limit is None or _visits_used(db, item.id) < item.visit_limit
    ]


def _visits_used(db: Session, user_membership_id: int) -> int:
    return db.query(func.count(AttendanceDB.id)).filter(
        AttendanceDB.user_membership_id == user_membership_id
    ).scalar() or 0


def membership_usage(db: Session, item: UserMembershipDB) -> tuple[int, int | None]:
    used = _visits_used(db, item.id)
    remaining = None if item.visit_limit is None else max(0, item.visit_limit - used)
    return used, remaining
