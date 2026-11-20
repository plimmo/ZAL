from datetime import datetime, timedelta
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import (
    MembershipDB, UserDB, UserMembershipDB,
    PromotionDB, BookingDB, BalanceTransactionDB, UserBalanceDB
)
from src.backend.schemas import MembershipResponse, PurchaseRequest

router = APIRouter(tags=["memberships"])


def _get_or_create_balance(user_id: int, db: Session) -> UserBalanceDB:
    bal = db.query(UserBalanceDB).filter(UserBalanceDB.user_id == user_id).first()
    if not bal:
        bal = UserBalanceDB(user_id=user_id, amount=Decimal("0.00"))
        db.add(bal)
        db.flush()
    return bal


@router.get("/memberships", response_model=list[MembershipResponse])
def get_memberships(db: Session = Depends(get_db)):
    """Все активные абонементы"""
    return db.query(MembershipDB).filter(MembershipDB.is_active == True).all()


@router.post("/purchase")
def purchase_membership(request: PurchaseRequest, db: Session = Depends(get_db)):
    """Оформление абонемента с опциональной скидкой по акции"""
    membership = db.query(MembershipDB).filter(MembershipDB.id == request.membership_id).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Тариф не найден")

    user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    existing_active = db.query(UserMembershipDB).join(MembershipDB).filter(
        UserMembershipDB.user_id == request.user_id,
        UserMembershipDB.status == "ACTIVE",
        MembershipDB.id == request.membership_id
    ).first()
    if existing_active:
        raise HTTPException(
            status_code=400,
            detail=f"Вы уже купили абонемент «{membership.name}»"
        )

    existing = db.query(UserMembershipDB).join(MembershipDB).filter(
        UserMembershipDB.user_id == request.user_id,
        UserMembershipDB.status == "ACTIVE",
        MembershipDB.direction_id == membership.direction_id
    ).first()
    if existing:
        existing.status = "CANCELLED"

    final_price = float(membership.price)
    discount_pct = 0.0

    if request.promo_id:
        promo = db.query(PromotionDB).filter(
            PromotionDB.id == request.promo_id,
            PromotionDB.is_active == True
        ).first()
        if promo:
            if promo.discount_percent:
                discount_pct = float(promo.discount_percent)
                final_price = final_price * (1 - discount_pct / 100)
            elif promo.discount_fixed:
                final_price = max(0, final_price - float(promo.discount_fixed))

    start = datetime.now().date()
    end = start + timedelta(days=membership.duration_days)

    bal = _get_or_create_balance(request.user_id, db)
    if float(bal.amount) < final_price:
        raise HTTPException(
            status_code=402,
            detail=f"Недостаточно средств. Баланс: {float(bal.amount):.2f} руб., нужно: {final_price:.2f} руб."
        )
    bal.amount = Decimal(str(float(bal.amount) - final_price))
    bal.updated_at = datetime.utcnow()
    db.add(BalanceTransactionDB(
        user_id=request.user_id,
        type="purchase",
        amount=Decimal(str(final_price)),
        description=f"Покупка абонемента «{membership.name}»"
    ))

    new_purchase = UserMembershipDB(
        user_id=request.user_id,
        membership_id=membership.id,
        start_date=start,
        end_date=end,
        discount_applied=discount_pct,
        promo_id=request.promo_id
    )
    db.add(new_purchase)
    db.commit()

    return {
        "message": "Абонемент успешно оформлен",
        "end_date": new_purchase.end_date,
        "final_price": round(final_price, 2),
        "discount_applied": discount_pct,
        "balance_left": round(float(bal.amount), 2)
    }


@router.delete("/users/{user_id}/membership")
def cancel_membership(user_id: int, db: Session = Depends(get_db)):
    """Отмена всех активных абонементов, возврат средств и отмена записей"""
    active_list = db.query(UserMembershipDB).filter(
        UserMembershipDB.user_id == user_id,
        UserMembershipDB.status == "ACTIVE"
    ).all()
    if not active_list:
        raise HTTPException(status_code=404, detail="Активный абонемент не найден")

    # Считаем сумму возврата по каждому абонементу
    total_refund = Decimal("0.00")
    bal = _get_or_create_balance(user_id, db)

    for um in active_list:
        membership = db.query(MembershipDB).filter(MembershipDB.id == um.membership_id).first()
        if not membership:
            um.status = "CANCELLED"
            continue

        # Возвращаем стоимость с учётом скидки которая была применена
        paid_price = float(membership.price)
        if um.discount_applied:
            paid_price = paid_price * (1 - float(um.discount_applied) / 100)
        refund = Decimal(str(round(paid_price, 2)))

        total_refund += refund
        um.status = "CANCELLED"

        db.add(BalanceTransactionDB(
            user_id=user_id,
            type="refund",
            amount=refund,
            description=f"Возврат за отменённый абонемент «{membership.name}»"
        ))

    # Зачисляем возврат на баланс
    if total_refund > 0:
        bal.amount = Decimal(str(float(bal.amount) + float(total_refund)))
        bal.updated_at = datetime.utcnow()

    # Отменяем записи на занятия
    future_bookings = db.query(BookingDB).filter(
        BookingDB.user_id == user_id,
        BookingDB.status == "CONFIRMED"
    ).all()
    for booking in future_bookings:
        db.delete(booking)

    db.commit()
    return {
        "message": f"Отменено абонементов: {len(active_list)}, записей: {len(future_bookings)}",
        "refunded": round(float(total_refund), 2),
        "new_balance": round(float(bal.amount), 2)
    }
