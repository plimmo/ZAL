import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from pwdlib import PasswordHash, exceptions
from sqlalchemy.orm import Session

from src.backend.database import get_db
from src.backend.models import UserDB

password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)
ACCESS_TOKEN_MINUTES = 60


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password, password_hash)
    except (exceptions.UnknownHashError, ValueError):
        return False


def _secret_key() -> str:
    secret = os.getenv("JWT_SECRET_KEY")
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    if secret.startswith("replace-"):
        raise RuntimeError("Generate a unique JWT_SECRET_KEY instead of using a placeholder")
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters")
    return secret


def validate_auth_config() -> None:
    _secret_key()


def create_access_token(user_id: int) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at},
        _secret_key(),
        algorithm="HS256",
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> UserDB:
    unauthorized = HTTPException(
        status_code=401,
        detail="Требуется авторизация",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            _secret_key(),
            algorithms=["HS256"],
        )
        user_id = int(payload["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized

    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if user is None:
        raise unauthorized
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="Учетная запись заблокирована")
    return user


def require_admin(user: UserDB = Depends(get_current_user)) -> UserDB:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Требуются права администратора")
    return user


def require_client(user: UserDB = Depends(get_current_user)) -> UserDB:
    if user.role != "client":
        raise HTTPException(status_code=403, detail="Действие доступно только пользователям")
    return user


def require_staff(user: UserDB = Depends(get_current_user)) -> UserDB:
    if user.role not in {"admin", "trainer"}:
        raise HTTPException(status_code=403, detail="Действие доступно только сотрудникам")
    return user
