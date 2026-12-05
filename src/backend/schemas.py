from datetime import date, datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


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
    visit_limit: Optional[int] = None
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
    valid_from: Optional[date] = None
    valid_until: Optional[date] = None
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
    membership_id: int
    promo_id: Optional[int] = None


class BookingRequest(BaseModel):
    class_id: int


class CompetitionRegisterRequest(BaseModel):
    competition_id: int


class TrialRequest(BaseModel):
    first_name: str
    last_name: Optional[str] = None
    phone_number: str
    email: Optional[str] = None
    direction_id: Optional[int] = None
    desired_date: Optional[str] = None


class ReviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    rating: int = Field(ge=1, le=5)


class CheckInRequest(BaseModel):
    user_id: int
    class_id: Optional[int] = None


class TopUpRequest(BaseModel):
    amount: float = Field(gt=0, le=100_000)


class GoalCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    exercise: str = Field(min_length=1, max_length=100)
    target_value: float = Field(gt=0, le=1_000_000)
    unit: str = Field(min_length=1, max_length=30)
    target_date: Optional[str] = None

    @field_validator("title", "exercise", "unit")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Поле не может быть пустым")
        return normalized


class GoalUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    exercise: Optional[str] = Field(default=None, min_length=1, max_length=100)
    target_value: Optional[float] = Field(default=None, gt=0, le=1_000_000)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=30)
    target_date: Optional[str] = None

    @field_validator("title", "exercise", "unit")
    @classmethod
    def normalize_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Поле не может быть пустым")
        return normalized


class GoalProgressRequest(BaseModel):
    value: float = Field(gt=0, le=1_000_000)
    note: Optional[str] = Field(default=None, max_length=1000)


class GoalResponse(BaseModel):
    id: int
    title: str
    exercise: str
    target_value: float
    unit: str
    target_date: Optional[str] = None
    status: str
    current_value: Optional[float] = None
    created_at: datetime


class GoalProgressResponse(BaseModel):
    id: int
    goal_id: int
    value: float
    note: Optional[str] = None
    recorded_at: datetime


class SupportConversationCreateRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=5000)

    @field_validator("subject", "message")
    @classmethod
    def normalize_support_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Поле не может быть пустым")
        return normalized


class SupportMessageCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("body")
    @classmethod
    def normalize_body(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Сообщение не может быть пустым")
        return normalized


class SupportConversationStatusRequest(BaseModel):
    status: Literal["OPEN", "CLOSED"]


class SupportConversationResponse(BaseModel):
    id: int
    user_id: int
    subject: str
    status: str
    created_at: datetime
    updated_at: datetime
    requester_name: Optional[str] = None


class SupportAttachmentResponse(BaseModel):
    id: int
    filename: str
    content_type: str
    size: int
    download_url: str


class SupportMessageResponse(BaseModel):
    id: int
    sender_name: str
    sender_role: str
    body: str
    created_at: datetime
    attachments: list[SupportAttachmentResponse] = Field(default_factory=list)
