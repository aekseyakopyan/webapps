# 🚀 Руководство по развертыванию Content Bot

## 📋 Требования к серверу

### Минимальные требования
- **ОС**: Ubuntu 20.04+ / CentOS 7+ / Debian 10+
- **RAM**: 2GB минимум, 4GB рекомендуется
- **Диск**: 10GB свободного места
- **CPU**: 2 ядра минимум
- **Сеть**: стабильное интернет-соединение

### Необходимое ПО
- Docker 20.10+
- Docker Compose 2.0+
- Git

## 🔧 Подготовка сервера

### 1. Установка Docker
```bash
# Ubuntu/Debian
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# CentOS/RHEL
sudo yum install -y docker
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -aG docker $USER
```

### 2. Установка Docker Compose
```bash
# Скачиваем последнюю версию
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Проверяем установку
docker-compose --version
```

## 📦 Развертывание проекта

### 1. Клонирование репозитория
```bash
git clone <your-repository-url>
cd webapp
```

### 2. Настройка окружения

#### Создание .env файла
```bash
cp .env.example .env
nano .env  # или vim .env
```

#### Обязательные настройки в .env
```env
# ✅ ОБЯЗАТЕЛЬНО: Telegram Bot Token
TELEGRAM_BOT_TOKEN=1234567890:AAEhBOweik6ad9r_QVMESDEs6c-WJrh8vFQ

# ✅ ОБЯЗАТЕЛЬНО: Один из API для транскрибации
CHATESS_API_KEY=sk-your-chatess-api-key-here
# ИЛИ
OPENAI_API_KEY=sk-your-openai-api-key-here

# 🔧 База данных (можно оставить по умолчанию)
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/content_bot
REDIS_URL=redis://redis:6379

# 📱 Опционально: Социальные сети
VK_ACCESS_TOKEN=your_vk_access_token
INSTAGRAM_ACCESS_TOKEN=your_instagram_token
FACEBOOK_ACCESS_TOKEN=your_facebook_token
```

### 3. Получение Telegram Bot Token

