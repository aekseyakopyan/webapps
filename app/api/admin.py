from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import get_current_admin_user, check_rate_limit
from app.services.user_service import UserService
from app.services.auth_service import AuthService
from app.models.user import User
from app.models.content import Content
from app.models.admin import Admin
from typing import Optional, List
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(check_rate_limit)])
user_service = UserService()
auth_service = AuthService()

# Pydantic модели
class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    permissions: dict

# Базовая аутентификация для логина
security = HTTPBasic()

@router.post("/login")
async def admin_login(
    request: Request,
    credentials: HTTPBasicCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
):
    """Вход для администратора"""
    try:
        client_ip = request.client.host
        user_agent = request.headers.get("user-agent", "")
        
        admin = await auth_service.authenticate_admin(
            db, credentials.username, credentials.password,
            ip_address=client_ip, user_agent=user_agent
        )
        
        if not admin:
            raise HTTPException(
                status_code=401,
                detail="Invalid credentials"
            )
        
        # Создаем токен доступа
        token = await auth_service.create_admin_session(
            db, admin, ip_address=client_ip, user_agent=user_agent
        )
        
        return LoginResponse(
            access_token=token,
            permissions={
                "manage_users": admin.can_manage_users,
                "view_stats": admin.can_view_stats,
                "manage_content": admin.can_manage_content,
                "manage_system": admin.can_manage_system,
                "is_superuser": admin.is_superuser
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/logout")
async def admin_logout(
    request: Request,
    current_admin: Admin = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    """Выход из системы"""
    try:
        # Получаем токен из заголовка
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            await auth_service.revoke_session(db, token)
        
        # Логируем выход
        await auth_service.log_security_event(
            db, "logout", f"Admin logged out: {current_admin.username}",
            admin_id=current_admin.id, ip_address=request.client.host,
            severity="INFO"
        )
        
        return {"message": "Logged out successfully"}
        
    except Exception as e:
        logger.error(f"Logout error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/stats")
async def get_system_stats(
    current_admin: Admin = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    """Получение системной статистики"""
    try:
        from sqlalchemy import func, select
        
        # Общая статистика пользователей
        users_total = await db.scalar(select(func.count(User.id)))
        users_active = await db.scalar(
            select(func.count(User.id)).where(User.is_active == True)
        )
        
        # Статистика контента
        content_total = await db.scalar(select(func.count(Content.id)))
        
        # Статистика по статусам контента
        from app.models.content import ContentStatus
        content_by_status = {}
        for status in ContentStatus:
            count = await db.scalar(
                select(func.count(Content.id)).where(Content.status == status)
            )
            content_by_status[status.value] = count or 0
        
        return {
            "users": {
                "total": users_total or 0,
                "active": users_active or 0,
                "inactive": (users_total or 0) - (users_active or 0)
            },
            "content": {
                "total": content_total or 0,
                "by_status": content_by_status
            }
        }
        
    except Exception as e:
        logger.error(f"Ошибка получения статистики: {e}")
        raise HTTPException(status_code=500, detail="Failed to get statistics")

@router.get("/users")
async def get_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    active_only: bool = Query(True),
    current_admin: Admin = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    """Получение списка пользователей"""
    try:
        from sqlalchemy import select
        
        query = select(User)
        if active_only:
            query = query.where(User.is_active == True)
        
        query = query.offset(skip).limit(limit).order_by(User.created_at.desc())
        
        result = await db.execute(query)
        users = result.scalars().all()
        
        users_data = []
        for user in users:
            users_data.append({
                "id": user.id,
                "telegram_id": user.telegram_id,
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "language_code": user.language_code,
                "is_active": user.is_active,
                "is_premium": user.is_premium,
                "created_at": user.created_at.isoformat() if user.created_at else None
            })
        
        return {
            "users": users_data,
            "pagination": {
                "skip": skip,
                "limit": limit,
                "total": len(users_data)
            }
        }
        
    except Exception as e:
        logger.error(f"Ошибка получения пользователей: {e}")
        raise HTTPException(status_code=500, detail="Failed to get users")

@router.get("/users/{telegram_id}")
async def get_user_details(telegram_id: int, db: AsyncSession = Depends(get_db)):
    """Получение детальной информации о пользователе"""
    try:
        # Получаем статистику пользователя
        stats = await user_service.get_user_statistics(db, telegram_id)
        
        if not stats:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Получаем последний контент пользователя
        recent_content = await user_service.get_user_content(db, telegram_id, limit=5)
        
        content_data = []
        for content in recent_content:
            content_data.append({
                "id": content.id,
                "title": content.title,
                "content_type": content.content_type.value if content.content_type else None,
                "status": content.status.value if content.status else None,
                "created_at": content.created_at.isoformat() if content.created_at else None
            })
        
        return {
            "telegram_id": telegram_id,
            "statistics": stats,
            "recent_content": content_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения данных пользователя: {e}")
        raise HTTPException(status_code=500, detail="Failed to get user details")

@router.get("/content")
async def get_content_list(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Получение списка контента"""
    try:
        from sqlalchemy import select
        from app.models.content import ContentStatus
        
        query = select(Content).join(User)
        
        if status:
            try:
                status_enum = ContentStatus(status)
                query = query.where(Content.status == status_enum)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid status")
        
        query = query.offset(skip).limit(limit).order_by(Content.created_at.desc())
        
        result = await db.execute(query)
        contents = result.scalars().all()
        
        content_data = []
        for content in contents:
            content_data.append({
                "id": content.id,
                "title": content.title,
                "content_type": content.content_type.value if content.content_type else None,
                "status": content.status.value if content.status else None,
                "user_id": content.user_id,
                "created_at": content.created_at.isoformat() if content.created_at else None,
                "text_preview": content.text_content[:100] + "..." if content.text_content and len(content.text_content) > 100 else content.text_content
            })
        
        return {
            "content": content_data,
            "pagination": {
                "skip": skip,
                "limit": limit,
                "total": len(content_data)
            },
            "filters": {
                "status": status
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения контента: {e}")
        raise HTTPException(status_code=500, detail="Failed to get content")

@router.get("/logs")
async def get_system_logs(
    lines: int = Query(100, ge=1, le=1000),
    level: Optional[str] = Query("INFO")
):
    """Получение системных логов"""
    try:
        # Это упрощенная версия, в реальной системе нужно читать файлы логов
        import subprocess
        
        # Получаем логи через journalctl (если доступен)
        try:
            result = subprocess.run(
                ["journalctl", "-u", "content_bot", "-n", str(lines), "--no-pager"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                logs = result.stdout.split('\n')
                return {
                    "logs": logs,
                    "source": "journalctl",
                    "lines": len(logs)
                }
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        # Fallback - возвращаем пустые логи
        return {
            "logs": ["System logs not available"],
            "source": "fallback",
            "lines": 1
        }
        
    except Exception as e:
        logger.error(f"Ошибка получения логов: {e}")
        raise HTTPException(status_code=500, detail="Failed to get logs")