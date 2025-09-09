from celery import current_app as celery_app
from app.core.database import SessionLocal
from app.core.config import settings
from app.models.publication import Publication, PublicationStatus
from app.models.social_account import SocialAccount, SocialPlatform
from app.models.content import Content
from sqlalchemy import select, update
from datetime import datetime, timedelta
import logging
import httpx
import json
import asyncio

logger = logging.getLogger(__name__)

class SocialMediaPublisher:
    """Сервис для публикации в социальные сети"""
    
    def __init__(self):
        self.vk_token = settings.vk_access_token
        self.instagram_token = settings.instagram_access_token
        self.facebook_token = settings.facebook_access_token
    
    async def publish_to_vk(self, content: Content, account: SocialAccount, publication: Publication) -> dict:
        """Публикация в VK"""
        try:
            if not self.vk_token:
                raise ValueError("VK токен не настроен")
            
            # Подготавливаем текст для VK
            text = self._adapt_text_for_vk(content.text_content)
            
            # Загружаем изображение если есть
            photo_id = None
            if content.image_path:
                photo_id = await self._upload_photo_to_vk(content.image_path, account.account_id)
            
            # Публикуем пост
            url = "https://api.vk.com/method/wall.post"
            params = {
                "access_token": self.vk_token,
                "v": "5.131",
                "owner_id": account.account_id,
                "message": text,
                "attachments": f"photo{account.account_id}_{photo_id}" if photo_id else ""
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(url, params=params)
                result = response.json()
                
                if "error" in result:
                    raise Exception(f"VK API error: {result['error']['error_msg']}")
                
                post_id = result["response"]["post_id"]
                post_url = f"https://vk.com/wall{account.account_id}_{post_id}"
                
                return {
                    "success": True,
                    "post_id": str(post_id),
                    "post_url": post_url,
                    "platform": "vk"
                }
                
        except Exception as e:
            logger.error(f"Ошибка публикации в VK: {e}")
            return {
                "success": False,
                "error": str(e),
                "platform": "vk"
            }
    
    async def publish_to_instagram(self, content: Content, account: SocialAccount, publication: Publication) -> dict:
        """Публикация в Instagram"""
        try:
            if not self.instagram_token:
                raise ValueError("Instagram токен не настроен")
            
            # Instagram требует изображение для публикации
            if not content.image_path:
                raise ValueError("Instagram требует изображение для публикации")
            
            # Подготавливаем текст для Instagram
            text = self._adapt_text_for_instagram(content.text_content)
            
            # Создаем медиа-объект
            media_url = await self._upload_to_instagram_media(content.image_path, text, account.account_id)
            
            # Публикуем медиа-объект
            publish_url = f"https://graph.facebook.com/v18.0/{account.account_id}/media_publish"
            params = {
                "creation_id": media_url,
                "access_token": self.instagram_token
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(publish_url, params=params)
                result = response.json()
                
                if "error" in result:
                    raise Exception(f"Instagram API error: {result['error']['message']}")
                
                post_id = result["id"]
                post_url = f"https://www.instagram.com/p/{post_id}"
                
                return {
                    "success": True,
                    "post_id": post_id,
                    "post_url": post_url,
                    "platform": "instagram"
                }
                
        except Exception as e:
            logger.error(f"Ошибка публикации в Instagram: {e}")
            return {
                "success": False,
                "error": str(e),
                "platform": "instagram"
            }
    
    async def publish_to_telegram_channel(self, content: Content, account: SocialAccount, publication: Publication) -> dict:
        """Публикация в Telegram канал"""
        try:
            # Используем Telegram Bot API для публикации в канал
            from app.bot.bot import telegram_bot
            
            if not telegram_bot.application:
                raise ValueError("Telegram бот не инициализирован")
            
            channel_id = account.account_id  # ID канала (например, @channel_name или -100123456789)
            
            # Подготавливаем текст
            text = self._adapt_text_for_telegram(content.text_content)
            
            if content.image_path:
                # Отправляем с изображением
                with open(content.image_path, 'rb') as photo:
                    message = await telegram_bot.application.bot.send_photo(
                        chat_id=channel_id,
                        photo=photo,
                        caption=text,
                        parse_mode='HTML'
                    )
            else:
                # Отправляем только текст
                message = await telegram_bot.application.bot.send_message(
                    chat_id=channel_id,
                    text=text,
                    parse_mode='HTML'
                )
            
            post_url = f"https://t.me/{account.account_name}/{message.message_id}"
            
            return {
                "success": True,
                "post_id": str(message.message_id),
                "post_url": post_url,
                "platform": "telegram"
            }
            
        except Exception as e:
            logger.error(f"Ошибка публикации в Telegram: {e}")
            return {
                "success": False,
                "error": str(e),
                "platform": "telegram"
            }
    
    def _adapt_text_for_vk(self, text: str) -> str:
        """Адаптация текста для VK"""
        # VK ограничение: 15000 символов
        if len(text) > 15000:
            text = text[:14950] + "..."
        
        # Заменяем HTML теги на VK форматирование
        text = text.replace('<b>', '').replace('</b>', '')
        text = text.replace('<i>', '').replace('</i>', '')
        
        return text
    
    def _adapt_text_for_instagram(self, text: str) -> str:
        """Адаптация текста для Instagram"""
        # Instagram ограничение: 2200 символов
        if len(text) > 2200:
            text = text[:2150] + "..."
        
        # Добавляем хештеги если их нет
        if '#' not in text:
            text += "\n\n#content #post"
        
        return text
    
    def _adapt_text_for_telegram(self, text: str) -> str:
        """Адаптация текста для Telegram"""
        # Telegram ограничение: 4096 символов
        if len(text) > 4096:
            text = text[:4050] + "..."
        
        return text
    
    async def _upload_photo_to_vk(self, image_path: str, owner_id: str) -> str:
        """Загрузка фото в VK"""
        try:
            # Получаем сервер для загрузки
            get_server_url = "https://api.vk.com/method/photos.getWallUploadServer"
            params = {
                "access_token": self.vk_token,
                "v": "5.131",
                "group_id": owner_id.replace('-', '') if owner_id.startswith('-') else None
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.get(get_server_url, params=params)
                result = response.json()
                
                if "error" in result:
                    raise Exception(f"VK upload server error: {result['error']['error_msg']}")
                
                upload_url = result["response"]["upload_url"]
                
                # Загружаем файл
                with open(image_path, 'rb') as f:
                    files = {"photo": f}
                    upload_response = await client.post(upload_url, files=files)
                    upload_result = upload_response.json()
                
                # Сохраняем фото
                save_url = "https://api.vk.com/method/photos.saveWallPhoto"
                save_params = {
                    "access_token": self.vk_token,
                    "v": "5.131",
                    "group_id": owner_id.replace('-', '') if owner_id.startswith('-') else None,
                    "photo": upload_result["photo"],
                    "server": upload_result["server"],
                    "hash": upload_result["hash"]
                }
                
                save_response = await client.post(save_url, params=save_params)
                save_result = save_response.json()
                
                if "error" in save_result:
                    raise Exception(f"VK save photo error: {save_result['error']['error_msg']}")
                
                return save_result["response"][0]["id"]
                
        except Exception as e:
            logger.error(f"Ошибка загрузки фото в VK: {e}")
            return None
    
    async def _upload_to_instagram_media(self, image_path: str, caption: str, account_id: str) -> str:
        """Загрузка медиа в Instagram"""
        try:
            # Сначала загружаем изображение на сервер, доступный Instagram
            # В реальной реализации нужно загрузить на CDN или публичный сервер
            
            url = f"https://graph.facebook.com/v18.0/{account_id}/media"
            params = {
                "image_url": "https://example.com/image.jpg",  # Здесь должен быть публичный URL
                "caption": caption,
                "access_token": self.instagram_token
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(url, params=params)
                result = response.json()
                
                if "error" in result:
                    raise Exception(f"Instagram media upload error: {result['error']['message']}")
                
                return result["id"]
                
        except Exception as e:
            logger.error(f"Ошибка загрузки медиа в Instagram: {e}")
            raise

@celery_app.task(bind=True)
def publish_to_social(self, content_id: int, platform: str, account_id: int):
    """Публикация контента в социальную сеть"""
    try:
        logger.info(f"Начинаю публикацию контента {content_id} в {platform}")
        
        publisher = SocialMediaPublisher()
        
        # Выполняем в async контексте
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            async def publish():
                async with SessionLocal() as session:
                    # Получаем контент
                    content_stmt = select(Content).where(Content.id == content_id)
                    content_result = await session.execute(content_stmt)
                    content = content_result.scalar_one_or_none()
                    
                    if not content:
                        raise ValueError(f"Контент {content_id} не найден")
                    
                    # Получаем аккаунт
                    account_stmt = select(SocialAccount).where(SocialAccount.id == account_id)
                    account_result = await session.execute(account_stmt)
                    account = account_result.scalar_one_or_none()
                    
                    if not account:
                        raise ValueError(f"Аккаунт {account_id} не найден")
                    
                    # Создаем запись публикации
                    publication = Publication(
                        user_id=content.user_id,
                        content_id=content_id,
                        social_account_id=account_id,
                        status=PublicationStatus.PUBLISHING
                    )
                    session.add(publication)
                    await session.commit()
                    await session.refresh(publication)
                    
                    # Выбираем метод публикации
                    if platform == "vk":
                        result = await publisher.publish_to_vk(content, account, publication)
                    elif platform == "instagram":
                        result = await publisher.publish_to_instagram(content, account, publication)
                    elif platform == "telegram":
                        result = await publisher.publish_to_telegram_channel(content, account, publication)
                    else:
                        raise ValueError(f"Неподдерживаемая платформа: {platform}")
                    
                    # Обновляем статус публикации
                    if result["success"]:
                        publication.status = PublicationStatus.PUBLISHED
                        publication.platform_post_id = result["post_id"]
                        publication.post_url = result["post_url"]
                        publication.published_at = datetime.utcnow()
                        
                        # Обновляем статус контента
                        from app.models.content import ContentStatus
                        content.status = ContentStatus.PUBLISHED
                    else:
                        publication.status = PublicationStatus.FAILED
                        publication.error_message = result["error"]
                    
                    await session.commit()
                    
                    return result
            
            result = loop.run_until_complete(publish())
            
            logger.info(f"Публикация завершена: {result}")
            
            return result
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Ошибка публикации в социальную сеть: {e}")
        
        # Обновляем статус на ошибку
        async def update_error():
            async with SessionLocal() as session:
                stmt = (
                    update(Publication)
                    .where(Publication.content_id == content_id)
                    .where(Publication.social_account_id == account_id)
                    .values(
                        status=PublicationStatus.FAILED,
                        error_message=str(e)
                    )
                )
                await session.execute(stmt)
                await session.commit()
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(update_error())
        finally:
            loop.close()
        
        raise

@celery_app.task
def process_scheduled_publications():
    """Обработка запланированных публикаций"""
    try:
        logger.info("Проверка запланированных публикаций")
        
        async def process():
            async with SessionLocal() as session:
                # Находим публикации, которые нужно опубликовать
                now = datetime.utcnow()
                stmt = (
                    select(Publication)
                    .where(Publication.status == PublicationStatus.SCHEDULED)
                    .where(Publication.scheduled_at <= now)
                )
                
                result = await session.execute(stmt)
                publications = result.scalars().all()
                
                processed_count = 0
                
                for pub in publications:
                    try:
                        # Запускаем задачу публикации
                        publish_to_social.delay(
                            content_id=pub.content_id,
                            platform=pub.social_account.platform.value,
                            account_id=pub.social_account_id
                        )
                        processed_count += 1
                        
                    except Exception as e:
                        logger.error(f"Ошибка запуска публикации {pub.id}: {e}")
                        
                        # Отмечаем как неудачную
                        pub.status = PublicationStatus.FAILED
                        pub.error_message = str(e)
                
                await session.commit()
                
                return {"processed": processed_count, "total": len(publications)}
        
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(process())
            logger.info(f"Обработано запланированных публикаций: {result}")
            return result
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Ошибка обработки запланированных публикаций: {e}")
        return {"error": str(e)}

@celery_app.task
def check_publication_status():
    """Проверка статуса публикаций"""
    try:
        logger.info("Проверка статуса публикаций")
        
        async def check():
            async with SessionLocal() as session:
                # Находим публикации в статусе "публикуется"
                stmt = (
                    select(Publication)
                    .where(Publication.status == PublicationStatus.PUBLISHING)
                    .where(Publication.created_at < datetime.utcnow() - timedelta(minutes=10))
                )
                
                result = await session.execute(stmt)
                publications = result.scalars().all()
                
                updated_count = 0
                
                for pub in publications:
                    # Если публикация висит больше 10 минут, считаем её неудачной
                    pub.status = PublicationStatus.FAILED
                    pub.error_message = "Timeout: публикация заняла слишком много времени"
                    updated_count += 1
                
                await session.commit()
                
                return {"updated": updated_count, "total": len(publications)}
        
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(check())
            logger.info(f"Проверено статусов публикаций: {result}")
            return result
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Ошибка проверки статуса публикаций: {e}")
        return {"error": str(e)}