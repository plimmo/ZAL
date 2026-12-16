import hashlib
import hmac
import logging
import os
import secrets
import smtplib
import uuid
from datetime import timedelta
from re import fullmatch

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.backend.database import get_db
from src.backend.email_service import send_account_recovery_email, send_2fa_code_email
from src.backend.models import LoginChallengeDB, UserBalanceDB, UserDB, utcnow
from src.backend.phone_numbers import (
    normalize_phone_number,
    normalized_phone_digits_expression,
    phone_digits,
)
from src.backend.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

_2FA_EXPIRES_MINUTES = 10
_2FA_MAX_ATTEMPTS = 5
_2FA_COOLDOWN_SECONDS = 60


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    phone_number: str | None = Field(default=None, max_length=20)
    password: str = Field(min_length=10, max_length=128)
    email: str = Field(min_length=3, max_length=100)

    @field_validator("first_name", "last_name")
    @classmethod
    def require_nonblank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Поле не может быть пустым")
        return normalized

    @field_validator("phone_number")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            return None
        digits = phone_digits(normalized)
        if not 10 <= len(digits) <= 15:
            raise ValueError("Укажите телефон с кодом страны")
        return normalize_phone_number(normalized)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Укажите корректный email")
        return normalized


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class LoginVerifyRequest(BaseModel):
    challenge_id: str = Field(min_length=36, max_length=36)
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=3, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Укажите корректный email")
        return normalized


class RecoveryConfirmRequest(BaseModel):
    challenge_id: str = Field(min_length=36, max_length=36)
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def require_nonblank_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Пароль не может состоять только из пробелов")
        return value


def _user_payload(user: UserDB) -> dict:
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone_number": user.phone_number,
        "email": user.email,
        "role": user.role,
        "email_verified": user.email_verified,
        "twofa_enabled": user.twofa_enabled,
    }


def _code_digest(challenge_id: str, code: str) -> str:
    secret = os.environ["JWT_SECRET_KEY"].encode("utf-8")
    message = f"{challenge_id}:{code}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def _recovery_response(challenge_id: str) -> dict:
    return {
        "challenge_id": challenge_id,
        "expires_in": 600,
        "message": (
            "Если аккаунт с таким email существует, на него отправлено письмо "
            "с логином и кодом для сброса пароля. Если письмо уже запрашивали, "
            "проверьте почту или повторите запрос через минуту."
        ),
    }


def _create_challenge(db: Session, user_id: int, purpose: str) -> tuple[str, str]:
    """Создаёт новый challenge и возвращает (challenge_id, code)."""
    now = utcnow()
    # Гасим все активные challenge того же типа для этого пользователя
    db.query(LoginChallengeDB).filter(
        LoginChallengeDB.user_id == user_id,
        LoginChallengeDB.purpose == purpose,
        LoginChallengeDB.consumed_at.is_(None),
    ).update({"consumed_at": now}, synchronize_session=False)

    challenge_id = str(uuid.uuid4())
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge = LoginChallengeDB(
        id=challenge_id,
        user_id=user_id,
        code_hash=_code_digest(challenge_id, code),
        purpose=purpose,
        created_at=now,
        expires_at=now + timedelta(minutes=_2FA_EXPIRES_MINUTES),
    )
    db.add(challenge)
    db.commit()
    return challenge_id, code


@router.post("/register", status_code=201)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    phone = (
        normalize_phone_number(request.phone_number)
        if request.phone_number
        else None
    )
    if phone:
        existing = db.query(UserDB).filter(
            normalized_phone_digits_expression(UserDB.phone_number) == phone_digits(phone),
        ).first()
        if existing:
            raise HTTPException(status_code=409, detail="Телефон уже зарегистрирован")
    if db.query(UserDB).filter(UserDB.email == request.email).first():
        raise HTTPException(status_code=409, detail="Email уже зарегистрирован")

    user = UserDB(
        first_name=request.first_name.strip(),
        last_name=request.last_name.strip(),
        phone_number=phone,
        email=request.email,
        password_hash=hash_password(request.password),
        role="client",
    )
    db.add(user)
    try:
        db.flush()
        db.add(UserBalanceDB(user_id=user.id, amount=0))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Телефон или email уже зарегистрирован")
    db.refresh(user)
    return {"message": "Регистрация завершена. Теперь вы можете войти."}


@router.post("/login")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    identifier = request.identifier.strip()
    if "@" in identifier:
        user = db.query(UserDB).filter(
            UserDB.email == identifier.lower(),
        ).with_for_update().first()
    else:
        digits = phone_digits(normalize_phone_number(identifier))
        if not 10 <= len(digits) <= 15:
            user = None
        else:
            user = db.query(UserDB).filter(
                normalized_phone_digits_expression(UserDB.phone_number) == digits,
            ).with_for_update().first()

    if user is None or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Учетная запись заблокирована")

    # Если 2FA включена — создаём challenge и отправляем код
    if user.twofa_enabled:
        now = utcnow()
        # Проверяем cooldown: не отправлять чаще раза в минуту
        recent = db.query(LoginChallengeDB).filter(
            LoginChallengeDB.user_id == user.id,
            LoginChallengeDB.purpose == "2fa",
            LoginChallengeDB.created_at >= now - timedelta(seconds=_2FA_COOLDOWN_SECONDS),
            LoginChallengeDB.consumed_at.is_(None),
        ).order_by(LoginChallengeDB.created_at.desc()).first()

        if recent:
            return {
                "twofa_required": True,
                "challenge_id": recent.id,
                "expires_in": _2FA_EXPIRES_MINUTES * 60,
                "message": "Код уже отправлен на вашу почту. Если не получили — повторите через минуту.",
            }

        challenge_id, code = _create_challenge(db, user.id, "2fa")
        try:
            send_2fa_code_email(user.email, code)
        except (OSError, RuntimeError, smtplib.SMTPException) as ex:
            # Откатываем challenge если письмо не ушло
            db.query(LoginChallengeDB).filter(
                LoginChallengeDB.id == challenge_id,
            ).delete()
            db.commit()
            detail = str(ex) if isinstance(ex, RuntimeError) else (
                "Не удалось отправить код. Проверьте настройки SMTP."
            )
            raise HTTPException(status_code=503, detail=detail) from ex

        return {
            "twofa_required": True,
            "challenge_id": challenge_id,
            "expires_in": _2FA_EXPIRES_MINUTES * 60,
            "message": f"Код подтверждения отправлен на {user.email}",
        }

    # 2FA выключена — возвращаем токен сразу
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": _user_payload(user),
    }


