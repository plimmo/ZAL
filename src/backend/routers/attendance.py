from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import AttendanceDB, UserDB, ClassDB, utcnow
from src.backend.schemas import AttendanceResponse, CheckInRequest
from src.backend.security import get_current_user, require_staff
from src.backend.entitlements import available_memberships

router = APIRouter(tags=["attendance"])


@router.post("/attendance/checkin")
def check_in(
    request: CheckInRequest,
    db: Session = Depends(get_db),
    staff: UserDB = Depends(require_staff),
):
    """Сотрудник отмечает фактическое посещение клиента"""
    user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Пользователь заблокирован")

    gym_class = None
    if request.class_id is not None:
        gym_class = db.query(ClassDB).filter(
            ClassDB.id == request.class_id,
            ClassDB.is_cancelled.is_(False),
        ).first()
        if gym_class is None:
            raise HTTPException(status_code=404, detail="Занятие не найдено")

    now = utcnow()
    entitlements = available_memberships(
        user.id,
        gym_class.direction_id if gym_class else 14,
        db,
        now,
        lock_rows=True,
    )
    if db.query(AttendanceDB).filter(
        AttendanceDB.user_id == user.id,
        AttendanceDB.class_id == request.class_id,
        AttendanceDB.check_in_time >= now.replace(hour=0, minute=0, second=0, microsecond=0),
    ).first():
        raise HTTPException(status_code=409, detail="Посещение уже отмечено сегодня")
    if not entitlements:
        raise HTTPException(
            status_code=403,
            detail="Нет действующего абонемента или закончились посещения",
        )

    record = AttendanceDB(
        user_id=user.id,
        class_id=request.class_id,
        user_membership_id=entitlements[0].id,
        check_in_time=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"message": "Чек-ин выполнен", "check_in_time": record.check_in_time}


@router.get("/users/me/attendance", response_model=list[AttendanceResponse])
def get_attendance(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """История посещений пользователя"""
    return (
        db.query(AttendanceDB)
        .filter(AttendanceDB.user_id == user.id)
        .order_by(AttendanceDB.check_in_time.desc())
        .all()
    )
