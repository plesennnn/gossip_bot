#!/bin/bash

# Автоматическая установка бота "Сплетни теплицы"
# Для Ubuntu 24.04
# Использование: sudo bash install.sh

set -e

echo "🌿 Установка бота 'Сплетни теплицы'"
echo "===================================="
echo ""

# Проверка прав root
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Запустите с sudo: sudo bash install.sh"
    exit 1
fi

# Получаем имя обычного пользователя
REAL_USER=$(logname 2>/dev/null || echo $SUDO_USER)
INSTALL_DIR="/home/$REAL_USER/gossip_bot"

echo "📦 1/6 Обновление системы..."
apt update -qq
apt upgrade -y -qq

echo "📦 2/6 Установка зависимостей..."
apt install -y python3 python3-venv
python3 -m venv venv

echo "🗄️ 3/6 Настройка PostgreSQL..."
# Пароль для БД
DB_PASSWORD="gossip_secure_2025"

# Создание базы данных
sudo -u postgres psql << EOF
DROP DATABASE IF EXISTS gossip_bot;
DROP USER IF EXISTS gossip_user;
CREATE DATABASE gossip_bot;
CREATE USER gossip_user WITH PASSWORD '$DB_PASSWORD';
GRANT ALL PRIVILEGES ON DATABASE gossip_bot TO gossip_user;
ALTER DATABASE gossip_bot OWNER TO gossip_user;
\c gossip_bot
GRANT ALL ON SCHEMA public TO gossip_user;
EOF

echo "✅ База данных создана"

echo "🐍 4/6 Установка Python-зависимостей..."
INSTALL_DIR="/home/gossip_bot"
cd $INSTALL_DIR

# Создаём venv от имени пользователя
sudo -u $REAL_USER python3 -m venv venv
source venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt

echo "⚙️ 5/6 Проверка конфигурации..."
if [ ! -f .env ]; then
    echo "❌ Файл .env не найден!"
    echo "Создайте файл .env с настройками:"
    echo "  - BOT_TOKEN"
    echo "  - ADMIN_IDS"
    echo "  - CHANNEL_ID"
    exit 1
fi

# Проверяем обязательные параметры
if ! grep -q "^CHANNEL_ID=" .env || grep -q "CHANNEL_ID=@your_channel" .env; then
    echo ""
    echo "⚠️ ВАЖНО: Укажите CHANNEL_ID в .env файле!"
    echo "   Формат для публичного канала: CHANNEL_ID=@channel_username"
    echo "   Формат для приватного: CHANNEL_ID=-1001234567890"
    echo ""
    read -p "Введите ID или username канала: " CHANNEL_INPUT
    sed -i "s|CHANNEL_ID=.*|CHANNEL_ID=$CHANNEL_INPUT|" .env
fi

# Проверяем ADMIN_IDS
if ! grep -q "^ADMIN_IDS=" .env; then
    echo ""
    echo "⚠️ ВАЖНО: Укажите ADMIN_IDS в .env файле (через запятую)!"
    echo ""
fi

echo "🚀 6/6 Создание systemd сервиса..."
cat > /etc/systemd/system/gossip-bot.service << EOF
[Unit]
Description=Gossip Bot Telegram
After=network.target postgresql.service

[Service]
Type=simple
User=$REAL_USER
WorkingDirectory=$INSTALL_DIR
Environment="PATH=$INSTALL_DIR/venv/bin"
ExecStart=$INSTALL_DIR/venv/bin/python bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Устанавливаем правильные права
chown -R $REAL_USER:$REAL_USER $INSTALL_DIR

# Запускаем сервис
systemctl daemon-reload
systemctl enable gossip-bot
systemctl start gossip-bot

echo ""
echo "✅ Установка завершена!"
echo ""
echo "📊 Проверка статуса:"
sleep 2
systemctl status gossip-bot --no-pager -l

echo ""
echo "📋 Полезные команды:"
echo "  sudo systemctl status gossip-bot    - статус"
echo "  sudo systemctl restart gossip-bot   - перезапуск"
echo "  sudo systemctl stop gossip-bot      - остановка"
echo "  sudo journalctl -u gossip-bot -f    - логи в реальном времени"
echo "  sudo journalctl -u gossip-bot -n 50 - последние 50 строк логов"
echo ""
echo "🎯 Следующие шаги:"
echo "1. Найдите бота в Telegram и отправьте /start"
echo "2. Установите псевдоним"
echo "3. Проверьте создание поста (уйдёт на модерацию)"
echo "4. Проверьте анонимные сообщения"
echo ""
