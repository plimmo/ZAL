from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.backend.database import get_db
from src.backend.models import (
    BalanceTransactionDB,
    BookingDB,
    ClassDB,
    MembershipDB,
    PromotionDB,
    UserBalanceDB,
    UserDB,
    UserMembershipDB,
    utcnow,
)
from src.backend.schemas import MembershipResponse, PurchaseRequest
from src.backend.entitlements import available_memberships
from src.backend.security import get_current_user

router = APIRouter(tags=["memberships"])


def _get_or_create_balance(user_id: int, db: Session) -> UserBalanceDB:
    bal = db.query(UserBalanceDB).with_for_update().filter(
        UserBalanceDB.user_id == user_id
    ).first()
    if not bal:
        bal = UserBalanceDB(user_id=user_id, amount=Decimal("0.00"))
        db.add(bal)
        db.flush()
    return bal


def _end_of_validity_day(day: date) -> datetime:
    return datetime.combine(day, time.max)


@router.get("/memberships", response_model=list[MembershipResponse])
def get_memberships(db: Session = Depends(get_db)):
    """Все активные абонементы"""
    return db.query(MembershipDB).filter(MembershipDB.is_active.is_(True)).all()


@router.post("/purchase")
def purchase_membership(
    request: PurchaseRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Оформить абонемент или продлить действующий тариф"""
    membership = db.query(MembershipDB).filter(
        MembershipDB.id == request.membership_id,
        MembershipDB.is_active.is_(True),
    ).first()
    if membership is None:
        raise HTTPException(status_code=404, detail="Тариф не найден")

    now = utcnow()
    today = now.date()
    balance = _get_or_create_balance(user.id, db)
    expired = db.query(UserMembershipDB).filter(
        UserMembershipDB.user_id == user.id,
        UserMembershipDB.status == "ACTIVE",
        UserMembershipDB.end_date < now,
    ).all()
    for item in expired:
        item.status = "EXPIRED"

    current_subscriptions = (
        db.query(UserMembershipDB)
        .join(MembershipDB, MembershipDB.id == UserMembershipDB.membership_id)
        .filter(
            UserMembershipDB.user_id == user.id,
            UserMembershipDB.status == "ACTIVE",
            UserMembershipDB.start_date <= today,
            UserMembershipDB.end_date >= now,
            MembershipDB.direction_id == membership.direction_id,
        )
        .order_by(UserMembershipDB.end_date.desc())
        .with_for_update()
        .all()
    )
    if any(item.membership_id != membership.id for item in current_subscriptions):
        raise HTTPException(
            status_code=409,
            detail="В этом направлении уже действует другой тариф",
        )
    existing = current_subscriptions[0] if current_subscriptions else None

    final_price = Decimal(membership.price)
    discount_pct = Decimal("0")
    promo = None
    if request.promo_id is not None:
        promo = db.query(PromotionDB).filter(
            PromotionDB.id == request.promo_id,
            PromotionDB.is_active.is_(True),
        ).first()
        if promo is None:
            raise HTTPException(status_code=400, detail="Акция не найдена или неактивна")
        if promo.valid_from and promo.valid_from > today:
            raise HTTPException(status_code=400, detail="Срок действия акции ещё не начался")
        if promo.valid_until and promo.valid_until < today:
            raise HTTPException(status_code=400, detail="Срок действия акции истёк")
        if promo.discount_percent is not None:
            discount_pct = Decimal(promo.discount_percent)
            if discount_pct < 0 or discount_pct > 100:
                raise HTTPException(status_code=400, detail="Некорректный размер скидки")
            final_price *= (Decimal("100") - discount_pct) / Decimal("100")
        elif promo.discount_fixed is not None:
            fixed_discount = Decimal(promo.discount_fixed)
            if fixed_discount < 0:
                raise HTTPException(status_code=400, detail="Некорректный размер скидки")
            final_price -= fixed_discount
        final_price = max(Decimal("0.00"), final_price).quantize(Decimal("0.01"))

    if balance.amount < final_price:
        raise HTTPException(
            status_code=402,
            detail=f"Недостаточно средств. Баланс: {balance.amount:.2f} руб., "
                   f"нужно: {final_price:.2f} руб.",
        )

    balance.amount -= final_price
    balance.updated_at = now
    db.add(BalanceTransactionDB(
        user_id=user.id,
        type="purchase",
        amount=final_price,
        description=f"Покупка абонемента «{membership.name}»",
    ))

    if existing is not None:
        next_start = existing.end_date.date() + timedelta(days=1)
        next_end = next_start + timedelta(days=membership.duration_days - 1)
        existing.end_date = _end_of_validity_day(next_end)
        existing.price_paid = Decimal(existing.price_paid or 0) + final_price
        if existing.visit_limit is not None and membership.visit_limit is not None:
            existing.visit_limit += membership.visit_limit
        else:
            existing.visit_limit = None
        existing.discount_applied = discount_pct
        existing.promo_id = promo.id if promo else None
        purchase = existing
    else:
        end_day = today + timedelta(days=membership.duration_days - 1)
        purchase = UserMembershipDB(
            user_id=user.id,
            membership_id=membership.id,
            start_date=today,
            end_date=_end_of_validity_day(end_day),
            status="ACTIVE",
            discount_applied=discount_pct,
            promo_id=promo.id if promo else None,
            price_paid=final_price,
            visit_limit=membership.visit_limit,
        )
        db.add(purchase)

    db.commit()
    db.refresh(purchase)
    return {
        "message": "Абонемент оформлен" if existing is None else "Абонемент продлён",
        "end_date": purchase.end_date,
        "final_price": float(final_price),
        "discount_applied": float(discount_pct),
        "balance_left": float(balance.amount),
        "visit_limit": purchase.visit_limit,
    }


@router.delete("/memberships/{user_membership_id}")
def cancel_membership(
    user_membership_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Отменить свой абонемент с возвратом за неиспользованные дни"""
    now = utcnow()
    balance = _get_or_create_balance(user.id, db)
    subscription = db.query(UserMembershipDB).filter(
        UserMembershipDB.id == user_membership_id,
        UserMembershipDB.user_id == user.id,
        UserMembershipDB.status == "ACTIVE",
    ).with_for_update().first()
    if subscription is None:
        raise HTTPException(status_code=404, detail="Активный абонемент не найден")

    total_days = max(1, (subscription.end_date.date() - subscription.start_date).days + 1)
    remaining_days = max(0, (subscription.end_date.date() - now.date()).days + 1)
    refund = (
        Decimal(subscription.price_paid or 0)
        * Decimal(remaining_days)
        / Decimal(total_days)
    ).quantize(Decimal("0.01"))

    subscription.status = "CANCELLED"
    future_bookings = (
        db.query(BookingDB)
        .join(ClassDB, ClassDB.id == BookingDB.class_id)
        .filter(
            BookingDB.user_id == user.id,
            BookingDB.status == "CONFIRMED",
            ClassDB.start_time > now,
        )
        .all()
    )
    cancelled_bookings = 0
    for booking in future_bookings:
        gym_class = db.query(ClassDB).filter(ClassDB.id == booking.class_id).first()
        if gym_class and not available_memberships(
            user.id,
            gym_class.direction_id,
            db,
            now,
        ):
            db.delete(booking)
            cancelled_bookings += 1

    membership = db.query(MembershipDB).filter(
        MembershipDB.id == subscription.membership_id
    ).first()
    if refund > 0:
        balance.amount += refund
        balance.updated_at = now
        db.add(BalanceTransactionDB(
            user_id=user.id,
            type="refund",
            amount=refund,
            description=(
                f"Возврат за абонемент «{membership.name}»"
                if membership else "Возврат за абонемент"
            ),
        ))

    db.commit()
    return {
        "message": "Абонемент отменён",
        "refunded": float(refund),
        "new_balance": float(balance.amount),
        "cancelled_bookings": cancelled_bookings,
    }
