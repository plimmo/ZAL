from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import TrialRequestDB, UserDB
from src.backend.schemas import TrialRequest
from src.backend.security import require_admin

router = APIRouter(prefix="/trial", tags=["trial"])


@router.post("")
def create_trial_request(request: TrialRequest, db: Session = Depends(get_db)):
    """Заявка на пробное занятие (300 руб.)"""
    desired = None
    if request.desired_date:
        try:
            desired = datetime.strptime(request.desired_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Формат даты: YYYY-MM-DD")

    db.add(TrialRequestDB(
        first_name=request.first_name,
        last_name=request.last_name,
        phone_number=request.phone_number,
        email=request.email,
        direction_id=request.direction_id,
        desired_date=desired,
        price=Decimal("300.00")
    ))
    db.commit()
    return {"message": "Заявка на пробное занятие принята", "price": 300.00, "status": "PENDING"}


@router.get("")
def get_trial_requests(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    """Список заявок на пробные занятия (для администратора)"""
    trials = db.query(TrialRequestDB).order_by(TrialRequestDB.created_at.desc()).all()
    return [
        {
            "id": t.id,
            "first_name": t.first_name,
            "last_name": t.last_name,
            "phone_number": t.phone_number,
            "direction_id": t.direction_id,
            "desired_date": str(t.desired_date) if t.desired_date else None,
            "price": float(t.price),
            "status": t.status,
            "created_at": t.created_at
        }
        for t in trials
    ]
