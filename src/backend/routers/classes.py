from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import ClassDB, BookingDB, UserMembershipDB, MembershipDB, DirectionDB
from src.backend.schemas import ClassResponse, BookingRequest

router = APIRouter(tags=["classes"])

# ID направлений с открытым доступом
FREE_DIRECTIONS = {14, 12}  # Свободное посещение, Персональная тренировка


@router.get("/classes", response_model=list[ClassResponse])
def get_classes(db: Session = Depends(get_db)):
    """Расписание всех занятий"""
    return db.query(ClassDB).order_by(ClassDB.start_time).all()


@router.post("/bookings")
def book_class(request: BookingRequest, db: Session = Depends(get_db)):
    """Запись на занятие"""
    gym_class = db.query(ClassDB).filter(ClassDB.id == request.class_id).first()
    if not gym_class:
        raise HTTPException(status_code=404, detail="Занятие не найдено")

    active_memberships = db.query(UserMembershipDB).filter(
        UserMembershipDB.user_id == request.user_id,
        UserMembershipDB.status == "ACTIVE"
    ).all()
    if not active_memberships:
        raise HTTPException(status_code=403, detail="Для записи на занятие необходим активный абонемент")

    has_access = False
    for um in active_memberships:
        m = db.query(MembershipDB).filter(MembershipDB.id == um.membership_id).first()
        if not m:
            continue
        if m.direction_id in FREE_DIRECTIONS or m.direction_id == gym_class.direction_id:
            has_access = True
            break

    if not has_access:
        direction = db.query(DirectionDB).filter(DirectionDB.id == gym_class.direction_id).first()
        dir_name = direction.name if direction else "это направление"
        raise HTTPException(
            status_code=403,
            detail=f"У вас нет абонемента на «{dir_name}». Купите подходящий тариф."
        )

    existing = db.query(BookingDB).filter(
        BookingDB.user_id == request.user_id,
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

    db.add(BookingDB(user_id=request.user_id, class_id=request.class_id))
    db.commit()
    return {"message": "Успешная запись на занятие"}


@router.delete("/users/{user_id}/bookings/{class_id}")
def cancel_booking(user_id: int, class_id: int, db: Session = Depends(get_db)):
    """Отмена записи"""
    booking = db.query(BookingDB).filter(
        BookingDB.user_id == user_id,
        BookingDB.class_id == class_id
    ).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    db.delete(booking)
    db.commit()
    return {"message": "Запись отменена"}
