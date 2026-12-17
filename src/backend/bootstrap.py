import os

from src.backend.database import SessionLocal, engine
from src.backend.models import UserDB
from src.backend.phone_numbers import normalize_phone_number, phone_digits
from src.backend.security import hash_password


def run_migrations() -> None:
    """Применяет все недостающие изменения схемы к существующей базе.

    Каждый шаг использует IF NOT EXISTS или проверяет pg_attribute,
    поэтому функция безопасна для повторного запуска на любой базе —
    новой или старой.
    """
    statements = [
        # migrate_2026_12_auth_memberships_goals
        "ALTER TABLE memberships ADD COLUMN IF NOT EXISTS visit_limit INTEGER",
        "ALTER TABLE user_memberships ADD COLUMN IF NOT EXISTS price_paid DECIMAL(10,2) NOT NULL DEFAULT 0.00",
        "ALTER TABLE user_memberships ADD COLUMN IF NOT EXISTS visit_limit INTEGER",
        "ALTER TABLE attendance ADD COLUMN IF NOT EXISTS user_membership_id INTEGER REFERENCES user_memberships(id) ON DELETE SET NULL",
        """DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='memberships_visit_limit_positive' AND conrelid='memberships'::regclass) THEN
                ALTER TABLE memberships ADD CONSTRAINT memberships_visit_limit_positive CHECK (visit_limit IS NULL OR visit_limit > 0);
            END IF;
        END $$""",
        """DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='user_memberships_visit_limit_positive' AND conrelid='user_memberships'::regclass) THEN
                ALTER TABLE user_memberships ADD CONSTRAINT user_memberships_visit_limit_positive CHECK (visit_limit IS NULL OR visit_limit > 0);
            END IF;
        END $$""",
        """CREATE TABLE IF NOT EXISTS training_goals (
            id SERIAL PRIMARY KEY,
            user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR(120) NOT NULL,
            exercise VARCHAR(100) NOT NULL,
            target_value DECIMAL(10,2) NOT NULL CONSTRAINT training_goals_target_positive CHECK (target_value > 0),
            unit VARCHAR(30) NOT NULL,
            target_date DATE,
            status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CONSTRAINT training_goals_status_allowed CHECK (status IN ('ACTIVE','COMPLETED','ARCHIVED')),
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS training_goal_progress (
            id SERIAL PRIMARY KEY,
            goal_id INT NOT NULL REFERENCES training_goals(id) ON DELETE CASCADE,
            value DECIMAL(10,2) NOT NULL CONSTRAINT training_goal_progress_value_positive CHECK (value > 0),
            note TEXT,
            recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_user_memberships_user_status ON user_memberships(user_id, status)",
        "CREATE INDEX IF NOT EXISTS idx_attendance_membership ON attendance(user_membership_id)",
        "CREATE INDEX IF NOT EXISTS idx_training_goals_user ON training_goals(user_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_goal_progress_goal_date ON training_goal_progress(goal_id, recorded_at)",

        # migrate_2026_12_email_2fa_admin
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_blocked BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS blocked_reason VARCHAR(500)",
        "ALTER TABLE directions ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE",
        "ALTER TABLE classes ADD COLUMN IF NOT EXISTS is_cancelled BOOLEAN NOT NULL DEFAULT FALSE",
        """CREATE TABLE IF NOT EXISTS login_challenges (
            id VARCHAR(36) PRIMARY KEY,
            user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            code_hash VARCHAR(64) NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL,
            attempts INT NOT NULL DEFAULT 0,
            consumed_at TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_login_challenges_user_created ON login_challenges(user_id, created_at)",

        # migrate_2026_12_competition_archive
        "ALTER TABLE competitions ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE",

        # migrate_2026_12_support_chat
        """CREATE TABLE IF NOT EXISTS support_conversations (
            id SERIAL PRIMARY KEY,
            user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            subject VARCHAR(120) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'OPEN' CONSTRAINT support_conversations_status_allowed CHECK (status IN ('OPEN','CLOSED')),
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_support_conversations_user_updated ON support_conversations(user_id, updated_at)",
        """CREATE TABLE IF NOT EXISTS support_messages (
            id SERIAL PRIMARY KEY,
            conversation_id INT NOT NULL REFERENCES support_conversations(id) ON DELETE CASCADE,
            sender_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            body TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_support_messages_conversation_created ON support_messages(conversation_id, created_at)",

        # migrate_2026_12_optional_phone
        """DO $$ BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name='users' AND column_name='phone_number'
                AND is_nullable='NO'
            ) THEN
                ALTER TABLE users ALTER COLUMN phone_number DROP NOT NULL;
            END IF;
        END $$""",

        # migrate_2026_12_support_attachments
        """CREATE TABLE IF NOT EXISTS support_attachments (
            id SERIAL PRIMARY KEY,
            message_id INT NOT NULL REFERENCES support_messages(id) ON DELETE CASCADE,
            original_name VARCHAR(255) NOT NULL,
            stored_name VARCHAR(255) NOT NULL UNIQUE,
            content_type VARCHAR(100) NOT NULL,
            size INT NOT NULL CHECK (size > 0),
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_support_attachments_message ON support_attachments(message_id)",

        # migrate_2fa
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS twofa_enabled BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE login_challenges ADD COLUMN IF NOT EXISTS purpose VARCHAR(20) NOT NULL DEFAULT 'recovery'",
    ]

    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(__import__("sqlalchemy").text(stmt))


def bootstrap_admin_from_env() -> None:
    admin_phone = os.getenv("ADMIN_PHONE_NUMBER", "").strip()
    settings = {
        "email": os.getenv("ADMIN_EMAIL", "").strip().lower(),
        "password": os.getenv("ADMIN_PASSWORD", ""),
        "phone_number": normalize_phone_number(admin_phone) if admin_phone else "",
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
    if not 10 <= len(phone_digits(settings["phone_number"])) <= 15:
        raise RuntimeError("ADMIN_PHONE_NUMBER must contain 10 to 15 digits")

    db = SessionLocal()
    try:
        admin = db.query(UserDB).filter(UserDB.email == settings["email"]).first()
        if admin:
            if admin.role != "admin":
                raise RuntimeError("ADMIN_EMAIL is already assigned to a non-admin user")
            # Sync any fields that may have changed in .env
            admin.phone_number = settings["phone_number"]
            admin.first_name = settings["first_name"]
            admin.last_name = settings["last_name"]
            admin.password_hash = hash_password(settings["password"])
            db.commit()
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