@router.post("/login/verify")
def login_verify(request: LoginVerifyRequest, db: Session = Depends(get_db)):
    """Второй шаг входа при включённой 2FA — проверка кода из письма."""
    now = utcnow()
    challenge = db.query(LoginChallengeDB).filter(
        LoginChallengeDB.id == request.challenge_id,
        LoginChallengeDB.purpose == "2fa",
    ).with_for_update().first()

    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(status_code=400, detail="Код недействителен или уже использован")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="Срок действия кода истёк")
    if challenge.attempts >= _2FA_MAX_ATTEMPTS:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=429, detail="Превышено число попыток. Войдите заново.")

    challenge.attempts += 1
    expected_hash = _code_digest(challenge.id, request.code)
    if not hmac.compare_digest(challenge.code_hash, expected_hash):
        if challenge.attempts >= _2FA_MAX_ATTEMPTS:
            challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Неверный код")

    user = db.query(UserDB).filter(UserDB.id == challenge.user_id).first()
    if user is None or user.is_blocked:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=403, detail="Учетная запись недоступна")

    challenge.consumed_at = now
    db.commit()

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": _user_payload(user),
    }


@router.post("/2fa/toggle")
def toggle_2fa(user: UserDB = Depends(get_current_user), db: Session = Depends(get_db)):
    """Включить или выключить двухфакторную аутентификацию для текущего пользователя."""
    db_user = db.query(UserDB).filter(UserDB.id == user.id).with_for_update().first()
    db_user.twofa_enabled = not db_user.twofa_enabled
    db.commit()
    db.refresh(db_user)
    state = "включена" if db_user.twofa_enabled else "выключена"
    return {
        "twofa_enabled": db_user.twofa_enabled,
        "message": f"Двухфакторная аутентификация {state}.",
    }


@router.post("/recovery/request")
def request_account_recovery(
    request: RecoveryRequest,
    db: Session = Depends(get_db),
):
    now = utcnow()
    user = db.query(UserDB).filter(
        UserDB.email == request.email,
    ).with_for_update().first()
    if user is None or user.is_blocked:
        return _recovery_response(str(uuid.uuid4()))

    recent_challenge = db.query(LoginChallengeDB).filter(
        LoginChallengeDB.user_id == user.id,
        LoginChallengeDB.purpose == "recovery",
        LoginChallengeDB.created_at >= now - timedelta(seconds=60),
        LoginChallengeDB.expires_at > now,
        LoginChallengeDB.consumed_at.is_(None),
    ).order_by(LoginChallengeDB.created_at.desc()).first()
    if recent_challenge:
        return _recovery_response(recent_challenge.id)

    challenge_id, code = _create_challenge(db, user.id, "recovery")
    try:
        send_account_recovery_email(
            user.email,
            user.phone_number or user.email,
            code,
        )
    except (OSError, RuntimeError, smtplib.SMTPException) as ex:
        logger.exception("Could not send account recovery email")
        db.query(LoginChallengeDB).filter(
            LoginChallengeDB.id == challenge_id,
        ).delete()
        db.commit()
        detail = str(ex) if isinstance(ex, RuntimeError) else (
            "Не удалось отправить письмо. Проверьте настройки SMTP."
        )
        raise HTTPException(status_code=503, detail=detail) from ex

    return _recovery_response(challenge_id)


@router.post("/recovery/confirm")
def confirm_account_recovery(
    request: RecoveryConfirmRequest,
    db: Session = Depends(get_db),
):
    now = utcnow()
    challenge = db.query(LoginChallengeDB).filter(
        LoginChallengeDB.id == request.challenge_id,
        LoginChallengeDB.purpose == "recovery",
    ).with_for_update().first()

    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(status_code=400, detail="Код недействителен или уже использован")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=400, detail="Срок действия кода истёк")
    if challenge.attempts >= 5:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=429, detail="Превышено число попыток. Запросите новый код.")

    challenge.attempts += 1
    expected_hash = _code_digest(challenge.id, request.code)
    if not hmac.compare_digest(challenge.code_hash, expected_hash):
        if challenge.attempts >= 5:
            challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Неверный код")

    user = db.query(UserDB).filter(UserDB.id == challenge.user_id).first()
    if user is None or user.is_blocked:
        challenge.consumed_at = now
        db.commit()
        raise HTTPException(status_code=403, detail="Учетная запись недоступна")

    challenge.consumed_at = now
    user.password_hash = hash_password(request.new_password)
    db.query(LoginChallengeDB).filter(
        LoginChallengeDB.user_id == user.id,
        LoginChallengeDB.id != challenge.id,
        LoginChallengeDB.consumed_at.is_(None),
    ).update({"consumed_at": now}, synchronize_session=False)
    db.commit()

    return {
        "login": user.phone_number or user.email,
        "message": "Пароль изменён. Войдите с новым паролем.",
    }


@router.get("/me")
def get_me(user: UserDB = Depends(get_current_user)):
    return _user_payload(user)
