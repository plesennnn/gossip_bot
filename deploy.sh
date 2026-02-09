#!/bin/bash

# Скрипт быстрого развёртывания бота на VPS
# Использование: bash deploy.sh

set -e

echo "🌿 Развёртывание бота 'Сплетни теплицы'"
echo "======================================="

# Проверка прав root
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Запустите скрипт с правами sudo"
    exit 1
fi

# Обновление системы
echo "📦 Обновление системы..."
apt update && apt upgrade -y

# Установка зависимостей
echo "📦 Установка зависимостей..."
apt install -y python3.11 python3.11-venv python3-pip postgresql postgresql-contrib

# Настройка PostgreSQL
echo "🗄️ Настройка PostgreSQL..."
read -p "Введите пароль для БД: " DB_PASSWORD

sudo -u postgres psql <<EOF
CREATE DATABASE gossip_bot;
CREATE USER gossip_user WITH PASSWORD '$DB_PASSWORD';
GRANT ALL PRIVILEGES ON DATABASE gossip_bot TO gossip_user;
\q
EOF

# Создание виртуального окружения
echo "🐍 Создание виртуального окружения..."
python3.11 -m venv venv
source venv/bin/activate

# Установка пакетов
echo "📦 Установка Python-пакетов..."
pip install -r requirements.txt

# Настройка .env
echo "⚙️ Настройка конфигурации..."
cp .env.example .env

read -p "Введите BOT_TOKEN: " BOT_TOKEN
read -p "Введите ADMIN_IDS (через запятую): " ADMIN_IDS
read -p "Введите CHANNEL_ID: " CHANNEL_ID

cat > .env <<EOF
BOT_TOKEN=$BOT_TOKEN
ADMIN_IDS=$ADMIN_IDS
CHANNEL_ID=$CHANNEL_ID

DB_HOST=localhost
DB_PORT=5432
DB_NAME=gossip_bot
DB_USER=gossip_user
DB_PASSWORD=$DB_PASSWORD

NICKNAME_COOLDOWN_DAYS=7
MAX_MESSAGE_LENGTH=4000
SPAM_THRESHOLD=5
STARS_MONTHLY_GOAL=750
EOF

# Создание systemd сервиса
echo "🚀 Создание systemd сервиса..."
CURRENT_USER=$(logname)
CURRENT_DIR=$(pwd)

cat > /etc/systemd/system/gossip-bot.service <<EOF
[Unit]
Description=Gossip Bot Telegram
After=network.target postgresql.service

[Service]
Type=simple
User=$CURRENT_USER
WorkingDirectory=$CURRENT_DIR
Environment="PATH=$CURRENT_DIR/venv/bin"
ExecStart=$CURRENT_DIR/venv/bin/python bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Запуск сервиса
echo "▶️ Запуск бота..."
systemctl daemon-reload
systemctl enable gossip-bot
systemctl start gossip-bot

# Проверка статуса
sleep 2
systemctl status gossip-bot --no-pager

echo ""
echo "✅ Развёртывание завершено!"
echo ""
echo "📋 Полезные команды:"
echo "  sudo systemctl status gossip-bot    - статус бота"
echo "  sudo systemctl restart gossip-bot   - перезапуск"
echo "  sudo journalctl -u gossip-bot -f    - просмотр логов"
echo ""
