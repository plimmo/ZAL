from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import NotificationDB
from src.backend.schemas import NotificationResponse

router = APIRouter(tags=["notifications"])


@router.get("/users/{user_id}/notifications", response_model=list[NotificationResponse])
def get_notifications(user_id: int, db: Session = Depends(get_db)):
    """Уведомления пользователя (новые сначала)"""
    return (
        db.query(NotificationDB)
        .filter(NotificationDB.user_id == user_id)
        .order_by(NotificationDB.created_at.desc())
        .all()
    )


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, db: Session = Depends(get_db)):
    """Отметить уведомление как прочитанное"""
    notif = db.query(NotificationDB).filter(NotificationDB.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")
    notif.is_read = True
    db.commit()
    return {"message": "Уведомление отмечено прочитанным"}