1. Откройте [@BotFather](https://t.me/BotFather) в Telegram
2. Отправьте команду `/newbot`
3. Введите имя бота: `Your Content Bot`
4. Введите username: `your_content_bot`
5. Скопируйте полученный токен в `.env` файл

### 4. Получение API ключей

#### Chatess.ai (рекомендуется)
1. Зарегистрируйтесь на [chatess.ai](https://chatess.ai)
2. Получите бесплатный API ключ
3. Добавьте в `CHATESS_API_KEY`

#### OpenAI (альтернатива)
1. Зарегистрируйтесь на [platform.openai.com](https://platform.openai.com)
2. Создайте API ключ в разделе API Keys
3. Добавьте в `OPENAI_API_KEY`

### 5. Запуск приложения

#### Быстрый запуск
```bash
chmod +x start.sh
./start.sh
```

#### Ручной запуск
```bash
# Остановка существующих контейнеров
docker-compose down

# Сборка и запуск
docker-compose up --build -d

# Проверка статуса
docker-compose ps
```

### 6. Проверка работоспособности

```bash
# Проверка здоровья сервисов
curl http://localhost:8000/health

# Проверка API
curl http://localhost:8000/

# Логи приложения
docker-compose logs app

# Логи Celery worker
docker-compose logs celery_worker
```

## 🌐 Настройка продакшена

### 1. Настройка доменного имени

#### Nginx конфигурация
```nginx
server {
    listen 80;
    server_name your-bot-domain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 2. SSL сертификат (Let's Encrypt)
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-bot-domain.com
```

### 3. Настройка webhook

#### Установка webhook через API
```bash
curl -X POST https://your-bot-domain.com/api/webhook/set \
  -H "Content-Type: application/json" \
  -d '{"url": "https://your-bot-domain.com/api/webhook"}'
```

#### Проверка webhook
```bash
curl https://your-bot-domain.com/api/webhook/info
```

### 4. Настройка автозапуска

#### Systemd сервис
```bash
sudo nano /etc/systemd/system/content-bot.service
```

```ini
[Unit]
Description=Content Bot
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/path/to/your/webapp
ExecStart=/usr/local/bin/docker-compose up -d
ExecStop=/usr/local/bin/docker-compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable content-bot.service
sudo systemctl start content-bot.service
```

## 🔍 Мониторинг и обслуживание

### Полезные команды

```bash
# Статус сервисов
docker-compose ps

# Логи в реальном времени
docker-compose logs -f app

# Перезапуск сервиса
docker-compose restart app

# Обновление кода
git pull
docker-compose up --build -d

# Подключение к базе данных
docker-compose exec postgres psql -U postgres -d content_bot

# Выполнение команд в контейнере
docker-compose exec app bash

# Очистка логов Docker
docker system prune -f
```

### Резервное копирование

#### База данных
```bash
# Создание бэкапа
docker-compose exec postgres pg_dump -U postgres content_bot > backup_$(date +%Y%m%d).sql

# Восстановление
docker-compose exec -T postgres psql -U postgres content_bot < backup_20240115.sql
```

#### Файлы
```bash
# Бэкап static файлов
tar -czf static_backup_$(date +%Y%m%d).tar.gz static/

# Бэкап всего проекта
tar -czf content_bot_backup_$(date +%Y%m%d).tar.gz --exclude='.git' .
```

## 🛠️ Устранение неисправностей

### Частые проблемы

#### 1. Контейнер app не запускается
```bash
# Проверяем логи
docker-compose logs app

# Проверяем .env файл
cat .env

# Пересобираем образ
docker-compose build app --no-cache
```

#### 2. База данных недоступна
```bash
# Проверяем статус PostgreSQL
docker-compose logs postgres

# Перезапускаем БД
docker-compose restart postgres

# Проверяем подключение
docker-compose exec postgres psql -U postgres -c "SELECT 1;"
```

#### 3. Webhook не работает
```bash
# Проверяем статус webhook
curl https://your-domain.com/api/webhook/info

# Переустанавливаем webhook
curl -X DELETE https://your-domain.com/api/webhook
curl -X POST https://your-domain.com/api/webhook/set -d '{"url":"https://your-domain.com/api/webhook"}'
```

#### 4. Celery задачи не выполняются
```bash
# Проверяем worker
docker-compose logs celery_worker

# Перезапускаем worker
docker-compose restart celery_worker

# Проверяем Redis
docker-compose exec redis redis-cli ping
```

## 📊 Масштабирование

### Увеличение производительности

#### Больше Celery workers
```yaml
# В docker-compose.yml
celery_worker_1:
  # ... существующая конфигурация
celery_worker_2:
  # ... копия с другим именем контейнера
```

#### Оптимизация базы данных
```yaml
postgres:
  environment:
    - POSTGRES_SHARED_PRELOAD_LIBRARIES=pg_stat_statements
    - POSTGRES_MAX_CONNECTIONS=200
```

### Мониторинг ресурсов
```bash
# Использование CPU и памяти
docker stats

# Размер логов
docker-compose exec app du -sh /var/log/

# Статистика БД
docker-compose exec postgres psql -U postgres -c "SELECT * FROM pg_stat_activity;"
```

## 🚨 Безопасность

### Рекомендации по безопасности

1. **Используйте сильные пароли** для БД в продакшене
2. **Ограничьте доступ** к портам (только 80, 443, 22)
3. **Регулярно обновляйте** Docker образы
4. **Настройте файрвол** (ufw/iptables)
5. **Мониторьте логи** на подозрительную активность

### Обновление секретов
```bash
# Генерация нового пароля БД
openssl rand -base64 32

# Обновление .env и перезапуск
nano .env
docker-compose down
docker-compose up -d
```

## 📞 Поддержка

При возникновении проблем:

1. **Проверьте логи**: `docker-compose logs`
2. **Убедитесь в правильности .env**: `cat .env`
3. **Проверьте статус**: `curl localhost:8000/health`
4. **Обратитесь к документации**: `README.md`
5. **Создайте issue** в репозитории