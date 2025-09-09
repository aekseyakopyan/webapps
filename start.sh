#!/bin/bash

# Content Bot Startup Script

echo "🚀 Запуск Content Bot..."

# Проверяем наличие .env файла
if [ ! -f ".env" ]; then
    echo "⚠️  Файл .env не найден. Копируем из примера..."
    cp .env.example .env
    echo "✏️  Отредактируйте файл .env с вашими настройками"
    exit 1
fi

# Проверяем Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен. Установите Docker и Docker Compose"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose не установлен"
    exit 1
fi

echo "✅ Проверки пройдены"

# Создаем необходимые директории
mkdir -p temp_files static

echo "📦 Сборка и запуск контейнеров..."

# Останавливаем существующие контейнеры
docker-compose down

# Собираем и запускаем
docker-compose up --build -d

echo "⏳ Ожидание инициализации сервисов..."
sleep 10

# Проверяем статус
echo "🔍 Проверка статуса сервисов..."
docker-compose ps

# Проверяем здоровье приложения
echo "🏥 Проверка здоровья приложения..."
sleep 5

if curl -f http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ Content Bot успешно запущен!"
    echo ""
    echo "📊 Доступные эндпоинты:"
    echo "   - Главная страница: http://localhost:8000"
    echo "   - Проверка здоровья: http://localhost:8000/health"
    echo "   - API документация: http://localhost:8000/docs"
    echo "   - Admin панель: http://localhost:8000/admin/stats"
    echo ""
    echo "📋 Полезные команды:"
    echo "   docker-compose logs app          # Логи приложения"
    echo "   docker-compose logs celery_worker # Логи Celery"
    echo "   docker-compose stop              # Остановить"
    echo "   docker-compose down              # Остановить и удалить контейнеры"
else
    echo "❌ Ошибка запуска. Проверьте логи:"
    echo "   docker-compose logs app"
    exit 1
fi