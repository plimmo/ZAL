from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import ClassDB, BookingDB, UserDB, utcnow
from src.backend.schemas import ClassResponse, BookingRequest
from src.backend.security import get_current_user
from src.backend.entitlements import available_memberships

router = APIRouter(tags=["classes"])


@router.get("/classes", response_model=list[ClassResponse])
def get_classes(db: Session = Depends(get_db)):
    """Расписание всех занятий"""
    return (
        db.query(ClassDB)
        .filter(ClassDB.is_cancelled.is_(False))
        .order_by(ClassDB.start_time)
        .all()
    )


@router.post("/bookings")
def book_class(
    request: BookingRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Запись на занятие"""
    gym_class = db.query(ClassDB).filter(
        ClassDB.id == request.class_id,
        ClassDB.is_cancelled.is_(False),
    ).first()
    if not gym_class:
        raise HTTPException(status_code=404, detail="Занятие не найдено")
    if gym_class.start_time <= utcnow():
        raise HTTPException(status_code=400, detail="Нельзя записаться на прошедшее занятие")

    available = available_memberships(user.id, gym_class.direction_id, db)
    if not available:
        raise HTTPException(status_code=403, detail="Для записи на занятие необходим активный абонемент")
    existing = db.query(BookingDB).filter(
        BookingDB.user_id == user.id,
        BookingDB.class_id == request.class_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Вы уже записаны на это занятие")

    confirmed_count = db.query(BookingDB).filter(
        BookingDB.class_id == request.class_id,
        BookingDB.status == "CONFIRMED"
    ).count()
    if confirmed_count >= gym_class.capacity:
        raise HTTPException(status_code=400, detail="Мест нет — группа заполнена")

    db.add(BookingDB(user_id=user.id, class_id=request.class_id))
    db.commit()
    return {"message": "Успешная запись на занятие"}


@router.delete("/users/me/bookings/{class_id}")
def cancel_booking(
    class_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Отмена записи"""
    booking = db.query(BookingDB).filter(
        BookingDB.user_id == user.id,
        BookingDB.class_id == class_id
    ).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    db.delete(booking)
    db.commit()
    return {"message": "Запись отменена"}
