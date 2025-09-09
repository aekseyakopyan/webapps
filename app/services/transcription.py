import httpx
import aiofiles
import os
from app.core.config import settings
from app.core.exceptions import TranscriptionError, ExternalServiceError
from app.core.circuit_breaker import get_transcription_circuit_breaker
import logging
import asyncio

logger = logging.getLogger(__name__)

class TranscriptionService:
    def __init__(self):
        self.chatess_api_key = settings.chatess_api_key
        self.openai_api_key = settings.openai_api_key
        
    async def transcribe_audio(self, audio_file_path: str) -> str:
        """Транскрибация аудиофайла через доступные API"""
        
        # Валидация файла
        if not self.is_audio_file_valid(audio_file_path):
            raise TranscriptionError("Invalid audio file", {
                "file_path": audio_file_path,
                "file_exists": os.path.exists(audio_file_path)
            })
        
        circuit_breaker = get_transcription_circuit_breaker()
        errors = []
        
        # Пробуем сначала Chatess.ai (бесплатный)
        if self.chatess_api_key:
            try:
                result = await circuit_breaker.call(
                    self._transcribe_with_chatess, audio_file_path
                )
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Ошибка Chatess.ai: {e}")
                errors.append(f"Chatess.ai: {str(e)}")
        
        # Fallback на OpenAI Whisper
        if self.openai_api_key:
            try:
                result = await circuit_breaker.call(
                    self._transcribe_with_openai, audio_file_path
                )
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Ошибка OpenAI: {e}")
                errors.append(f"OpenAI: {str(e)}")
        
        # Если все API недоступны, используем локальную заглушку
        logger.warning("Все API транскрибации недоступны, используем заглушку")
        
        if not self.chatess_api_key and not self.openai_api_key:
            # Если нет API ключей, используем заглушку
            return await self._mock_transcription(audio_file_path)
        else:
            # Если есть API ключи, но все сервисы недоступны - это ошибка
            raise TranscriptionError(
                "All transcription services are unavailable", 
                {"errors": errors}
            )
    
    async def _transcribe_with_chatess(self, audio_file_path: str) -> str:
        """Транскрибация через Chatess.ai API"""
        url = "https://api.chatess.ai/v1/audio/transcriptions"
        
        async with aiofiles.open(audio_file_path, 'rb') as f:
            audio_data = await f.read()
        
        files = {"file": ("audio.ogg", audio_data, "audio/ogg")}
        data = {"model": "whisper-1"}
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.chatess_api_key}"},
                files=files,
                data=data
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get("text", "").strip()
            else:
                logger.error(f"Chatess.ai API error: {response.status_code} - {response.text}")
                return None
    
    async def _transcribe_with_openai(self, audio_file_path: str) -> str:
        """Транскрибация через OpenAI Whisper API"""
        url = "https://api.openai.com/v1/audio/transcriptions"
        
        async with aiofiles.open(audio_file_path, 'rb') as f:
            audio_data = await f.read()
        
        files = {"file": ("audio.ogg", audio_data, "audio/ogg")}
        data = {"model": "whisper-1"}
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.openai_api_key}"},
                files=files,
                data=data
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get("text", "").strip()
            else:
                logger.error(f"OpenAI API error: {response.status_code} - {response.text}")
                return None
    
    async def _mock_transcription(self, audio_file_path: str) -> str:
        """Заглушка транскрибации для демонстрации"""
        # Проверяем размер файла для генерации более реалистичного текста
        file_size = os.path.getsize(audio_file_path)
        
        if file_size < 10000:  # Маленький файл
            return "Напиши короткий пост про технологии"
        elif file_size < 50000:  # Средний файл
            return "Создай статью про искусственный интеллект и его влияние на будущее"
        else:  # Большой файл
            return ("Сгенерируй подробную статью про развитие нейросетей, "
                   "включи примеры использования и перспективы развития технологии")
    
    def is_audio_file_valid(self, file_path: str) -> bool:
        """Проверка валидности аудиофайла"""
        if not os.path.exists(file_path):
            return False
            
        file_size = os.path.getsize(file_path)
        if file_size > settings.max_file_size:
            return False
            
        # Проверяем расширение файла
        valid_extensions = ['.ogg', '.mp3', '.m4a', '.wav']
        file_ext = os.path.splitext(file_path)[1].lower()
        
        return file_ext in valid_extensions