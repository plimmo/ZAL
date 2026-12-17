-- =============================================
-- ZAL — Схема базы данных
-- =============================================

-- Пользователи (с поддержкой ролей)
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone_number VARCHAR(20) UNIQUE,
    email VARCHAR(100) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'client'
        CONSTRAINT users_role_allowed CHECK (role IN ('client', 'trainer', 'admin')),
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    is_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    blocked_reason VARCHAR(500),
    twofa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    birth_date DATE,
    student_id VARCHAR(50),                     -- номер студ. билета (для скидки)
    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Тренеры
CREATE TABLE trainers (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(id) ON DELETE SET NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    specialization TEXT,
    bio TEXT,
    photo_url VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE,
    UNIQUE (first_name, last_name)
);

-- Направления (армрестлинг, йога, бокс и т.д.)
CREATE TABLE directions (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    icon VARCHAR(50),
    color VARCHAR(20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- Абонементы
CREATE TABLE memberships (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    duration_days INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    direction_id INT REFERENCES directions(id) ON DELETE SET NULL,
    visit_limit INT CONSTRAINT memberships_visit_limit_positive
        CHECK (visit_limit IS NULL OR visit_limit > 0),
    is_active BOOLEAN DEFAULT TRUE
);

-- Купленные абонементы
CREATE TABLE user_memberships (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    membership_id INT NOT NULL REFERENCES memberships(id) ON DELETE CASCADE,
    start_date DATE NOT NULL,
    end_date TIMESTAMP NOT NULL,
    status VARCHAR(20) DEFAULT 'ACTIVE',
    discount_applied DECIMAL(5, 2) DEFAULT 0.00,  -- размер скидки в %
    promo_id INT,                                  -- ссылка на акцию (FK ниже)
    price_paid DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    visit_limit INT CONSTRAINT user_memberships_visit_limit_positive
        CHECK (visit_limit IS NULL OR visit_limit > 0),
    purchase_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Занятия (расписание)
CREATE TABLE classes (
    id SERIAL PRIMARY KEY,
    class_name VARCHAR(100) NOT NULL,
    trainer_id INT REFERENCES trainers(id) ON DELETE SET NULL,
    instructor_name VARCHAR(100) NOT NULL,          -- дублируем для удобства
    direction_id INT REFERENCES directions(id) ON DELETE SET NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    schedule TIMESTAMP NOT NULL,
    capacity INT NOT NULL,
    room VARCHAR(50) NOT NULL,
    is_cancelled BOOLEAN NOT NULL DEFAULT FALSE
);

-- Записи на занятия
CREATE TABLE bookings (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    class_id INT NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    booking_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) DEFAULT 'CONFIRMED',
    UNIQUE (user_id, class_id)
);

-- Акции и скидки
CREATE TABLE promotions (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    discount_percent DECIMAL(5, 2),               -- % скидки (NULL если фикс. сумма)
    discount_fixed DECIMAL(10, 2),                -- фиксированная скидка в руб.
    promo_type VARCHAR(50) NOT NULL,              -- birthday | student | referral | accumulative | trial | seasonal
    is_active BOOLEAN DEFAULT TRUE,
    valid_from DATE,
    valid_until DATE
);

-- Добавляем FK из user_memberships на promotions
ALTER TABLE user_memberships
    ADD CONSTRAINT fk_promo FOREIGN KEY (promo_id) REFERENCES promotions(id) ON DELETE SET NULL;

-- Соревнования
CREATE TABLE competitions (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    direction_id INT REFERENCES directions(id) ON DELETE SET NULL,
    event_date DATE NOT NULL,
    location VARCHAR(255),
    is_open BOOLEAN DEFAULT TRUE,                 -- открыта ли регистрация
    is_active BOOLEAN NOT NULL DEFAULT TRUE       -- не архивировано
);

-- Регистрация на соревнования
CREATE TABLE competition_registrations (
    id SERIAL PRIMARY KEY,
    competition_id INT NOT NULL REFERENCES competitions(id) ON DELETE CASCADE,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (competition_id, user_id)
);

-- Пробные занятия (300 руб.)
CREATE TABLE trial_requests (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50),
    phone_number VARCHAR(20) NOT NULL,
    email VARCHAR(100),
    direction_id INT REFERENCES directions(id) ON DELETE SET NULL,
    desired_date DATE,
    price DECIMAL(10, 2) DEFAULT 300.00,
    status VARCHAR(20) DEFAULT 'PENDING',          -- PENDING | CONFIRMED | COMPLETED | CANCELLED
    user_id INT REFERENCES users(id) ON DELETE SET NULL,  -- если уже зарегистрирован
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Отзывы
CREATE TABLE reviews (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(id) ON DELETE SET NULL,
    author_name VARCHAR(100),                      -- если не авторизован
    text TEXT NOT NULL,
    rating SMALLINT CHECK (rating BETWEEN 1 AND 5),
    status VARCHAR(20) DEFAULT 'PENDING',          -- PENDING | APPROVED | REJECTED
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Посещаемость (чек-ин)
CREATE TABLE attendance (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    class_id INT REFERENCES classes(id) ON DELETE SET NULL,  -- NULL = свободное посещение
    user_membership_id INT REFERENCES user_memberships(id) ON DELETE SET NULL,
    check_in_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    check_out_time TIMESTAMP
);

-- Уведомления
CREATE TABLE notifications (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type VARCHAR(50) NOT NULL,                     -- membership_expiry | booking_reminder | promo | system
    message TEXT NOT NULL,
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Баланс пользователя
CREATE TABLE user_balance (
    id         SERIAL PRIMARY KEY,
    user_id    INT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    amount     DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- История транзакций
CREATE TABLE balance_transactions (
    id         SERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type       VARCHAR(20) NOT NULL,   -- topup | purchase | refund
    amount     DECIMAL(10, 2) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Коды подтверждения входа по email (используются однократно и имеют срок действия)
CREATE TABLE login_challenges (
    id VARCHAR(36) PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,
    attempts INT NOT NULL DEFAULT 0,
    consumed_at TIMESTAMP
);
CREATE INDEX idx_login_challenges_user_created
    ON login_challenges(user_id, created_at);

-- Цели и замеры прогресса пользователей
CREATE TABLE training_goals (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(120) NOT NULL,
    exercise VARCHAR(100) NOT NULL,
    target_value DECIMAL(10, 2) NOT NULL
        CONSTRAINT training_goals_target_positive CHECK (target_value > 0),
    unit VARCHAR(30) NOT NULL,
    target_date DATE,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CONSTRAINT training_goals_status_allowed
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'ARCHIVED')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE training_goal_progress (
    id SERIAL PRIMARY KEY,
    goal_id INT NOT NULL REFERENCES training_goals(id) ON DELETE CASCADE,
    value DECIMAL(10, 2) NOT NULL
        CONSTRAINT training_goal_progress_value_positive CHECK (value > 0),
    note TEXT,
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_user_memberships_user_status ON user_memberships(user_id, status);
CREATE INDEX idx_attendance_membership ON attendance(user_membership_id);
CREATE INDEX idx_training_goals_user ON training_goals(user_id, created_at);
CREATE INDEX idx_goal_progress_goal_date ON training_goal_progress(goal_id, recorded_at);

-- Обращения пользователей в поддержку
CREATE TABLE support_conversations (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN'
        CONSTRAINT support_conversations_status_allowed
        CHECK (status IN ('OPEN', 'CLOSED')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_support_conversations_user_updated
    ON support_conversations(user_id, updated_at);

CREATE TABLE support_messages (
    id SERIAL PRIMARY KEY,
    conversation_id INT NOT NULL
        REFERENCES support_conversations(id) ON DELETE CASCADE,
    sender_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_support_messages_conversation_created
    ON support_messages(conversation_id, created_at);

CREATE TABLE support_attachments (
    id SERIAL PRIMARY KEY,
    message_id INT NOT NULL
        REFERENCES support_messages(id) ON DELETE CASCADE,
    original_name VARCHAR(255) NOT NULL,
    stored_name VARCHAR(255) NOT NULL UNIQUE,
    content_type VARCHAR(100) NOT NULL,
    size INT NOT NULL CHECK (size > 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_support_attachments_message
    ON support_attachments(message_id);
