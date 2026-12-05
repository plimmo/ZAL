import os

from src.backend.database import SessionLocal
from src.backend.models import UserDB
from src.backend.security import hash_password


def bootstrap_admin_from_env() -> None:
    settings = {
        "email": os.getenv("ADMIN_EMAIL", "").strip().lower(),
        "password": os.getenv("ADMIN_PASSWORD", ""),
        "phone_number": os.getenv("ADMIN_PHONE_NUMBER", "").strip(),
        "first_name": os.getenv("ADMIN_FIRST_NAME", "").strip(),
        "last_name": os.getenv("ADMIN_LAST_NAME", "").strip(),
    }
    if not any(settings.values()):
        return
    if not all(settings.values()):
        raise RuntimeError(
            "ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_PHONE_NUMBER, "
            "ADMIN_FIRST_NAME, and ADMIN_LAST_NAME must all be configured"
        )
    if len(settings["password"]) < 10:
        raise RuntimeError("ADMIN_PASSWORD must contain at least 10 characters")

    db = SessionLocal()
    try:
        admin = db.query(UserDB).filter(UserDB.email == settings["email"]).first()
        if admin:
            if admin.role != "admin":
                raise RuntimeError("ADMIN_EMAIL is already assigned to a non-admin user")
            return

        db.add(UserDB(
            first_name=settings["first_name"],
            last_name=settings["last_name"],
            phone_number=settings["phone_number"],
            email=settings["email"],
            password_hash=hash_password(settings["password"]),
            role="admin",
        ))
        db.commit()
    finally:
        db.close()
