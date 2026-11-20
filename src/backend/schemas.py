from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class TrainerResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    specialization: Optional[str] = None
    bio: Optional[str] = None
    photo_url: Optional[str] = None
    is_active: bool
    class Config:
        from_attributes = True


class DirectionResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    class Config:
        from_attributes = True


class MembershipResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    duration_days: int
    price: float
    direction_id: Optional[int] = None
    is_active: bool
    class Config:
        from_attributes = True


class ClassResponse(BaseModel):
    id: int
    class_name: str
    instructor_name: str
    direction_id: Optional[int] = None
    start_time: datetime
    end_time: datetime
    schedule: datetime
    capacity: int
    room: str
    class Config:
        from_attributes = True


class PromotionResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    discount_percent: Optional[float] = None
    discount_fixed: Optional[float] = None
    promo_type: str
    is_active: bool
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    class Config:
        from_attributes = True


class CompetitionResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    direction_id: Optional[int] = None
    event_date: str
    location: Optional[str] = None
    is_open: bool

    @classmethod
    def from_orm_obj(cls, obj):
        return cls(
            id=obj.id,
            name=obj.name,
            description=obj.description,
            direction_id=obj.direction_id,
            event_date=str(obj.event_date),
            location=obj.location,
            is_open=obj.is_open,
        )

    class Config:
        from_attributes = True


class ReviewResponse(BaseModel):
    id: int
    author_name: Optional[str] = None
    text: str
    rating: Optional[int] = None
    created_at: datetime
    class Config:
        from_attributes = True


class NotificationResponse(BaseModel):
    id: int
    type: str
    message: str
    is_read: bool
    created_at: datetime
    class Config:
        from_attributes = True


class AttendanceResponse(BaseModel):
    id: int
    class_id: Optional[int] = None
    check_in_time: datetime
    check_out_time: Optional[datetime] = None
    class Config:
        from_attributes = True


class BalanceResponse(BaseModel):
    user_id: int
    amount: float
    updated_at: datetime
    class Config:
        from_attributes = True


class TransactionResponse(BaseModel):
    id: int
    type: str
    amount: float
    description: Optional[str] = None
    created_at: datetime
    class Config:
        from_attributes = True


# ── Запросы ──────────────────────────────

class PurchaseRequest(BaseModel):
    user_id: int
    membership_id: int
    promo_id: Optional[int] = None


class BookingRequest(BaseModel):
    user_id: int
    class_id: int


class CompetitionRegisterRequest(BaseModel):
    user_id: int
    competition_id: int


class TrialRequest(BaseModel):
    first_name: str
    last_name: Optional[str] = None
    phone_number: str
    email: Optional[str] = None
    direction_id: Optional[int] = None
    desired_date: Optional[str] = None


class ReviewRequest(BaseModel):
    user_id: Optional[int] = None
    author_name: Optional[str] = None
    text: str
    rating: int


class CheckInRequest(BaseModel):
    user_id: int
    class_id: Optional[int] = None


class TopUpRequest(BaseModel):
    user_id: int
    amount: float
