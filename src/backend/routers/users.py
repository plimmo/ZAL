from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import (
    UserDB, UserMembershipDB, MembershipDB, BookingDB, ClassDB, AttendanceDB, utcnow
)
from src.backend.security import get_current_user
from src.backend.entitlements import membership_usage

router = APIRouter(tags=["users"])


@router.get("/users/me/profile")
def get_user_profile(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Профиль: все активные абонементы + записи на занятия"""
    now = utcnow()
    active_ums = db.query(UserMembershipDB).filter(
        UserMembershipDB.user_id == user.id,
        UserMembershipDB.status == "ACTIVE",
        UserMembershipDB.start_date <= now.date(),
        UserMembershipDB.end_date >= now,
    ).all()

    memberships_data = []
    for um in active_ums:
        m = db.query(MembershipDB).filter(MembershipDB.id == um.membership_id).first()
        used, remaining = membership_usage(db, um)
        memberships_data.append({
            "name": m.name if m else "Неизвестный тариф",
            "end_date": um.end_date,
            "discount_applied": float(um.discount_applied or 0),
            "user_membership_id": um.id,
            "visit_limit": um.visit_limit,
            "visits_used": used,
            "visits_remaining": remaining,
        })

    user_bookings = db.query(BookingDB).filter(
        BookingDB.user_id == user.id,
        BookingDB.status == "CONFIRMED",
    ).all()
    booked_classes = []
    for b in user_bookings:
        c = db.query(ClassDB).filter(ClassDB.id == b.class_id).first()
        if c and not c.is_cancelled and c.start_time >= now:
            booked_classes.append(c)
    booked_classes.sort(key=lambda x: x.start_time)
    attended_count = db.query(AttendanceDB).filter(
        AttendanceDB.user_id == user.id
    ).count()

    return {
        "active_memberships": memberships_data,
        "booked_classes": booked_classes,
        "attended_count": attended_count,
    }
