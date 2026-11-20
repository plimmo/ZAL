from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import AttendanceDB, UserDB
from src.backend.schemas import AttendanceResponse, CheckInRequest

router = APIRouter(tags=["attendance"])


@router.post("/attendance/checkin")
def check_in(request: CheckInRequest, db: Session = Depends(get_db)):
    """Отметить приход в зал"""
    user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    record = AttendanceDB(user_id=request.user_id, class_id=request.class_id)
    db.add(record)
    db.commit()
    return {"message": "Чек-ин выполнен", "check_in_time": record.check_in_time}


@router.get("/users/{user_id}/attendance", response_model=list[AttendanceResponse])
def get_attendance(user_id: int, db: Session = Depends(get_db)):
    """История посещений пользователя"""
    return (
        db.query(AttendanceDB)
        .filter(AttendanceDB.user_id == user_id)
        .order_by(AttendanceDB.check_in_time.desc())
        .all()
    )
