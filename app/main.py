from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse
from app.bot.bot import telegram_bot
from app.core.config import settings
from app.core.database import engine, Base
from app.api import webhooks, admin
from app.web import routes as web_routes
import asyncio
import logging
import os

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Content Bot API",
    description="Telegram бот для автоматизации создания и публикации контента",
    version="1.0.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None
)

# Подключаем статические файлы
if os.path.exists(settings.static_files_path):
    app.mount("/static", StaticFiles(directory=settings.static_files_path), name="static")

# Подключаем статические файлы веб-интерфейса
web_static_path = "app/web/static"
if os.path.exists(web_static_path):
    app.mount("/web/static", StaticFiles(directory=web_static_path), name="web_static")

# Подключаем роуты
app.include_router(webhooks.router, prefix="/api", tags=["webhooks"])
app.include_router(web_routes.router, tags=["web"])
if settings.debug:
    app.include_router(admin.router, prefix="/admin", tags=["admin"])

@app.on_event("startup")
async def startup_event():
    """Инициализация приложения"""
    try:
        logger.info("Запуск Content Bot...")
        
        # Создаем директории если не существуют
        os.makedirs(settings.temp_files_path, exist_ok=True)
        os.makedirs(settings.static_files_path, exist_ok=True)
        
        # Создаем таблицы базы данных
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        logger.info("База данных инициализирована")
        
        # Настраиваем Telegram бота
        await telegram_bot.setup()
        
        # Запускаем бота в отдельной задаче
        asyncio.create_task(telegram_bot.start_polling())
        
        logger.info("Content Bot успешно запущен!")
        
    except Exception as e:
        logger.error(f"Ошибка при запуске приложения: {e}")
        raise

@app.on_event("shutdown")
async def shutdown_event():
    """Завершение работы приложения"""
    logger.info("Завершение работы Content Bot...")

@app.get("/")
async def root():
    """Главная страница"""
    return {
        "message": "Content Bot API", 
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs" if settings.debug else "disabled"
    }

@app.get("/health")
async def health_check():
    """Комплексная проверка здоровья всех компонентов системы"""
    try:
        from app.core.monitoring import get_quick_health
        
        health_data = await get_quick_health()
        
        # Определяем HTTP статус код на основе состояния системы
        status_code = 200
        if health_data.get('status') == 'degraded':
            status_code = 206  # Partial Content
        elif health_data.get('status') == 'unhealthy':
            status_code = 503  # Service Unavailable
        
        return JSONResponse(
            status_code=status_code,
            content=health_data
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": "Health check system failure",
                "detail": str(e) if settings.debug else "Internal error"
            }
        )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Глобальный обработчик ошибок"""
    logger.error(f"Необработанная ошибка: {exc}")
    
    if settings.debug:
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": str(exc),
                "path": str(request.url)
            }
        )
    else:
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error"}
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )