from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from src.backend.database import get_db
from src.backend.models import (
    AttendanceDB,
    BookingDB,
    ClassDB,
    CompetitionDB,
    CompetitionRegistrationDB,
    DirectionDB,
    MembershipDB,
    PromotionDB,
    TrainerDB,
    TrialRequestDB,
    UserDB,
    UserMembershipDB,
    UserMembershipDB,
)
from src.backend.security import require_admin

router = APIRouter(prefix="/admin", tags=["admin"])


class DirectionInput(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None
    icon: Optional[str] = Field(default=None, max_length=50)
    color: Optional[str] = Field(default=None, max_length=20)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Название не может быть пустым")
        return value


class TrainerCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    specialization: Optional[str] = None
    bio: Optional[str] = None
    photo_url: Optional[str] = Field(default=None, max_length=255)
    user_id: Optional[int] = Field(default=None, ge=1)

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_required_names(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Имя и фамилия не могут быть пустыми")
        return value


class TrainerUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    specialization: Optional[str] = None
    bio: Optional[str] = None
    photo_url: Optional[str] = Field(default=None, max_length=255)
    user_id: Optional[int] = Field(default=None, ge=1)
    is_active: Optional[bool] = None

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_optional_names(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Имя и фамилия не могут быть пустыми")
        return value


class ClassCreate(BaseModel):
    class_name: str = Field(min_length=1, max_length=100)
    instructor_name: Optional[str] = Field(default=None, max_length=100)
    trainer_id: Optional[int] = Field(default=None, ge=1)
    direction_id: Optional[int] = Field(default=None, ge=1)
    start_time: datetime
    end_time: datetime
    capacity: int = Field(ge=1, le=500)
    room: str = Field(min_length=1, max_length=50)

    @field_validator("class_name", "room")
    @classmethod
    def clean_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не может быть пустым")
        return value

    @field_validator("instructor_name")
    @classmethod
    def clean_instructor(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value and value.strip() else None


class ClassUpdate(BaseModel):
    class_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    instructor_name: Optional[str] = Field(default=None, max_length=100)
    trainer_id: Optional[int] = Field(default=None, ge=1)
    direction_id: Optional[int] = Field(default=None, ge=1)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    capacity: Optional[int] = Field(default=None, ge=1, le=500)
    room: Optional[str] = Field(default=None, min_length=1, max_length=50)
    is_cancelled: Optional[bool] = None

    @field_validator("class_name", "room")
    @classmethod
    def clean_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Поле не может быть пустым")
        return value

    @field_validator("instructor_name")
    @classmethod
    def clean_optional_instructor(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value and value.strip() else None


class MembershipInput(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None
    duration_days: Optional[int] = Field(default=None, ge=1, le=3650)
    price: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    direction_id: Optional[int] = Field(default=None, ge=1)
    visit_limit: Optional[int] = Field(default=None, ge=1, le=100_000)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_membership_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Название не может быть пустым")
        return value


class PromotionInput(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = None
    discount_percent: Optional[float] = Field(default=None, ge=0, le=100)
    discount_fixed: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    promo_type: Optional[str] = Field(default=None, min_length=1, max_length=50)
    is_active: Optional[bool] = None
    valid_from: Optional[date] = None
    valid_until: Optional[date] = None

    @field_validator("name", "promo_type")
    @classmethod
    def clean_optional_promotion_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Поле не может быть пустым")
        return value

    @model_validator(mode="after")
    def validate_discount(self):
        if (
            self.discount_percent is not None
            and self.discount_fixed is not None
            and self.discount_percent > 0
            and self.discount_fixed > 0
        ):
            raise ValueError("Укажите процентную или фиксированную скидку")
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("Дата окончания акции раньше даты начала")
        return self


class CompetitionInput(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = None
    direction_id: Optional[int] = Field(default=None, ge=1)
    event_date: Optional[date] = None
    location: Optional[str] = Field(default=None, max_length=255)
    is_open: Optional[bool] = None
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_competition_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Название не может быть пустым")
        return value


class UserRoleInput(BaseModel):
    role: str

    @field_validator("role")
    @classmethod
    def allowed_role(cls, value: str) -> str:
        if value not in {"client", "trainer"}:
            raise ValueError("Можно назначить только роль client или trainer")
        return value


class UserBlockInput(BaseModel):
    blocked: bool
    reason: Optional[str] = Field(default=None, max_length=500)


class TrialStatusInput(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def allowed_status(cls, value: str) -> str:
        if value not in {"PENDING", "CONFIRMED", "COMPLETED", "CANCELLED"}:
            raise ValueError("Недопустимый статус заявки")
        return value


def _validate_direction(db: Session, direction_id: Optional[int]) -> None:
    if direction_id is not None and not db.query(DirectionDB).filter(
        DirectionDB.id == direction_id,
        DirectionDB.is_active.is_(True),
    ).first():
        raise HTTPException(status_code=400, detail="Направление не найдено или архивировано")


def _trainer(db: Session, trainer_id: Optional[int]) -> Optional[TrainerDB]:
    if trainer_id is None:
        return None
    trainer = db.query(TrainerDB).filter(
        TrainerDB.id == trainer_id,
        TrainerDB.is_active.is_(True),
    ).first()
    if trainer is None:
        raise HTTPException(status_code=400, detail="Тренер не найден или уволен")
    return trainer


def _trainer_payload(trainer: TrainerDB) -> dict:
    return {
        "id": trainer.id,
        "user_id": trainer.user_id,
        "first_name": trainer.first_name,
        "last_name": trainer.last_name,
        "specialization": trainer.specialization,
        "bio": trainer.bio,
        "photo_url": trainer.photo_url,
        "is_active": trainer.is_active,
    }


def _class_payload(item: ClassDB) -> dict:
    return {
        "id": item.id,
        "class_name": item.class_name,
        "instructor_name": item.instructor_name,
        "trainer_id": item.trainer_id,
        "direction_id": item.direction_id,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "schedule": item.schedule,
        "capacity": item.capacity,
        "room": item.room,
        "is_cancelled": item.is_cancelled,
    }


def _validate_promotion_values(values: dict, existing: Optional[PromotionDB] = None) -> None:
    valid_from = values.get("valid_from", existing.valid_from if existing else None)
    valid_until = values.get("valid_until", existing.valid_until if existing else None)
    if valid_from and valid_until and valid_until < valid_from:
        raise HTTPException(status_code=422, detail="Дата окончания акции раньше даты начала")

    percent = values.get("discount_percent", existing.discount_percent if existing else None)
    fixed = values.get("discount_fixed", existing.discount_fixed if existing else None)
    if percent is not None and fixed is not None and percent > 0 and fixed > 0:
        raise HTTPException(
            status_code=422,
            detail="Укажите процентную или фиксированную скидку, но не обе сразу",
        )


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    users = db.query(UserDB).order_by(UserDB.id).all()
    return [
        {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "phone_number": user.phone_number,
            "email": user.email,
            "role": user.role,
            "is_blocked": user.is_blocked,
            "blocked_reason": user.blocked_reason,
        }
        for user in users
    ]


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    request: UserRoleInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Изменение роли администратора запрещено")
    if request.role == "trainer":
        active_profile = db.query(TrainerDB).filter(
            TrainerDB.user_id == user.id,
            TrainerDB.is_active.is_(True),
        ).first()
        if active_profile is None:
            raise HTTPException(
                status_code=400,
                detail="Сначала создайте активный профиль тренера",
            )
    elif user.role == "trainer":
        trainers = db.query(TrainerDB).filter(
            TrainerDB.user_id == user.id,
            TrainerDB.is_active.is_(True),
        ).all()
        for trainer in trainers:
            trainer.is_active = False

    user.role = request.role
    db.commit()
    return {"id": user.id, "role": user.role}


@router.patch("/users/{user_id}/block")
def set_user_blocked(
    user_id: int,
    request: UserBlockInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if user.id == admin.id or user.role == "admin":
        raise HTTPException(status_code=403, detail="Нельзя блокировать учетную запись администратора")
    user.is_blocked = request.blocked
    user.blocked_reason = request.reason.strip() if request.blocked and request.reason else None
    db.commit()
    return {"id": user.id, "is_blocked": user.is_blocked}


@router.get("/trainers")
def list_trainers(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return [
        _trainer_payload(item)
        for item in db.query(TrainerDB).order_by(TrainerDB.id).all()
    ]


@router.post("/trainers", status_code=201)
def create_trainer(
    request: TrainerCreate,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    linked_user = None
    if request.user_id is not None:
        linked_user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
        if linked_user is None or linked_user.is_blocked:
            raise HTTPException(status_code=400, detail="Пользователь не найден или заблокирован")
        if linked_user.role == "admin":
            raise HTTPException(status_code=400, detail="Нельзя связать тренера с администратором")
        if db.query(TrainerDB).filter(TrainerDB.user_id == linked_user.id).first():
            raise HTTPException(status_code=409, detail="У пользователя уже есть профиль тренера")

    trainer = TrainerDB(**request.model_dump(exclude={"user_id"}), user_id=request.user_id)
    db.add(trainer)
    if linked_user:
        linked_user.role = "trainer"
    db.commit()
    db.refresh(trainer)
    return _trainer_payload(trainer)


@router.patch("/trainers/{trainer_id}")
def update_trainer(
    trainer_id: int,
    request: TrainerUpdate,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    trainer = db.query(TrainerDB).filter(TrainerDB.id == trainer_id).first()
    if trainer is None:
        raise HTTPException(status_code=404, detail="Тренер не найден")
    values = request.model_dump(exclude_unset=True)
    is_active = values.pop("is_active", None)
    new_user_id = values.pop("user_id", trainer.user_id)
    if new_user_id != trainer.user_id and new_user_id is not None:
        linked_user = db.query(UserDB).filter(UserDB.id == new_user_id).first()
        if linked_user is None or linked_user.is_blocked or linked_user.role == "admin":
            raise HTTPException(status_code=400, detail="Пользователь не найден или недоступен")
        duplicate = db.query(TrainerDB).filter(
            TrainerDB.user_id == new_user_id,
            TrainerDB.id != trainer.id,
        ).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="У пользователя уже есть профиль тренера")
    else:
        linked_user = None
    for key, value in values.items():
        setattr(trainer, key, value)
    if new_user_id != trainer.user_id:
        old_user = db.query(UserDB).filter(UserDB.id == trainer.user_id).first() if trainer.user_id else None
        if old_user and old_user.role == "trainer":
            other_profile = db.query(TrainerDB).filter(
                TrainerDB.user_id == old_user.id,
                TrainerDB.id != trainer.id,
                TrainerDB.is_active.is_(True),
            ).first()
            if not other_profile:
                old_user.role = "client"
        trainer.user_id = new_user_id
        if linked_user and trainer.is_active:
            linked_user.role = "trainer"
    if is_active is not None and trainer.is_active != is_active:
        trainer.is_active = is_active
        if trainer.user_id:
            user = db.query(UserDB).filter(UserDB.id == trainer.user_id).first()
            if user and user.role != "admin":
                if is_active:
                    user.role = "trainer"
                else:
                    other_profile = db.query(TrainerDB).filter(
                        TrainerDB.user_id == user.id,
                        TrainerDB.id != trainer.id,
                        TrainerDB.is_active.is_(True),
                    ).first()
                    if not other_profile:
                        user.role = "client"
    db.commit()
    return _trainer_payload(trainer)


@router.delete("/trainers/{trainer_id}")
def delete_trainer(
    trainer_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    trainer = db.query(TrainerDB).filter(TrainerDB.id == trainer_id).first()
    if trainer is None:
        raise HTTPException(status_code=404, detail="Тренер не найден")

    if trainer.user_id:
        user = db.query(UserDB).filter(UserDB.id == trainer.user_id).first()
        if user and user.role == "trainer":
            other_profile = db.query(TrainerDB).filter(
                TrainerDB.user_id == user.id,
                TrainerDB.id != trainer.id,
                TrainerDB.is_active.is_(True),
            ).first()
            if not other_profile:
                user.role = "client"
    db.query(ClassDB).filter(
        ClassDB.trainer_id == trainer.id,
    ).update(
        {"trainer_id": None},
        synchronize_session=False,
    )
    db.delete(trainer)
    db.commit()
    return {"message": "Профиль тренера удалён"}


@router.get("/classes")
def list_classes(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return [
        _class_payload(item)
        for item in db.query(ClassDB).order_by(ClassDB.start_time).all()
    ]


@router.post("/classes", status_code=201)
def create_class(
    request: ClassCreate,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    if request.end_time <= request.start_time:
        raise HTTPException(status_code=422, detail="Окончание занятия должно быть позже начала")
    _validate_direction(db, request.direction_id)
    trainer = _trainer(db, request.trainer_id)
    instructor_name = (
        f"{trainer.first_name} {trainer.last_name}"
        if trainer else (request.instructor_name or "").strip()
    )
    if not instructor_name:
        raise HTTPException(status_code=422, detail="Укажите тренера или имя инструктора")
    item = ClassDB(
        class_name=request.class_name.strip(),
        instructor_name=instructor_name,
        trainer_id=request.trainer_id,
        direction_id=request.direction_id,
        start_time=request.start_time,
        end_time=request.end_time,
        schedule=request.start_time,
        capacity=request.capacity,
        room=request.room.strip(),
        is_cancelled=False,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _class_payload(item)


@router.patch("/classes/{class_id}")
def update_class(
    class_id: int,
    request: ClassUpdate,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(ClassDB).filter(ClassDB.id == class_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Занятие не найдено")
    values = request.model_dump(exclude_unset=True)
    start_time = values.get("start_time", item.start_time)
    end_time = values.get("end_time", item.end_time)
    if end_time <= start_time:
        raise HTTPException(status_code=422, detail="Окончание занятия должно быть позже начала")
    if "direction_id" in values:
        _validate_direction(db, values["direction_id"])
    if "trainer_id" in values or "instructor_name" in values:
        trainer = _trainer(db, values.get("trainer_id", item.trainer_id))
        instructor_name = (
            f"{trainer.first_name} {trainer.last_name}"
            if trainer else (values.get("instructor_name", item.instructor_name) or "").strip()
        )
        if not instructor_name:
            raise HTTPException(status_code=422, detail="Укажите тренера или имя инструктора")
        values["instructor_name"] = instructor_name
    if "class_name" in values:
        values["class_name"] = values["class_name"].strip()
    if "room" in values:
        values["room"] = values["room"].strip()
    for key, value in values.items():
        setattr(item, key, value)
    if "start_time" in values:
        item.schedule = item.start_time
    db.commit()
    return _class_payload(item)


@router.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(ClassDB).filter(ClassDB.id == class_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Занятие не найдено")
    if db.query(BookingDB).filter(BookingDB.class_id == class_id).first():
        raise HTTPException(
            status_code=409,
            detail="У занятия есть записи клиентов. Отмените или архивируйте его вместо удаления.",
        )
    if db.query(AttendanceDB).filter(AttendanceDB.class_id == class_id).first():
        raise HTTPException(
            status_code=409,
            detail="Для занятия сохранены посещения. Архивируйте его, чтобы сохранить историю.",
        )
    db.delete(item)
    db.commit()
    return {"message": "Занятие удалено"}


@router.get("/memberships")
def list_memberships(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return db.query(MembershipDB).order_by(MembershipDB.id).all()


@router.post("/memberships", status_code=201)
def create_membership(
    request: MembershipInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    values = request.model_dump(exclude_unset=True)
    if not {"name", "duration_days", "price"}.issubset(values):
        raise HTTPException(status_code=422, detail="Нужны название, срок действия и цена")
    _validate_direction(db, values.get("direction_id"))
    values["name"] = values["name"].strip()
    values.setdefault("is_active", True)
    item = MembershipDB(**values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/memberships/{membership_id}")
def update_membership(
    membership_id: int,
    request: MembershipInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(MembershipDB).filter(MembershipDB.id == membership_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Абонемент не найден")
    values = request.model_dump(exclude_unset=True)
    if "direction_id" in values:
        _validate_direction(db, values["direction_id"])
    if "name" in values:
        values["name"] = values["name"].strip()
    for key, value in values.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/memberships/{membership_id}")
def delete_membership(
    membership_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(MembershipDB).filter(MembershipDB.id == membership_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Абонемент не найден")
    if db.query(UserMembershipDB).filter(
        UserMembershipDB.membership_id == membership_id,
    ).first():
        raise HTTPException(
            status_code=409,
            detail="По абонементу есть покупки. Архивируйте его, чтобы сохранить историю.",
        )
    db.delete(item)
    db.commit()
    return {"message": "Абонемент удалён"}


@router.get("/directions")
def list_directions(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return db.query(DirectionDB).order_by(DirectionDB.id).all()


@router.post("/directions", status_code=201)
def create_direction(
    request: DirectionInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    values = request.model_dump(exclude_unset=True)
    if not values.get("name"):
        raise HTTPException(status_code=422, detail="Укажите название направления")
    values.setdefault("is_active", True)
    item = DirectionDB(**values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/directions/{direction_id}")
def update_direction(
    direction_id: int,
    request: DirectionInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(DirectionDB).filter(DirectionDB.id == direction_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Направление не найдено")
    for key, value in request.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/directions/{direction_id}")
def delete_direction(
    direction_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(DirectionDB).filter(DirectionDB.id == direction_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Направление не найдено")

    referenced = any((
        db.query(MembershipDB.id).filter(MembershipDB.direction_id == direction_id).first(),
        db.query(ClassDB.id).filter(ClassDB.direction_id == direction_id).first(),
        db.query(CompetitionDB.id).filter(CompetitionDB.direction_id == direction_id).first(),
        db.query(TrialRequestDB.id).filter(TrialRequestDB.direction_id == direction_id).first(),
    ))
    if referenced:
        raise HTTPException(
            status_code=409,
            detail="Направление используется в других записях. Архивируйте его вместо удаления.",
        )
    db.delete(item)
    db.commit()
    return {"message": "Направление удалено"}


@router.get("/promotions")
def list_promotions(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return db.query(PromotionDB).order_by(PromotionDB.id).all()


@router.post("/promotions", status_code=201)
def create_promotion(
    request: PromotionInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    values = request.model_dump(exclude_unset=True)
    if not {"name", "promo_type"}.issubset(values):
        raise HTTPException(status_code=422, detail="Нужны название и тип акции")
    _validate_promotion_values(values)
    values.setdefault("is_active", True)
    item = PromotionDB(**values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/promotions/{promotion_id}")
def update_promotion(
    promotion_id: int,
    request: PromotionInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(PromotionDB).filter(PromotionDB.id == promotion_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Акция не найдена")
    values = request.model_dump(exclude_unset=True)
    _validate_promotion_values(values, item)
    for key, value in values.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/promotions/{promotion_id}")
def delete_promotion(
    promotion_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(PromotionDB).filter(PromotionDB.id == promotion_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Акция не найдена")

    db.query(UserMembershipDB).filter(
        UserMembershipDB.promo_id == promotion_id,
    ).update(
        {"promo_id": None},
        synchronize_session=False,
    )
    db.delete(item)
    db.commit()
    return {"message": "Акция удалена"}


@router.get("/competitions")
def list_competitions(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return db.query(CompetitionDB).order_by(CompetitionDB.event_date).all()


@router.post("/competitions", status_code=201)
def create_competition(
    request: CompetitionInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    values = request.model_dump(exclude_unset=True)
    if not {"name", "event_date"}.issubset(values):
        raise HTTPException(status_code=422, detail="Нужны название и дата соревнования")
    _validate_direction(db, values.get("direction_id"))
    values.setdefault("is_open", True)
    item = CompetitionDB(**values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/competitions/{competition_id}")
def update_competition(
    competition_id: int,
    request: CompetitionInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(CompetitionDB).filter(CompetitionDB.id == competition_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Соревнование не найдено")
    values = request.model_dump(exclude_unset=True)
    if "direction_id" in values:
        _validate_direction(db, values["direction_id"])
    for key, value in values.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/competitions/{competition_id}")
def delete_competition(
    competition_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(CompetitionDB).filter(CompetitionDB.id == competition_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Соревнование не найдено")
    if db.query(CompetitionRegistrationDB).filter(
        CompetitionRegistrationDB.competition_id == competition_id,
    ).first():
        raise HTTPException(
            status_code=409,
            detail="На соревнование уже зарегистрированы участники. Архивируйте его вместо удаления.",
        )
    db.delete(item)
    db.commit()
    return {"message": "Соревнование удалено"}


@router.get("/trial")
def list_trial_requests(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    return db.query(TrialRequestDB).order_by(TrialRequestDB.created_at.desc()).all()


@router.patch("/trial/{request_id}")
def update_trial_status(
    request_id: int,
    request: TrialStatusInput,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(TrialRequestDB).filter(TrialRequestDB.id == request_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    item.status = request.status
    db.commit()
    return {"id": item.id, "status": item.status}


@router.delete("/trial/{request_id}")
def delete_trial_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    item = db.query(TrialRequestDB).filter(TrialRequestDB.id == request_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    db.delete(item)
    db.commit()
    return {"message": "Заявка удалена"}
