-- Создание базы данных и пользователя
-- Выполнять от имени postgres

CREATE DATABASE gossip_bot;
CREATE USER gossip_user WITH PASSWORD 'your_password_here';
GRANT ALL PRIVILEGES ON DATABASE gossip_bot TO gossip_user;

-- Подключение к БД
\c gossip_bot

-- Enum типы
CREATE TYPE user_status AS ENUM ('active', 'blocked');
CREATE TYPE post_status AS ENUM ('pending', 'approved', 'rejected');

-- Таблица пользователей
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(255),
    nickname VARCHAR(50) UNIQUE,
    nickname_last_change TIMESTAMP WITH TIME ZONE,
    promo_posts_left INTEGER NOT NULL DEFAULT 0,
    autoposts_left INTEGER NOT NULL DEFAULT 0,
    status user_status NOT NULL DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Индексы для users
CREATE INDEX idx_users_telegram_id ON users(telegram_id);
CREATE INDEX idx_users_nickname ON users(nickname);

-- Таблица постов
CREATE TABLE posts (
    id SERIAL PRIMARY KEY,
    author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    media_type VARCHAR(50),
    media_ids TEXT,
    is_promo BOOLEAN NOT NULL DEFAULT FALSE,
    status post_status NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    moderated_at TIMESTAMP WITH TIME ZONE,
    channel_message_id INTEGER
);

-- Индексы для posts
CREATE INDEX idx_posts_author_id ON posts(author_id);
CREATE INDEX idx_posts_status ON posts(status);
CREATE INDEX idx_posts_created_at ON posts(created_at);

