from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import TrainerDB
from src.backend.schemas import TrainerResponse

router = APIRouter(prefix="/trainers", tags=["trainers"])


@router.get("", response_model=list[TrainerResponse])
def get_trainers(db: Session = Depends(get_db)):
    """Список всех активных тренеров"""
    return db.query(TrainerDB).filter(TrainerDB.is_active == True).all()


@router.get("/{trainer_id}", response_model=TrainerResponse)
def get_trainer(trainer_id: int, db: Session = Depends(get_db)):
    """Профиль тренера по ID"""
    trainer = db.query(TrainerDB).filter(
        TrainerDB.id == trainer_id,
        TrainerDB.is_active.is_(True),
    ).first()
    if not trainer:
        raise HTTPException(status_code=404, detail="Тренер не найден")
    return trainer
