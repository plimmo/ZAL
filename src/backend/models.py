from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    Column, Integer, String, Text, Numeric, Boolean,
    DateTime, Date, ForeignKey, SmallInteger
)
from src.backend.database import Base


class UserDB(Base):
    __tablename__ = "users"
    id                = Column(Integer, primary_key=True, index=True)
    first_name        = Column(String(50),  nullable=False)
    last_name         = Column(String(50),  nullable=False)
    phone_number      = Column(String(20),  unique=True, nullable=False)
    email             = Column(String(100), unique=True)
    password_hash     = Column(String(255), nullable=False)
    role              = Column(String(20),  default="client")
    birth_date        = Column(Date)
    student_id        = Column(String(50))
    registration_date = Column(DateTime, default=datetime.utcnow)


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
    id            = Column(Integer, primary_key=True, index=True)
    name          = Column(String(100), nullable=False)
    description   = Column(Text)
    duration_days = Column(Integer,     nullable=False)
    price         = Column(Numeric(10, 2), nullable=False)
    direction_id  = Column(Integer, ForeignKey("directions.id", ondelete="SET NULL"))
    is_active     = Column(Boolean, default=True)


class UserMembershipDB(Base):
    __tablename__ = "user_memberships"
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id",       ondelete="CASCADE"), nullable=False)
    membership_id    = Column(Integer, ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False)
    start_date       = Column(Date,     nullable=False)
    end_date         = Column(DateTime, nullable=False)
    status           = Column(String(20), default="ACTIVE")
    discount_applied = Column(Numeric(5, 2), default=0)
    promo_id         = Column(Integer, ForeignKey("promotions.id", ondelete="SET NULL"))
    purchase_date    = Column(DateTime, default=datetime.utcnow)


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


class BookingDB(Base):
    __tablename__ = "bookings"
    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id",   ondelete="CASCADE"), nullable=False)
    class_id     = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    booking_time = Column(DateTime, default=datetime.utcnow)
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


class CompetitionRegistrationDB(Base):
    __tablename__ = "competition_registrations"
    id             = Column(Integer, primary_key=True, index=True)
    competition_id = Column(Integer, ForeignKey("competitions.id", ondelete="CASCADE"), nullable=False)
    user_id        = Column(Integer, ForeignKey("users.id",        ondelete="CASCADE"), nullable=False)
    registered_at  = Column(DateTime, default=datetime.utcnow)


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
    created_at   = Column(DateTime, default=datetime.utcnow)


class ReviewDB(Base):
    __tablename__ = "reviews"
    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    author_name = Column(String(100))
    text        = Column(Text, nullable=False)
    rating      = Column(SmallInteger)
    status      = Column(String(20), default="PENDING")
    created_at  = Column(DateTime, default=datetime.utcnow)


class AttendanceDB(Base):
    __tablename__ = "attendance"
    id             = Column(Integer, primary_key=True, index=True)
    user_id        = Column(Integer, ForeignKey("users.id",   ondelete="CASCADE"), nullable=False)
    class_id       = Column(Integer, ForeignKey("classes.id", ondelete="SET NULL"))
    check_in_time  = Column(DateTime, default=datetime.utcnow)
    check_out_time = Column(DateTime)


class NotificationDB(Base):
    __tablename__ = "notifications"
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type       = Column(String(50), nullable=False)
    message    = Column(Text, nullable=False)
    is_read    = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class UserBalanceDB(Base):
    __tablename__ = "user_balance"
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    amount     = Column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    updated_at = Column(DateTime, default=datetime.utcnow)


class BalanceTransactionDB(Base):
    __tablename__ = "balance_transactions"
    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type        = Column(String(20), nullable=False)
    amount      = Column(Numeric(10, 2), nullable=False)
    description = Column(Text)
    created_at  = Column(DateTime, default=datetime.utcnow)
