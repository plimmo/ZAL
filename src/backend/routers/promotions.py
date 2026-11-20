from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import PromotionDB
from src.backend.schemas import PromotionResponse

router = APIRouter(prefix="/promotions", tags=["promotions"])


@router.get("", response_model=list[PromotionResponse])
def get_promotions(db: Session = Depends(get_db)):
    """Все активные акции и скидки"""
    return db.query(PromotionDB).filter(PromotionDB.is_active == True).all()
