from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import DirectionDB
from src.backend.schemas import DirectionResponse

router = APIRouter(prefix="/directions", tags=["directions"])


@router.get("", response_model=list[DirectionResponse])
def get_directions(db: Session = Depends(get_db)):
    """Все направления зала"""
    return (
        db.query(DirectionDB)
        .filter(DirectionDB.is_active.is_(True))
        .order_by(DirectionDB.name)
        .all()
    )
