#!/bin/bash

# Обновление зависимостей и перезапуск сервиса
# Использование: sudo bash update_deps.sh

set -e

if [ "$EUID" -ne 0 ]; then
    echo "❌ Запустите с sudo: sudo bash update_deps.sh"
    exit 1
fi

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$APP_DIR/venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "❌ Виртуальное окружение не найдено: $VENV_DIR"
    exit 1
fi

echo "🐍 Обновление зависимостей..."
source "$VENV_DIR/bin/activate"
pip install --upgrade pip
pip install -r "$APP_DIR/requirements.txt"

echo "🔄 Перезапуск сервиса..."
systemctl restart gossip-bot

echo "✅ Готово"
