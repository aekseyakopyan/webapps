from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters
from app.bot.handlers import handlers
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class TelegramBot:
    def __init__(self):
        self.application = None
        
    async def setup(self):
        """Настройка бота"""
        # Создаем приложение
        self.application = Application.builder().token(settings.telegram_bot_token).build()
        
        # Добавляем обработчики команд
        self.application.add_handler(CommandHandler("start", handlers.start_command))
        self.application.add_handler(CommandHandler("help", handlers.help_command))
        
        # Обработчик голосовых сообщений
        self.application.add_handler(
            MessageHandler(filters.VOICE, handlers.handle_voice_message)
        )
        
        # Обработчик кнопок (callback queries)
        self.application.add_handler(CallbackQueryHandler(handlers.handle_callback_query))
        
        # Обработчик неизвестных команд
        self.application.add_handler(
            MessageHandler(filters.COMMAND, self.unknown_command)
        )
        
        # Обработчик обычных текстовых сообщений
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_message)
        )
        
        logger.info("Telegram бот настроен успешно")
        
    async def unknown_command(self, update, context):
        """Обработчик неизвестных команд"""
        await update.message.reply_text(
            "❓ Неизвестная команда. Используйте /help для просмотра доступных команд."
        )
    
    async def handle_text_message(self, update, context):
        """Обработчик текстовых сообщений"""
        await update.message.reply_text(
            "💬 Для создания контента отправьте голосовое сообщение.\n"
            "Используйте /help для получения справки."
        )
    
    async def start_polling(self):
        """Запуск бота в режиме polling"""
        if not self.application:
            await self.setup()
            
        logger.info("Запуск Telegram бота...")
        await self.application.run_polling(drop_pending_updates=True)
    
    async def start_webhook(self, webhook_url: str):
        """Запуск бота в режиме webhook"""
        if not self.application:
            await self.setup()
            
        logger.info(f"Запуск Telegram бота с webhook: {webhook_url}")
        await self.application.run_webhook(
            listen="0.0.0.0",
            port=8000,
            url_path="/webhook",
            webhook_url=webhook_url
        )
    
    def get_application(self):
        """Получение экземпляра приложения для интеграции с FastAPI"""
        return self.application

# Создаем глобальный экземпляр бота
telegram_bot = TelegramBot()