from celery import Celery
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

# Создание Celery приложения
celery_app = Celery(
    "content_bot",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=['app.tasks.content_tasks', 'app.tasks.social_tasks']
)

# Конфигурация Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,  # Результаты хранятся 1 час
    
    # Настройки роутинга задач
    task_routes={
        'app.tasks.content_tasks.*': {'queue': 'content'},
        'app.tasks.social_tasks.*': {'queue': 'social'},
    },
    
    # Настройки повторных попыток
    task_annotations={
        '*': {'rate_limit': '10/s'},
        'app.tasks.content_tasks.process_voice_message': {
            'rate_limit': '5/m',
            'time_limit': 300,
            'soft_time_limit': 240
        },
        'app.tasks.social_tasks.publish_to_social': {
            'rate_limit': '1/s',
            'max_retries': 3,
            'default_retry_delay': 60
        }
    }
)

# Периодические задачи (Celery Beat)
from celery.schedules import crontab

celery_app.conf.beat_schedule = {
    # Очистка временных файлов каждый час
    'cleanup-temp-files': {
        'task': 'app.tasks.content_tasks.cleanup_temp_files',
        'schedule': crontab(minute=0),  # каждый час
    },
    
    # Обработка запланированных публикаций каждые 5 минут
    'process-scheduled-publications': {
        'task': 'app.tasks.social_tasks.process_scheduled_publications',
        'schedule': crontab(minute='*/5'),  # каждые 5 минут
    },
    
    # Проверка статуса публикаций каждые 30 минут
    'check-publication-status': {
        'task': 'app.tasks.social_tasks.check_publication_status',
        'schedule': crontab(minute='*/30'),  # каждые 30 минут
    }
}

celery_app.conf.timezone = 'UTC'

if __name__ == '__main__':
    celery_app.start()