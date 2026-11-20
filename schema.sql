-- =============================================
-- ZAL — Схема базы данных
-- =============================================

-- Пользователи (с поддержкой ролей)
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    phone_number VARCHAR(20) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) DEFAULT 'client',          -- client | trainer | admin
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
    is_active BOOLEAN DEFAULT TRUE
);

-- Направления (армрестлинг, йога, бокс и т.д.)
CREATE TABLE directions (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    icon VARCHAR(50),
    color VARCHAR(20)
);

-- Абонементы
CREATE TABLE memberships (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    duration_days INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    direction_id INT REFERENCES directions(id) ON DELETE SET NULL,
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
    room VARCHAR(50) NOT NULL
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
    is_open BOOLEAN DEFAULT TRUE                  -- открыта ли регистрация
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
