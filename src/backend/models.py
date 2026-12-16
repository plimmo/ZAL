from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    Column, Integer, String, Text, Numeric, Boolean,
    DateTime, Date, ForeignKey, SmallInteger, CheckConstraint, Index
)
from src.backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UserDB(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('client', 'trainer', 'admin')", name="users_role_allowed"),
    )
    id                = Column(Integer, primary_key=True, index=True)
    first_name        = Column(String(50),  nullable=False)
    last_name         = Column(String(50),  nullable=False)
    phone_number      = Column(String(20),  unique=True)
    email             = Column(String(100), unique=True)
    password_hash     = Column(String(255), nullable=False)
    role              = Column(String(20),  nullable=False, default="client")
    email_verified    = Column(Boolean, nullable=False, default=False)
    is_blocked        = Column(Boolean, nullable=False, default=False)
    blocked_reason    = Column(String(500))
    twofa_enabled     = Column(Boolean, nullable=False, default=False)
    birth_date        = Column(Date)
    student_id        = Column(String(50))
    registration_date = Column(DateTime, default=utcnow)


class TrainerDB(Base):
    __tablename__ = "trainers"
    id             = Column(Integer, primary_key=True, index=True)
    user_id        = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    first_name     = Column(String(50),  nullable=False)
    last_name      = Column(String(50),  nullable=False)
    specialization = Column(Text)
    bio            = Column(Text)
    photo_url      = Column(String(255))
    is_active      = Column(Boolean, default=True)


class DirectionDB(Base):
    __tablename__ = "directions"
    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(100), nullable=False)
    description = Column(Text)
    icon        = Column(String(50))
    color       = Column(String(20))
    is_active   = Column(Boolean, nullable=False, default=True)


class PromotionDB(Base):
    __tablename__ = "promotions"
    id               = Column(Integer, primary_key=True, index=True)
    name             = Column(String(150), nullable=False)
    description      = Column(Text)
    discount_percent = Column(Numeric(5, 2))
    discount_fixed   = Column(Numeric(10, 2))
    promo_type       = Column(String(50),  nullable=False)
    is_active        = Column(Boolean, default=True)
    valid_from       = Column(Date)
    valid_until      = Column(Date)


class MembershipDB(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        CheckConstraint(
            "visit_limit IS NULL OR visit_limit > 0",
            name="memberships_visit_limit_positive",
        ),
    )
    id            = Column(Integer, primary_key=True, index=True)
    name          = Column(String(100), nullable=False)
    description   = Column(Text)
    duration_days = Column(Integer,     nullable=False)
    price         = Column(Numeric(10, 2), nullable=False)
    direction_id  = Column(Integer, ForeignKey("directions.id", ondelete="SET NULL"))
    visit_limit   = Column(Integer)
    is_active     = Column(Boolean, default=True)


class UserMembershipDB(Base):
    __tablename__ = "user_memberships"
    __table_args__ = (
        CheckConstraint(
            "visit_limit IS NULL OR visit_limit > 0",
            name="user_memberships_visit_limit_positive",
        ),
    )
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id",       ondelete="CASCADE"), nullable=False)
    membership_id    = Column(Integer, ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False)
    start_date       = Column(Date,     nullable=False)
    end_date         = Column(DateTime, nullable=False)
    status           = Column(String(20), default="ACTIVE")
    discount_applied = Column(Numeric(5, 2), default=0)
    promo_id         = Column(Integer, ForeignKey("promotions.id", ondelete="SET NULL"))
    price_paid       = Column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    visit_limit      = Column(Integer)
    purchase_date    = Column(DateTime, default=utcnow)


class ClassDB(Base):
    __tablename__ = "classes"
    id              = Column(Integer, primary_key=True, index=True)
    class_name      = Column(String(100), nullable=False)
    trainer_id      = Column(Integer, ForeignKey("trainers.id",   ondelete="SET NULL"))
    instructor_name = Column(String(100), nullable=False)
    direction_id    = Column(Integer, ForeignKey("directions.id", ondelete="SET NULL"))
    start_time      = Column(DateTime, nullable=False)
    end_time        = Column(DateTime, nullable=False)
    schedule        = Column(DateTime, nullable=False)
    capacity        = Column(Integer,  nullable=False)
    room            = Column(String(50), nullable=False)
    is_cancelled    = Column(Boolean, nullable=False, default=False)


class BookingDB(Base):
    __tablename__ = "bookings"
    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id",   ondelete="CASCADE"), nullable=False)
    class_id     = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    booking_time = Column(DateTime, default=utcnow)
    status       = Column(String(20), default="CONFIRMED")


class CompetitionDB(Base):
    __tablename__ = "competitions"
    id           = Column(Integer, primary_key=True, index=True)
    name         = Column(String(150), nullable=False)
    description  = Column(Text)
    direction_id = Column(Integer, ForeignKey("directions.id", ondelete="SET NULL"))
    event_date   = Column(Date, nullable=False)
    location     = Column(String(255))
    is_open      = Column(Boolean, default=True)
    is_active    = Column(Boolean, nullable=False, default=True)


class CompetitionRegistrationDB(Base):
    __tablename__ = "competition_registrations"
    id             = Column(Integer, primary_key=True, index=True)
    competition_id = Column(Integer, ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False)
    user_id        = Column(Integer, ForeignKey("users.id",        ondelete="CASCADE"), nullable=False)
    registered_at  = Column(DateTime, default=utcnow)


