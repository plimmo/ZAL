from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import NotificationDB
from src.backend.models import UserDB
from src.backend.schemas import NotificationResponse
from src.backend.security import get_current_user

router = APIRouter(tags=["notifications"])


@router.get("/users/me/notifications", response_model=list[NotificationResponse])
def get_notifications(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Уведомления пользователя (новые сначала)"""
    return (
        db.query(NotificationDB)
        .filter(NotificationDB.user_id == user.id)
        .order_by(NotificationDB.created_at.desc())
        .all()
    )


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Отметить уведомление как прочитанное"""
    notif = db.query(NotificationDB).filter(
        NotificationDB.id == notification_id,
        NotificationDB.user_id == user.id,
    ).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")
    notif.is_read = True
    db.commit()
    return {"message": "Уведомление отмечено прочитанным"}
