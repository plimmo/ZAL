from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import CompetitionDB, CompetitionRegistrationDB, UserDB
from src.backend.schemas import CompetitionResponse, CompetitionRegisterRequest
from src.backend.security import get_current_user

router = APIRouter(prefix="/competitions", tags=["competitions"])


@router.get("", response_model=list[CompetitionResponse])
def get_competitions(db: Session = Depends(get_db)):
    """Активные соревнования (ближайшие сначала)"""
    rows = (
        db.query(CompetitionDB)
        .filter(CompetitionDB.is_active.is_(True))
        .order_by(CompetitionDB.event_date)
        .all()
    )
    return [CompetitionResponse.from_orm_obj(r) for r in rows]


@router.post("/register")
def register_for_competition(
    request: CompetitionRegisterRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Регистрация на соревнование"""
    comp = db.query(CompetitionDB).filter(CompetitionDB.id == request.competition_id).first()
    if not comp or not comp.is_active:
        raise HTTPException(status_code=404, detail="Соревнование не найдено")
    if not comp.is_open:
        raise HTTPException(status_code=400, detail="Регистрация на это соревнование закрыта")

    existing = db.query(CompetitionRegistrationDB).filter(
        CompetitionRegistrationDB.competition_id == request.competition_id,
        CompetitionRegistrationDB.user_id == user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Вы уже зарегистрированы")

    db.add(CompetitionRegistrationDB(
        competition_id=request.competition_id,
        user_id=user.id
    ))
    db.commit()
    return {"message": f"Вы зарегистрированы на соревнование «{comp.name}»"}