class TrialRequestDB(Base):
    __tablename__ = "trial_requests"
    id           = Column(Integer, primary_key=True, index=True)
    first_name   = Column(String(50),  nullable=False)
    last_name    = Column(String(50))
    phone_number = Column(String(20),  nullable=False)
    email        = Column(String(100))
    direction_id = Column(Integer, ForeignKey("directions.id", ondelete="SET NULL"))
    desired_date = Column(Date)
    price        = Column(Numeric(10, 2), default=Decimal("300.00"))
    status       = Column(String(20), default="PENDING")
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at   = Column(DateTime, default=utcnow)


class ReviewDB(Base):
    __tablename__ = "reviews"
    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    author_name = Column(String(100))
    text        = Column(Text, nullable=False)
    rating      = Column(SmallInteger)
    status      = Column(String(20), default="PENDING")
    created_at  = Column(DateTime, default=utcnow)


class AttendanceDB(Base):
    __tablename__ = "attendance"
    id             = Column(Integer, primary_key=True, index=True)
    user_id        = Column(Integer, ForeignKey("users.id",   ondelete="CASCADE"), nullable=False)
    class_id       = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"))
    user_membership_id = Column(Integer, ForeignKey("user_memberships.id", ondelete="SET NULL"))
    check_in_time  = Column(DateTime, default=utcnow)
    check_out_time = Column(DateTime)


class TrainingGoalDB(Base):
    __tablename__ = "training_goals"
    __table_args__ = (
        CheckConstraint("target_value > 0", name="training_goals_target_positive"),
        CheckConstraint(
            "status IN ('ACTIVE', 'COMPLETED', 'ARCHIVED')",
            name="training_goals_status_allowed",
        ),
    )
    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title       = Column(String(120), nullable=False)
    exercise    = Column(String(100), nullable=False)
    target_value = Column(Numeric(10, 2), nullable=False)
    unit        = Column(String(30), nullable=False)
    target_date = Column(Date)
    status      = Column(String(20), nullable=False, default="ACTIVE")
    created_at  = Column(DateTime, default=utcnow, nullable=False)


class TrainingGoalProgressDB(Base):
    __tablename__ = "training_goal_progress"
    __table_args__ = (
        CheckConstraint("value > 0", name="training_goal_progress_value_positive"),
    )
    id          = Column(Integer, primary_key=True, index=True)
    goal_id     = Column(Integer, ForeignKey("training_goals.id", ondelete="CASCADE"), nullable=False)
    value       = Column(Numeric(10, 2), nullable=False)
    note        = Column(Text)
    recorded_at = Column(DateTime, default=utcnow, nullable=False)


class NotificationDB(Base):
    __tablename__ = "notifications"
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type       = Column(String(50), nullable=False)
    message    = Column(Text, nullable=False)
    is_read    = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class UserBalanceDB(Base):
    __tablename__ = "user_balance"
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    amount     = Column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    updated_at = Column(DateTime, default=utcnow)


class BalanceTransactionDB(Base):
    __tablename__ = "balance_transactions"
    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type        = Column(String(20), nullable=False)
    amount      = Column(Numeric(10, 2), nullable=False)
    description = Column(Text)
    created_at  = Column(DateTime, default=utcnow)


class LoginChallengeDB(Base):
    __tablename__ = "login_challenges"
    __table_args__ = (
        Index("idx_login_challenges_user_created", "user_id", "created_at"),
    )
    id         = Column(String(36), primary_key=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    code_hash  = Column(String(64), nullable=False)
    purpose    = Column(String(20), nullable=False, default="recovery")
    created_at = Column(DateTime, default=utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    attempts   = Column(Integer, nullable=False, default=0)
    consumed_at = Column(DateTime)


class SupportConversationDB(Base):
    __tablename__ = "support_conversations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN', 'CLOSED')",
            name="support_conversations_status_allowed",
        ),
        Index(
            "idx_support_conversations_user_updated",
            "user_id",
            "updated_at",
        ),
    )
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject    = Column(String(120), nullable=False)
    status     = Column(String(20), nullable=False, default="OPEN")
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class SupportMessageDB(Base):
    __tablename__ = "support_messages"
    __table_args__ = (
        Index(
            "idx_support_messages_conversation_created",
            "conversation_id",
            "created_at",
        ),
    )
    id              = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(
        Integer,
        ForeignKey("support_conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    sender_id       = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    body            = Column(Text, nullable=False)
    created_at      = Column(DateTime, nullable=False, default=utcnow)


class SupportAttachmentDB(Base):
    __tablename__ = "support_attachments"
    __table_args__ = (
        Index("idx_support_attachments_message", "message_id"),
    )
    id            = Column(Integer, primary_key=True, index=True)
    message_id    = Column(
        Integer,
        ForeignKey("support_messages.id", ondelete="CASCADE"),
        nullable=False,
    )
    original_name = Column(String(255), nullable=False)
    stored_name   = Column(String(255), nullable=False, unique=True)
    content_type  = Column(String(100), nullable=False)
    size          = Column(Integer, nullable=False)
    created_at    = Column(DateTime, nullable=False, default=utcnow)
