from celery import current_app as celery_app
from app.services.transcription import TranscriptionService
from app.services.content_generator import ContentGeneratorService
from app.services.image_generator import ImageGeneratorService
from app.services.user_service import UserService
from app.core.database import SessionLocal
from app.core.config import settings
import logging
import os
import glob
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

@celery_app.task(bind=True)
def process_voice_message(self, user_id: int, file_path: str, message_id: int):
    """Фоновая обработка голосового сообщения"""
    try:
        logger.info(f"Начинаю обработку голосового сообщения для пользователя {user_id}")
        
        # Инициализируем сервисы
        transcription_service = TranscriptionService()
        content_generator = ContentGeneratorService()
        image_generator = ImageGeneratorService()
        user_service = UserService()
        
        # Шаг 1: Транскрибация аудио
        self.update_state(state='TRANSCRIBING', meta={'progress': 25, 'step': 'Транскрибация аудио'})
        
        # Выполняем синхронную транскрибацию (async в sync wrapper)
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            transcription = loop.run_until_complete(
                transcription_service.transcribe_audio(file_path)
            )
            
            if not transcription:
                raise ValueError("Не удалось распознать речь")
            
            # Шаг 2: Генерация контента
            self.update_state(state='GENERATING', meta={'progress': 50, 'step': 'Генерация контента'})
            
            content_data = loop.run_until_complete(
                content_generator.generate_content(transcription)
            )
            
            if not content_data:
                raise ValueError("Не удалось сгенерировать контент")
            
            # Шаг 3: Создание изображения
            self.update_state(state='CREATING_IMAGE', meta={'progress': 75, 'step': 'Создание изображения'})
            
            image_path = loop.run_until_complete(
                image_generator.generate_image(
                    content_data.get('title', ''),
                    content_data.get('image_prompt', '')
                )
            )
            
            # Шаг 4: Сохранение в базу данных
            self.update_state(state='SAVING', meta={'progress': 90, 'step': 'Сохранение в базу данных'})
            
            async def save_to_db():
                async with SessionLocal() as session:
                    content = await user_service.create_content(
                        session=session,
                        user_id=user_id,
                        transcription=transcription,
                        content_data=content_data,
                        image_path=image_path
                    )
                    return content.id
            
            content_id = loop.run_until_complete(save_to_db())
            
            # Удаляем временный файл
            try:
                os.remove(file_path)
            except:
                pass
            
            logger.info(f"Обработка завершена успешно. Контент ID: {content_id}")
            
            return {
                'status': 'SUCCESS',
                'content_id': content_id,
                'transcription': transcription,
                'content_data': content_data,
                'image_path': image_path
            }
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Ошибка обработки голосового сообщения: {e}")
        
        # Удаляем временный файл в случае ошибки
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except:
            pass
        
        self.update_state(
            state='FAILURE',
            meta={'error': str(e), 'step': 'Ошибка обработки'}
        )
        raise

@celery_app.task
def cleanup_temp_files():
    """Очистка временных файлов старше 1 часа"""
    try:
        temp_dir = settings.temp_files_path
        if not os.path.exists(temp_dir):
            return {"status": "no_temp_dir"}
        
        # Находим файлы старше 1 часа
        cutoff_time = datetime.now() - timedelta(hours=1)
        deleted_count = 0
        
        for file_path in glob.glob(os.path.join(temp_dir, "*")):
            try:
                file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                if file_mtime < cutoff_time:
                    os.remove(file_path)
                    deleted_count += 1
                    logger.debug(f"Удален временный файл: {file_path}")
            except Exception as e:
                logger.warning(f"Не удалось удалить файл {file_path}: {e}")
        
        logger.info(f"Очистка временных файлов: удалено {deleted_count} файлов")
        
        return {
            "status": "success",
            "deleted_files": deleted_count,
            "cleanup_time": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Ошибка очистки временных файлов: {e}")
        return {"status": "error", "error": str(e)}

@celery_app.task
def generate_content_async(transcription: str, user_id: int):
    """Асинхронная генерация контента"""
    try:
        logger.info(f"Асинхронная генерация контента для пользователя {user_id}")
        
        content_generator = ContentGeneratorService()
        
        # Выполняем генерацию
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            content_data = loop.run_until_complete(
                content_generator.generate_content(transcription)
            )
            
            if not content_data:
                raise ValueError("Не удалось сгенерировать контент")
            
            logger.info(f"Контент успешно сгенерирован для пользователя {user_id}")
            
            return {
                "status": "success",
                "content_data": content_data,
                "user_id": user_id
            }
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Ошибка асинхронной генерации контента: {e}")
        raise

@celery_app.task
def generate_image_async(title: str, prompt: str, content_id: int):
    """Асинхронная генерация изображения"""
    try:
        logger.info(f"Асинхронная генерация изображения для контента {content_id}")
        
        image_generator = ImageGeneratorService()
        
        # Выполняем генерацию
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            image_path = loop.run_until_complete(
                image_generator.generate_image(title, prompt)
            )
            
            if image_path:
                # Обновляем запись контента в БД
                async def update_content():
                    async with SessionLocal() as session:
                        from sqlalchemy import select, update
                        from app.models.content import Content
                        
                        stmt = (
                            update(Content)
                            .where(Content.id == content_id)
                            .values(image_path=image_path)
                        )
                        await session.execute(stmt)
                        await session.commit()
                
                loop.run_until_complete(update_content())
                
                logger.info(f"Изображение успешно сгенерировано для контента {content_id}")
                
                return {
                    "status": "success",
                    "image_path": image_path,
                    "content_id": content_id
                }
            else:
                raise ValueError("Не удалось сгенерировать изображение")
                
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Ошибка асинхронной генерации изображения: {e}")
        raise