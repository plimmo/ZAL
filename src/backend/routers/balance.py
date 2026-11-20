from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import UserDB, UserBalanceDB, BalanceTransactionDB
from src.backend.schemas import BalanceResponse, TransactionResponse, TopUpRequest

router = APIRouter(tags=["balance"])


def _get_or_create_balance(user_id: int, db: Session) -> UserBalanceDB:
    bal = db.query(UserBalanceDB).filter(UserBalanceDB.user_id == user_id).first()
    if not bal:
        bal = UserBalanceDB(user_id=user_id, amount=Decimal("0.00"))
        db.add(bal)
        db.flush()
    return bal


@router.get("/users/{user_id}/balance", response_model=BalanceResponse)
def get_balance(user_id: int, db: Session = Depends(get_db)):
    """Текущий баланс пользователя"""
    bal = _get_or_create_balance(user_id, db)
    db.commit()
    return bal


@router.post("/users/{user_id}/balance/topup")
def top_up_balance(user_id: int, request: TopUpRequest, db: Session = Depends(get_db)):
    """Пополнение баланса"""
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="Сумма пополнения должна быть больше нуля")
    if request.amount > 100_000:
        raise HTTPException(status_code=400, detail="Максимальная сумма пополнения: 100 000 руб.")

    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    bal = _get_or_create_balance(user_id, db)
    bal.amount = Decimal(str(float(bal.amount) + request.amount))
    bal.updated_at = datetime.utcnow()
    db.add(BalanceTransactionDB(
        user_id=user_id,
        type="topup",
        amount=Decimal(str(request.amount)),
        description="Пополнение баланса"
    ))
    db.commit()
    return {
        "message": f"Баланс пополнен на {request.amount:.2f} руб.",
        "new_balance": round(float(bal.amount), 2)
    }


@router.get("/users/{user_id}/balance/transactions", response_model=list[TransactionResponse])
def get_transactions(user_id: int, db: Session = Depends(get_db)):
    """История транзакций пользователя"""
    return (
        db.query(BalanceTransactionDB)
        .filter(BalanceTransactionDB.user_id == user_id)
        .order_by(BalanceTransactionDB.created_at.desc())
        .all()
    )
