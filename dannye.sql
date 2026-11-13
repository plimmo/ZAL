INSERT INTO users (first_name, last_name, phone_number, email, password_hash) VALUES
('Михаил', 'Плиммов', '+79659733445', 'freeplimmo@gmail.com', 'hashed123456789'),
('Александр', 'Петров', '+79651234567', 'alexander.petrov@gmail.com', 'hashed987654321'),
('Иван', 'Сидоров', '+79659876543', 'ivan.sidorov@gmail.com', 'hashed456789123');

INSERT INTO memberships (name, description, duration_days, price) VALUES
('Базовое членство', 'Доступ к базовым функциям и услугам.', 30, 29.99),
('Премиум членство', 'Расширенные функции и приоритетный доступ.', 90, 79.99),
('VIP членство', 'Все функции и эксклюзивные привилегии.', 365, 299.99);

INSERT INTO user_memberships (user_id, membership_id, start_date, end_date) VALUES
(1, 1, '2024-01-01', '2024-01-31'),
(2, 2, '2024-02-01', '2024-04-30'),
(3, 3, '2024-03-01', '2025-02-28');

INSERT INTO classes (class_name, instructor_name, start_time, end_time, schedule, capacity, room) VALUES
('Йога для начинающих', 'Анна Иванова', '2024-06-01 10:00:00', '2024-06-01 11:00:00', '2024-06-01 10:00:00', 20, 'Зал А'),
('Силовая тренировка', 'Петр Смирнов', '2024-06-02 14:00:00', '2024-06-02 15:30:00', '2024-06-02 14:00:00', 15, 'Зал Б'),
('Кардио сессия', 'Екатерина Кузнецова', '2024-06-03 18:00:00', '2024-06-03 19:00:00', '2024-06-03 18:00:00', 25, 'Зал В');

INSERT INTO bookings (user_id, class_id, booking_time, status) VALUES
(1, 1, '2024-05-25 09:00:00', 'CONFIRMED'),
(2, 2, '2024-05-26 13:00:00', 'CONFIRMED'),
(3, 3, '2024-05-27 17:00:00', 'CANCELLED');