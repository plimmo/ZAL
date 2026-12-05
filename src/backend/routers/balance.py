from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import UserDB, UserBalanceDB, BalanceTransactionDB, utcnow
from src.backend.schemas import BalanceResponse, TransactionResponse, TopUpRequest
from src.backend.security import get_current_user, require_admin

router = APIRouter(tags=["balance"])


def _get_or_create_balance(user_id: int, db: Session) -> UserBalanceDB:
    bal = db.query(UserBalanceDB).with_for_update().filter(
        UserBalanceDB.user_id == user_id
    ).first()
    if not bal:
        bal = UserBalanceDB(user_id=user_id, amount=Decimal("0.00"))
        db.add(bal)
        db.flush()
    return bal


@router.get("/users/me/balance", response_model=BalanceResponse)
def get_balance(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Текущий баланс пользователя"""
    bal = _get_or_create_balance(user.id, db)
    db.commit()
    return bal


@router.post("/admin/users/{user_id}/balance/topup")
def top_up_balance(
    user_id: int,
    request: TopUpRequest,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    """Администратор корректирует баланс; клиентское пополнение требует платёжного шлюза"""
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    bal = _get_or_create_balance(user_id, db)
    amount = Decimal(str(request.amount)).quantize(Decimal("0.01"))
    bal.amount += amount
    bal.updated_at = utcnow()
    db.add(BalanceTransactionDB(
        user_id=user_id,
        type="topup",
        amount=amount,
        description="Корректировка баланса администратором",
    ))
    db.commit()
    return {
        "message": f"Баланс пополнен на {amount:.2f} руб.",
        "new_balance": round(float(bal.amount), 2)
    }


@router.get("/users/me/balance/transactions", response_model=list[TransactionResponse])
def get_transactions(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """История транзакций пользователя"""
    return (
        db.query(BalanceTransactionDB)
        .filter(BalanceTransactionDB.user_id == user.id)
        .order_by(BalanceTransactionDB.created_at.desc())
        .all()
    )
