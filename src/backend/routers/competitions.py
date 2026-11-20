from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import CompetitionDB, CompetitionRegistrationDB, UserDB
from src.backend.schemas import CompetitionResponse, CompetitionRegisterRequest

router = APIRouter(prefix="/competitions", tags=["competitions"])


@router.get("", response_model=list[CompetitionResponse])
def get_competitions(db: Session = Depends(get_db)):
    """Все соревнования (ближайшие сначала)"""
    rows = db.query(CompetitionDB).order_by(CompetitionDB.event_date).all()
    return [CompetitionResponse.from_orm_obj(r) for r in rows]


@router.post("/register")
def register_for_competition(request: CompetitionRegisterRequest, db: Session = Depends(get_db)):
    """Регистрация на соревнование"""
    comp = db.query(CompetitionDB).filter(CompetitionDB.id == request.competition_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Соревнование не найдено")
    if not comp.is_open:
        raise HTTPException(status_code=400, detail="Регистрация на это соревнование закрыта")

    user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    existing = db.query(CompetitionRegistrationDB).filter(
        CompetitionRegistrationDB.competition_id == request.competition_id,
        CompetitionRegistrationDB.user_id == request.user_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Вы уже зарегистрированы")

    db.add(CompetitionRegistrationDB(
        competition_id=request.competition_id,
        user_id=request.user_id
    ))
    db.commit()
    return {"message": f"Вы зарегистрированы на соревнование «{comp.name}»"}
