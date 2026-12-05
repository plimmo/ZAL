BEGIN;

ALTER TABLE memberships
    ADD COLUMN IF NOT EXISTS visit_limit INTEGER;
ALTER TABLE user_memberships
    ADD COLUMN IF NOT EXISTS price_paid DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    ADD COLUMN IF NOT EXISTS visit_limit INTEGER;
ALTER TABLE attendance
    ADD COLUMN IF NOT EXISTS user_membership_id INTEGER
        REFERENCES user_memberships(id) ON DELETE SET NULL;

UPDATE users SET role = 'client' WHERE role IS NULL;
ALTER TABLE users ALTER COLUMN role SET DEFAULT 'client';
ALTER TABLE users ALTER COLUMN role SET NOT NULL;

INSERT INTO user_balance (user_id, amount)
SELECT id, 0.00 FROM users
ON CONFLICT (user_id) DO NOTHING;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'memberships_visit_limit_positive'
          AND conrelid = 'memberships'::regclass
    ) THEN
        ALTER TABLE memberships
            ADD CONSTRAINT memberships_visit_limit_positive
            CHECK (visit_limit IS NULL OR visit_limit > 0);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'user_memberships_visit_limit_positive'
          AND conrelid = 'user_memberships'::regclass
    ) THEN
        ALTER TABLE user_memberships
            ADD CONSTRAINT user_memberships_visit_limit_positive
            CHECK (visit_limit IS NULL OR visit_limit > 0);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'users_role_allowed'
          AND conrelid = 'users'::regclass
    ) THEN
        ALTER TABLE users
            ADD CONSTRAINT users_role_allowed
            CHECK (role IN ('client', 'trainer', 'admin'));
    END IF;
END $$;

UPDATE memberships
SET visit_limit = 8
WHERE name = 'Вводный курс' AND visit_limit IS NULL;

UPDATE user_memberships
SET end_date = end_date::date + TIME '23:59:59.999999'
WHERE end_date = date_trunc('day', end_date);

UPDATE user_memberships um
SET visit_limit = m.visit_limit,
    price_paid = COALESCE((
        SELECT ROUND(
            CASE
                WHEN p.discount_fixed IS NOT NULL
                    THEN GREATEST(m.price - p.discount_fixed, 0)
                WHEN p.discount_percent IS NOT NULL
                    THEN m.price * (100 - p.discount_percent) / 100
                ELSE m.price * (100 - COALESCE(um.discount_applied, 0)) / 100
            END,
            2
        )
        FROM promotions p
        WHERE p.id = um.promo_id
    ), ROUND(m.price * (100 - COALESCE(um.discount_applied, 0)) / 100, 2))
FROM memberships m
WHERE m.id = um.membership_id
  AND um.price_paid = 0.00;

UPDATE attendance a
SET user_membership_id = (
    SELECT um.id
    FROM user_memberships um
    JOIN memberships m ON m.id = um.membership_id
    LEFT JOIN classes c ON c.id = a.class_id
    WHERE um.user_id = a.user_id
      AND um.start_date <= a.check_in_time::date
      AND um.end_date::date >= a.check_in_time::date
      AND (a.class_id IS NULL OR m.direction_id = c.direction_id OR m.direction_id IN (12, 14))
    ORDER BY um.end_date, um.id
    LIMIT 1
)
WHERE a.user_membership_id IS NULL;

CREATE TABLE IF NOT EXISTS training_goals (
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
CREATE TABLE IF NOT EXISTS training_goal_progress (
    id SERIAL PRIMARY KEY,
    goal_id INT NOT NULL REFERENCES training_goals(id) ON DELETE CASCADE,
    value DECIMAL(10, 2) NOT NULL
        CONSTRAINT training_goal_progress_value_positive CHECK (value > 0),
    note TEXT,
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_user_memberships_user_status
    ON user_memberships(user_id, status);
CREATE INDEX IF NOT EXISTS idx_attendance_membership
    ON attendance(user_membership_id);
CREATE INDEX IF NOT EXISTS idx_training_goals_user
    ON training_goals(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_goal_progress_goal_date
    ON training_goal_progress(goal_id, recorded_at);

COMMIT;
