from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.models.user import User
from app.models.content import Content, ContentStatus, ContentType
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)

class UserService:
    
    async def get_or_create_user(self, session: AsyncSession, telegram_id: int, 
                                username: str = None, first_name: str = None, 
                                last_name: str = None, language_code: str = "ru") -> User:
        """Получить или создать пользователя"""
        
        # Ищем существующего пользователя
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            # Обновляем информацию если изменилась
            if username and user.username != username:
                user.username = username
            if first_name and user.first_name != first_name:
                user.first_name = first_name
            if last_name and user.last_name != last_name:
                user.last_name = last_name
            if language_code and user.language_code != language_code:
                user.language_code = language_code
                
            await session.commit()
            await session.refresh(user)
        else:
            # Создаем нового пользователя
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                language_code=language_code or "ru"
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            
            logger.info(f"Создан новый пользователь: {telegram_id} - {username}")
        
        return user
    
    async def create_content(self, session: AsyncSession, user_id: int, 
                            transcription: str, content_data: Dict, 
                            image_path: str = None) -> Content:
        """Создание нового контента"""
        
        # Получаем пользователя по telegram_id
        stmt = select(User).where(User.telegram_id == user_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            raise ValueError(f"Пользователь с telegram_id {user_id} не найден")
        
        # Определяем тип контента
        content_type_map = {
            'article': ContentType.ARTICLE,
            'post': ContentType.POST,
            'story': ContentType.STORY,
            'thread': ContentType.THREAD
        }
        
        content_type = content_type_map.get(
            content_data.get('content_type', 'post'), 
            ContentType.POST
        )
        
        # Создаем запись контента
        content = Content(
            user_id=user.id,
            transcription=transcription,
            original_request=content_data.get('original_request', transcription),
            content_type=content_type,
            topic=content_data.get('title', '')[:500],  # Ограничиваем длину
            style=content_data.get('style', 'neutral'),
            title=content_data.get('title', ''),
            text_content=content_data.get('text_content', ''),
            image_path=image_path,
            image_prompt=content_data.get('image_prompt', ''),
            status=ContentStatus.GENERATED
        )
        
        session.add(content)
        await session.commit()
        await session.refresh(content)
        
        logger.info(f"Создан контент ID {content.id} для пользователя {user.username}")
        
        return content
    
    async def get_user_content(self, session: AsyncSession, telegram_id: int, 
                              limit: int = 10) -> list[Content]:
        """Получение контента пользователя"""
        
        stmt = (
            select(Content)
            .join(User)
            .where(User.telegram_id == telegram_id)
            .order_by(Content.created_at.desc())
            .limit(limit)
        )
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_content_by_id(self, session: AsyncSession, content_id: int) -> Optional[Content]:
        """Получение контента по ID"""
        
        stmt = select(Content).where(Content.id == content_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def update_content_status(self, session: AsyncSession, content_id: int, 
                                   status: ContentStatus) -> bool:
        """Обновление статуса контента"""
        
        stmt = select(Content).where(Content.id == content_id)
        result = await session.execute(stmt)
        content = result.scalar_one_or_none()
        
        if content:
            content.status = status
            await session.commit()
            await session.refresh(content)
            
            logger.info(f"Обновлен статус контента {content_id}: {status}")
            return True
            
        return False
    
    async def update_user_settings(self, session: AsyncSession, telegram_id: int, 
                                  settings_data: Dict) -> bool:
        """Обновление настроек пользователя"""
        
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            # Обновляем поля настроек
            if 'content_style' in settings_data:
                user.content_style = settings_data['content_style']
            if 'default_platforms' in settings_data:
                import json
                user.default_platforms = json.dumps(settings_data['default_platforms'])
            if 'language_code' in settings_data:
                user.language_code = settings_data['language_code']
                
            await session.commit()
            await session.refresh(user)
            
            logger.info(f"Обновлены настройки пользователя {user.username}")
            return True
            
        return False
    
    async def get_user_statistics(self, session: AsyncSession, telegram_id: int) -> Dict:
        """Получение статистики пользователя"""
        
        # Получаем пользователя
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalar_one_or_none()
        
        if not user:
            return {}
        
        # Подсчитываем статистику контента
        from sqlalchemy import func
        
        content_stats_stmt = (
            select(
                Content.status,
                func.count(Content.id).label('count')
            )
            .where(Content.user_id == user.id)
            .group_by(Content.status)
        )
        
        stats_result = await session.execute(content_stats_stmt)
        status_counts = dict(stats_result.all())
        
        # Общее количество контента
        total_stmt = select(func.count(Content.id)).where(Content.user_id == user.id)
        total_result = await session.execute(total_stmt)
        total_count = total_result.scalar() or 0
        
        return {
            'total_content': total_count,
            'generated': status_counts.get(ContentStatus.GENERATED, 0),
            'approved': status_counts.get(ContentStatus.APPROVED, 0),
            'published': status_counts.get(ContentStatus.PUBLISHED, 0),
            'rejected': status_counts.get(ContentStatus.REJECTED, 0),
            'user_since': user.created_at.strftime('%Y-%m-%d') if user.created_at else None,
            'is_premium': user.is_premium
        }