-- Таблица анонимных сообщений
CREATE TABLE anonymous_messages (
    id SERIAL PRIMARY KEY,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    media_type VARCHAR(50),
    media_id VARCHAR(255),
    caption TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Индексы для anonymous_messages
CREATE INDEX idx_messages_sender_id ON anonymous_messages(sender_id);
CREATE INDEX idx_messages_receiver_id ON anonymous_messages(receiver_id);
CREATE INDEX idx_messages_created_at ON anonymous_messages(created_at);
CREATE INDEX idx_messages_sender_receiver ON anonymous_messages(sender_id, receiver_id);

-- Таблица блокировок
CREATE TABLE user_blocks (
    id SERIAL PRIMARY KEY,
    blocker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    blocked_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(blocker_id, blocked_id)
);

-- Индексы для user_blocks
CREATE INDEX idx_blocks_blocker_id ON user_blocks(blocker_id);
CREATE INDEX idx_blocks_blocked_id ON user_blocks(blocked_id);
CREATE INDEX idx_blocks_blocker_blocked ON user_blocks(blocker_id, blocked_id);

-- Таблица жалоб
CREATE TABLE reports (
    id SERIAL PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES anonymous_messages(id) ON DELETE CASCADE,
    reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reported_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(message_id, reporter_id)
);

-- Индексы для reports
CREATE INDEX idx_reports_message_id ON reports(message_id);
CREATE INDEX idx_reports_created_at ON reports(created_at);

-- Таблица логов спама
CREATE TABLE spam_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action_type VARCHAR(50) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Индексы для spam_logs
CREATE INDEX idx_spam_user_id ON spam_logs(user_id);
CREATE INDEX idx_spam_created_at ON spam_logs(created_at);
CREATE INDEX idx_spam_user_action_time ON spam_logs(user_id, action_type, created_at);

-- Таблица донатов Telegram Stars
CREATE TABLE star_donations (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount INTEGER NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'XTR',
    invoice_payload VARCHAR(255),
    telegram_payment_charge_id VARCHAR(255) NOT NULL UNIQUE,
    provider_payment_charge_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Индексы для star_donations
CREATE INDEX idx_star_donations_user_id ON star_donations(user_id);
CREATE INDEX idx_star_donations_created_at ON star_donations(created_at);
CREATE INDEX idx_star_donations_user_time ON star_donations(user_id, created_at);

-- Триггер для очистки старых spam_logs (старше 24 часов)
CREATE OR REPLACE FUNCTION cleanup_old_spam_logs()
RETURNS void AS $$
BEGIN
    DELETE FROM spam_logs 
    WHERE created_at < NOW() - INTERVAL '24 hours';
END;
$$ LANGUAGE plpgsql;

-- Можно настроить cron job для периодической очистки
-- Или вызывать вручную: SELECT cleanup_old_spam_logs();

-- Полезные запросы для администратора

-- 1. Статистика пользователей
CREATE OR REPLACE VIEW user_stats AS
SELECT 
    COUNT(*) as total_users,
    COUNT(*) FILTER (WHERE status = 'active') as active_users,
    COUNT(*) FILTER (WHERE status = 'blocked') as blocked_users,
    COUNT(*) FILTER (WHERE nickname IS NULL) as without_nickname
FROM users;

-- 2. Статистика постов
CREATE OR REPLACE VIEW post_stats AS
SELECT 
    COUNT(*) as total_posts,
    COUNT(*) FILTER (WHERE status = 'pending') as pending_posts,
    COUNT(*) FILTER (WHERE status = 'approved') as approved_posts,
    COUNT(*) FILTER (WHERE status = 'rejected') as rejected_posts
FROM posts;

-- 3. Активные пользователи за последние 7 дней
CREATE OR REPLACE VIEW active_users_week AS
SELECT DISTINCT u.telegram_id, u.nickname, u.username
FROM users u
LEFT JOIN posts p ON u.id = p.author_id
LEFT JOIN anonymous_messages am ON u.id = am.sender_id
WHERE 
    p.created_at > NOW() - INTERVAL '7 days'
    OR am.created_at > NOW() - INTERVAL '7 days';

-- 4. Топ авторов постов
CREATE OR REPLACE VIEW top_post_authors AS
SELECT 
    u.nickname,
    u.telegram_id,
    COUNT(p.id) as post_count
FROM users u
JOIN posts p ON u.id = p.author_id
WHERE p.status = 'approved'
GROUP BY u.id, u.nickname, u.telegram_id
ORDER BY post_count DESC
LIMIT 10;

-- Grants для gossip_user
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO gossip_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO gossip_user;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO gossip_user;

-- Комментарии к таблицам
COMMENT ON TABLE users IS 'Пользователи бота';
COMMENT ON TABLE posts IS 'Посты для публикации в канале';
COMMENT ON TABLE anonymous_messages IS 'Анонимные сообщения между пользователями';
COMMENT ON TABLE user_blocks IS 'Блокировки пользователей друг другом';
COMMENT ON TABLE reports IS 'Жалобы на сообщения';
COMMENT ON TABLE spam_logs IS 'Логи действий для антиспам системы';
COMMENT ON TABLE star_donations IS 'Донаты Telegram Stars';

COMMENT ON COLUMN users.telegram_id IS 'Уникальный ID пользователя в Telegram';
COMMENT ON COLUMN users.nickname IS 'Псевдоним пользователя (уникальный)';
COMMENT ON COLUMN users.nickname_last_change IS 'Дата последней смены псевдонима (cooldown 7 дней)';

COMMENT ON COLUMN anonymous_messages.sender_id IS 'Отправитель (анонимен для получателя)';
COMMENT ON COLUMN anonymous_messages.receiver_id IS 'Получатель сообщения';

COMMENT ON COLUMN user_blocks.blocker_id IS 'Кто заблокировал';
COMMENT ON COLUMN user_blocks.blocked_id IS 'Кого заблокировали';

COMMENT ON COLUMN reports.message_id IS 'ID сообщения, на которое пожаловались';
COMMENT ON COLUMN reports.reporter_id IS 'Кто пожаловался (получатель)';
COMMENT ON COLUMN reports.reported_id IS 'На кого пожаловались (отправитель)';

-- Миграции для обновления существующей БД
-- Добавить колонки привилегий и медиа-полей
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS promo_posts_left INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS autoposts_left INTEGER NOT NULL DEFAULT 0;

ALTER TABLE posts
    ADD COLUMN IF NOT EXISTS is_promo BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE anonymous_messages
    ADD COLUMN IF NOT EXISTS media_type VARCHAR(50),
    ADD COLUMN IF NOT EXISTS media_id VARCHAR(255),
    ADD COLUMN IF NOT EXISTS caption TEXT;
