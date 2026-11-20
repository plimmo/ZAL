from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import UserMembershipDB, MembershipDB, BookingDB, ClassDB

router = APIRouter(tags=["users"])


@router.get("/users/{user_id}/profile")
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    """Профиль: все активные абонементы + записи на занятия"""
    active_ums = db.query(UserMembershipDB).filter(
        UserMembershipDB.user_id == user_id,
        UserMembershipDB.status == "ACTIVE"
    ).all()

    memberships_data = []
    for um in active_ums:
        m = db.query(MembershipDB).filter(MembershipDB.id == um.membership_id).first()
        memberships_data.append({
            "name": m.name if m else "Неизвестный тариф",
            "end_date": um.end_date,
            "discount_applied": float(um.discount_applied or 0)
        })

    user_bookings = db.query(BookingDB).filter(BookingDB.user_id == user_id).all()
    booked_classes = []
    for b in user_bookings:
        c = db.query(ClassDB).filter(ClassDB.id == b.class_id).first()
        if c:
            booked_classes.append(c)
    booked_classes.sort(key=lambda x: x.start_time)

    return {
        "active_memberships": memberships_data,
        "booked_classes": booked_classes
    }
