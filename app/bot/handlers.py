from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from app.services.transcription import TranscriptionService
from app.services.content_generator import ContentGeneratorService
from app.services.image_generator import ImageGeneratorService
from app.services.user_service import UserService
from app.core.database import SessionLocal
import logging
import os

logger = logging.getLogger(__name__)

# Состояния диалога
WAITING_FOR_APPROVAL, EDITING_CONTENT = range(2)

class BotHandlers:
    def __init__(self):
        self.transcription_service = TranscriptionService()
        self.content_generator = ContentGeneratorService()
        self.image_generator = ImageGeneratorService()
        self.user_service = UserService()

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        user = update.effective_user
        
        async with SessionLocal() as session:
            # Создаем или получаем пользователя
            db_user = await self.user_service.get_or_create_user(
                session=session,
                telegram_id=user.id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name,
                language_code=user.language_code
            )
        
        welcome_text = (
            "🎙️ Добро пожаловать в Content Bot!\n\n"
            "Я помогу вам создавать контент от голосового запроса до публикации в соцсетях.\n\n"
            "📝 Как использовать:\n"
            "• Отправьте голосовое сообщение с описанием контента\n"
            "• Я транскрибирую речь и сгенерирую текст\n"
            "• Создам подходящее изображение\n"
            "• Предложу результат для согласования\n"
            "• Опубликую в выбранные соцсети\n\n"
            "🔧 Команды:\n"
            "/settings - настройки аккаунтов\n"
            "/history - история публикаций\n"
            "/help - справка"
        )
        
        await update.message.reply_text(welcome_text)

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /help"""
        help_text = (
            "📚 Справка по использованию Content Bot\n\n"
            "🎤 Голосовые сообщения:\n"
            "• Длительность: до 10 минут\n"
            "• Форматы: .ogg, .mp3, .m4a, .wav\n"
            "• Языки: русский, английский\n\n"
            "💬 Примеры запросов:\n"
            "• 'Напиши статью про искусственный интеллект'\n"
            "• 'Создай пост о здоровом питании'\n"
            "• 'Сгенерируй контент про путешествия'\n\n"
            "⚙️ Настройки:\n"
            "/settings - подключение соцсетей\n"
            "/history - просмотр истории\n\n"
            "🔄 Процесс работы:\n"
            "1. Голосовое сообщение → транскрипция\n"
            "2. Анализ запроса → генерация текста\n"
            "3. Создание изображения\n"
            "4. Предварительный просмотр\n"
            "5. Согласование и публикация"
        )
        
        await update.message.reply_text(help_text)

    async def handle_voice_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик голосовых сообщений"""
        try:
            # Отправляем уведомление о начале обработки
            processing_msg = await update.message.reply_text(
                "🎙️ Получил голосовое сообщение!\n"
                "⏳ Обрабатываю... Это может занять несколько минут."
            )
            
            # Скачиваем голосовое сообщение
            voice_file = await update.message.voice.get_file()
            file_path = f"/app/temp_files/voice_{update.effective_user.id}_{update.message.message_id}.ogg"
            await voice_file.download_to_drive(file_path)
            
            # Транскрибируем аудио
            await processing_msg.edit_text(
                "🎙️ Голосовое сообщение загружено\n"
                "🔄 Транскрибирую речь..."
            )
            
            transcription = await self.transcription_service.transcribe_audio(file_path)
            
            if not transcription:
                await processing_msg.edit_text(
                    "❌ Не удалось распознать речь. Попробуйте записать сообщение заново."
                )
                return
            
            # Сохраняем контекст для дальнейшей обработки
            context.user_data['transcription'] = transcription
            context.user_data['voice_file_path'] = file_path
            context.user_data['processing_msg_id'] = processing_msg.message_id
            
            # Показываем транскрипцию и запрашиваем подтверждение
            keyboard = [
                [InlineKeyboardButton("✅ Продолжить", callback_data="confirm_transcription")],
                [InlineKeyboardButton("✏️ Исправить", callback_data="edit_transcription")],
                [InlineKeyboardButton("❌ Отменить", callback_data="cancel_transcription")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await processing_msg.edit_text(
                f"✅ Транскрипция готова:\n\n"
                f"💬 <i>\"{transcription}\"</i>\n\n"
                f"Продолжить генерацию контента?",
                parse_mode='HTML',
                reply_markup=reply_markup
            )
            
            # Удаляем временный файл
            try:
                os.remove(file_path)
            except:
                pass
                
        except Exception as e:
            logger.error(f"Ошибка обработки голосового сообщения: {e}")
            await update.message.reply_text(
                "❌ Произошла ошибка при обработке голосового сообщения. Попробуйте еще раз."
            )

    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик callback queries (кнопки)"""
        query = update.callback_query
        await query.answer()
        
        if query.data == "confirm_transcription":
            await self.process_content_generation(update, context)
        elif query.data == "edit_transcription":
            await query.edit_message_text(
                "✏️ Отправьте исправленный текст сообщением:"
            )
            return EDITING_CONTENT
        elif query.data == "cancel_transcription":
            await query.edit_message_text("❌ Обработка отменена.")
            context.user_data.clear()
        elif query.data.startswith("approve_content_"):
            content_id = query.data.split("_")[-1]
            await self.approve_content(update, context, content_id)
        elif query.data.startswith("reject_content_"):
            content_id = query.data.split("_")[-1]
            await self.reject_content(update, context, content_id)
        elif query.data.startswith("edit_content_"):
            content_id = query.data.split("_")[-1]
            await self.edit_content(update, context, content_id)

    async def process_content_generation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация контента на основе транскрипции"""
        try:
            transcription = context.user_data.get('transcription')
            if not transcription:
                await update.callback_query.edit_message_text("❌ Ошибка: транскрипция не найдена.")
                return
            
            # Обновляем сообщение о прогрессе
            await update.callback_query.edit_message_text(
                "🔄 Генерирую контент...\n"
                "⏳ Это может занять 1-2 минуты."
            )
            
            # Генерируем текстовый контент
            content_data = await self.content_generator.generate_content(transcription)
            
            if not content_data:
                await update.callback_query.edit_message_text(
                    "❌ Не удалось сгенерировать контент. Попробуйте переформулировать запрос."
                )
                return
            
            # Обновляем прогресс
            await update.callback_query.edit_message_text(
                "✅ Текст готов!\n"
                "🎨 Генерирую изображение..."
            )
            
            # Генерируем изображение
            image_path = await self.image_generator.generate_image(
                content_data.get('title', ''),
                content_data.get('image_prompt', content_data.get('title', ''))
            )
            
            # Создаем запись в базе данных
            async with SessionLocal() as session:
                content = await self.user_service.create_content(
                    session=session,
                    user_id=update.effective_user.id,
                    transcription=transcription,
                    content_data=content_data,
                    image_path=image_path
                )
            
            # Отправляем результат для согласования
            await self.show_content_preview(update, context, content, content_data, image_path)
            
        except Exception as e:
            logger.error(f"Ошибка генерации контента: {e}")
            await update.callback_query.edit_message_text(
                "❌ Произошла ошибка при генерации контента. Попробуйте еще раз."
            )

    async def show_content_preview(self, update, context, content, content_data, image_path):
        """Показ предварительного просмотра контента"""
        try:
            # Создаем кнопки для согласования
            keyboard = [
                [InlineKeyboardButton("✅ Одобрить", callback_data=f"approve_content_{content.id}")],
                [InlineKeyboardButton("✏️ Редактировать", callback_data=f"edit_content_{content.id}")],
                [InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_content_{content.id}")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Формируем текст превью
            preview_text = (
                f"🎯 <b>{content_data.get('title', 'Без названия')}</b>\n\n"
                f"📝 <i>{content_data.get('text_content', 'Контент не сгенерирован')}</i>\n\n"
                f"🔤 Тип: {content_data.get('content_type', 'пост')}\n"
                f"🎨 Стиль: {content_data.get('style', 'нейтральный')}\n\n"
                f"Что делаем с контентом?"
            )
            
            # Отправляем изображение с текстом
            if image_path and os.path.exists(image_path):
                with open(image_path, 'rb') as photo:
                    await update.callback_query.message.reply_photo(
                        photo=photo,
                        caption=preview_text,
                        parse_mode='HTML',
                        reply_markup=reply_markup
                    )
            else:
                await update.callback_query.edit_message_text(
                    text=preview_text,
                    parse_mode='HTML',
                    reply_markup=reply_markup
                )
            
        except Exception as e:
            logger.error(f"Ошибка показа превью: {e}")
            await update.callback_query.edit_message_text(
                "❌ Ошибка при отображении контента."
            )

    async def approve_content(self, update: Update, context: ContextTypes.DEFAULT_TYPE, content_id: str):
        """Одобрение и публикация контента"""
        await update.callback_query.edit_message_text(
            f"✅ Контент одобрен!\n"
            f"🚀 Публикуем в социальные сети...\n\n"
            f"ID контента: {content_id}"
        )
        
        # TODO: Здесь будет логика публикации в соцсети
        
    async def reject_content(self, update: Update, context: ContextTypes.DEFAULT_TYPE, content_id: str):
        """Отклонение контента"""
        await update.callback_query.edit_message_text(
            f"❌ Контент отклонен.\n"
            f"Можете отправить новое голосовое сообщение для создания другого контента."
        )
        
    async def edit_content(self, update: Update, context: ContextTypes.DEFAULT_TYPE, content_id: str):
        """Редактирование контента"""
        await update.callback_query.edit_message_text(
            f"✏️ Редактирование контента\n"
            f"Отправьте новый текст или голосовое сообщение с изменениями.\n\n"
            f"ID контента: {content_id}"
        )

# Создаем экземпляр обработчиков
handlers = BotHandlers()