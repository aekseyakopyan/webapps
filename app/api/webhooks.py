from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import JSONResponse
from app.bot.bot import telegram_bot
from app.core.config import settings
import logging
import json

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/webhook")
async def telegram_webhook(request: Request):
    """Webhook для получения обновлений от Telegram"""
    try:
        # Получаем данные от Telegram
        update_data = await request.json()
        
        if not telegram_bot.application:
            raise HTTPException(status_code=503, detail="Bot not initialized")
        
        # Обрабатываем обновление
        from telegram import Update
        update = Update.de_json(update_data, telegram_bot.application.bot)
        
        if update:
            await telegram_bot.application.process_update(update)
            logger.debug(f"Обработано обновление: {update.update_id}")
        
        return {"status": "ok"}
        
    except json.JSONDecodeError:
        logger.error("Некорректный JSON в webhook")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Ошибка обработки webhook: {e}")
        raise HTTPException(status_code=500, detail="Webhook processing error")

@router.get("/webhook/info")
async def webhook_info():
    """Информация о webhook"""
    if not telegram_bot.application:
        return {"status": "bot_not_initialized"}
    
    try:
        bot_info = await telegram_bot.application.bot.get_me()
        webhook_info = await telegram_bot.application.bot.get_webhook_info()
        
        return {
            "bot": {
                "id": bot_info.id,
                "username": bot_info.username,
                "first_name": bot_info.first_name
            },
            "webhook": {
                "url": webhook_info.url,
                "has_custom_certificate": webhook_info.has_custom_certificate,
                "pending_update_count": webhook_info.pending_update_count,
                "last_error_date": webhook_info.last_error_date,
                "last_error_message": webhook_info.last_error_message,
                "max_connections": webhook_info.max_connections,
                "allowed_updates": webhook_info.allowed_updates
            }
        }
    except Exception as e:
        logger.error(f"Ошибка получения информации о webhook: {e}")
        return {"error": str(e)}

@router.post("/webhook/set")
async def set_webhook(request: Request):
    """Установка webhook URL"""
    try:
        data = await request.json()
        webhook_url = data.get("url")
        
        if not webhook_url:
            raise HTTPException(status_code=400, detail="webhook_url is required")
        
        if not telegram_bot.application:
            raise HTTPException(status_code=503, detail="Bot not initialized")
        
        # Устанавливаем webhook
        success = await telegram_bot.application.bot.set_webhook(
            url=webhook_url,
            allowed_updates=["message", "callback_query", "inline_query"]
        )
        
        if success:
            logger.info(f"Webhook установлен: {webhook_url}")
            return {"status": "success", "webhook_url": webhook_url}
        else:
            raise HTTPException(status_code=500, detail="Failed to set webhook")
            
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Ошибка установки webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/webhook")
async def delete_webhook():
    """Удаление webhook"""
    try:
        if not telegram_bot.application:
            raise HTTPException(status_code=503, detail="Bot not initialized")
        
        success = await telegram_bot.application.bot.delete_webhook(drop_pending_updates=True)
        
        if success:
            logger.info("Webhook удален")
            return {"status": "success", "message": "Webhook deleted"}
        else:
            raise HTTPException(status_code=500, detail="Failed to delete webhook")
            
    except Exception as e:
        logger.error(f"Ошибка удаления webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))