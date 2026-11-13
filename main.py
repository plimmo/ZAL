import os
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import create_engine, Column, Integer, String, Text, Numeric, Boolean, DateTime, Date, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pydantic import BaseModel

# 1. Настройка подключения к PostgreSQL
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql+psycopg2://zal_admin:secretpassword@localhost:5432/zal_db"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# 2. Модели БД (SQLAlchemy)
class UserDB(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    phone_number = Column(String(20), unique=True, nullable=False) # Изменено с phone
    email = Column(String(100), unique=True)
    password_hash = Column(String(255), nullable=False) # Добавлено поле пароля
    registration_date = Column(DateTime, default=datetime.utcnow)

class MembershipDB(Base):
    __tablename__ = "memberships"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    duration_days = Column(Integer, nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    is_active = Column(Boolean, default=True)

class UserMembershipDB(Base):
    __tablename__ = "user_memberships"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    membership_id = Column(Integer, ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(DateTime, nullable=False) # Изменено на DateTime (в SQL у тебя TIMESTAMP)
    status = Column(String(20), default="ACTIVE")
    purchase_date = Column(DateTime, default=datetime.utcnow)

class ClassDB(Base):
    __tablename__ = "classes"
    
    id = Column(Integer, primary_key=True, index=True)
    class_name = Column(String(100), nullable=False) # Изменено с title
    instructor_name = Column(String(100), nullable=False) # Изменено с trainer_name
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    schedule = Column(DateTime, nullable=False) # Добавлено новое поле из SQL
    capacity = Column(Integer, nullable=False)
    room = Column(String(50), nullable=False)

class BookingDB(Base):
    __tablename__ = "bookings"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    booking_time = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="CONFIRMED")


# 3. Схемы валидации (Pydantic)
class MembershipResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    duration_days: int
    price: float
    is_active: bool

    class Config:
        from_attributes = True

class ClassResponse(BaseModel):
    id: int
    class_name: str # Обновлено
    instructor_name: str # Обновлено
    start_time: datetime
    end_time: datetime
    schedule: datetime # Добавлено
    capacity: int
    room: str

    class Config:
        from_attributes = True

class PurchaseRequest(BaseModel):
    user_id: int
    membership_id: int

class BookingRequest(BaseModel):
    user_id: int
    class_id: int

# 4. Инициализация приложения
app = FastAPI(title="ZAL API", version="1.0")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 5. Эндпоинты
@app.get("/health")
def health_check():
    """Проверка доступности сервера"""
    return {"status": "ok", "message": "ZAL API is running"}

@app.get("/memberships", response_model=list[MembershipResponse])
def get_memberships(db: Session = Depends(get_db)):
    """Возвращает список всех активных абонементов"""
    return db.query(MembershipDB).filter(MembershipDB.is_active == True).all()

@app.get("/classes", response_model=list[ClassResponse])
def get_classes(db: Session = Depends(get_db)):
    """Возвращает расписание всех занятий"""
    return db.query(ClassDB).order_by(ClassDB.start_time).all()

@app.post("/purchase")
def purchase_membership(request: PurchaseRequest, db: Session = Depends(get_db)):
    """Оформление абонемента"""
    membership = db.query(MembershipDB).filter(MembershipDB.id == request.membership_id).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Тариф не найден")
    
    user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    start = datetime.now().date()
    end = start + timedelta(days=membership.duration_days)

    new_purchase = UserMembershipDB(
        user_id=request.user_id,
        membership_id=membership.id,
        start_date=start,
        end_date=end
    )
    
    db.add(new_purchase)
    db.commit()
    
    return {
        "message": "Абонемент успешно оформлен", 
        "end_date": new_purchase.end_date
    }

@app.post("/bookings")
def book_class(request: BookingRequest, db: Session = Depends(get_db)):
    """Запись на тренировку"""
    gym_class = db.query(ClassDB).filter(ClassDB.id == request.class_id).first()
    if not gym_class:
        raise HTTPException(status_code=404, detail="Тренировка не найдена")

    existing_booking = db.query(BookingDB).filter(
        BookingDB.user_id == request.user_id,
        BookingDB.class_id == request.class_id
    ).first()
    
    if existing_booking:
        raise HTTPException(status_code=400, detail="Вы уже записаны на эту тренировку")

    new_booking = BookingDB(user_id=request.user_id, class_id=request.class_id)
    db.add(new_booking)
    db.commit()
    
    return {"message": "Успешная запись на тренировку"}

@app.get("/users/{user_id}/profile")
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    """Возвращает профиль клиента (абонемент и записи)"""
    active_membership_record = db.query(UserMembershipDB).filter(
        UserMembershipDB.user_id == user_id,
        UserMembershipDB.status == "ACTIVE"
    ).first()
    
    membership_data = None
    if active_membership_record:
        membership = db.query(MembershipDB).filter(MembershipDB.id == active_membership_record.membership_id).first()
        membership_data = {
            "name": membership.name if membership else "Неизвестный тариф",
            "end_date": active_membership_record.end_date
        }

    # ИСПРАВЛЕННЫЙ БЛОК: Сначала ищем брони, потом занятия
    user_bookings = db.query(BookingDB).filter(BookingDB.user_id == user_id).all()
    booked_classes = []
    
    for b in user_bookings:
        gym_class = db.query(ClassDB).filter(ClassDB.id == b.class_id).first()
        if gym_class:
            booked_classes.append(gym_class)
            
    # Сортируем занятия по времени начала
    booked_classes.sort(key=lambda x: x.start_time)

    return {
        "active_membership": membership_data,
        "booked_classes": booked_classes
    }

@app.delete("/users/{user_id}/bookings/{class_id}")
def cancel_booking(user_id: int, class_id: int, db: Session = Depends(get_db)):
    """Отмена записи на тренировку"""
    booking = db.query(BookingDB).filter(
        BookingDB.user_id == user_id,
        BookingDB.class_id == class_id
    ).first()
    
    if not booking:
        raise HTTPException(status_code=404, detail="Запись не найдена")

    db.delete(booking)
    db.commit()
    
    return {"message": "Запись успешно отменена"}