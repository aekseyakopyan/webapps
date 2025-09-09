import httpx
import aiofiles
import os
from typing import Optional
from app.core.config import settings
import logging
import uuid

logger = logging.getLogger(__name__)

class ImageGeneratorService:
    def __init__(self):
        self.openai_api_key = settings.openai_api_key
        
    async def generate_image(self, title: str, prompt: str) -> Optional[str]:
        """Генерация изображения для контента"""
        
        # Формируем промпт для изображения
        image_prompt = self._build_image_prompt(title, prompt)
        
        # Пробуем различные API для генерации
        if self.openai_api_key:
            try:
                result = await self._generate_with_dalle(image_prompt)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Ошибка DALL-E: {e}")
        
        # Пробуем бесплатные API
        try:
            result = await self._generate_with_free_api(image_prompt)
            if result:
                return result
        except Exception as e:
            logger.warning(f"Ошибка бесплатного API: {e}")
        
        # Fallback - создаем заглушку изображения
        return await self._create_placeholder_image(title, prompt)
    
    def _build_image_prompt(self, title: str, prompt: str) -> str:
        """Формирование промпта для генерации изображения"""
        if prompt and len(prompt) > 10:
            base_prompt = prompt
        else:
            base_prompt = title
            
        # Добавляем стилистические указания
        enhanced_prompt = f"{base_prompt}, professional illustration, modern design, high quality, detailed, vibrant colors"
        
        # Ограничиваем длину промпта
        if len(enhanced_prompt) > 1000:
            enhanced_prompt = enhanced_prompt[:1000]
            
        return enhanced_prompt
    
    async def _generate_with_dalle(self, prompt: str) -> Optional[str]:
        """Генерация через DALL-E API"""
        url = "https://api.openai.com/v1/images/generations"
        
        data = {
            "model": "dall-e-2",
            "prompt": prompt,
            "n": 1,
            "size": "1024x1024",
            "quality": "standard"
        }
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.openai_api_key}",
                    "Content-Type": "application/json"
                },
                json=data
            )
            
            if response.status_code == 200:
                result = response.json()
                image_url = result["data"][0]["url"]
                
                # Скачиваем изображение
                return await self._download_image(image_url)
            else:
                logger.error(f"DALL-E API error: {response.status_code} - {response.text}")
                return None
    
    async def _generate_with_free_api(self, prompt: str) -> Optional[str]:
        """Генерация через бесплатные API (например, Stable Diffusion)"""
        # Пример использования Hugging Face Inference API (бесплатный)
        url = "https://api-inference.huggingface.co/models/runwayml/stable-diffusion-v1-5"
        
        # Переводим промпт на английский для лучшего результата
        english_prompt = await self._translate_to_english(prompt)
        
        data = {"inputs": english_prompt}
        
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    url,
                    headers={"Authorization": "Bearer hf_demo"},  # Демо токен
                    json=data
                )
                
                if response.status_code == 200:
                    # Сохраняем полученное изображение
                    image_filename = f"generated_{uuid.uuid4().hex}.jpg"
                    image_path = os.path.join(settings.static_files_path, image_filename)
                    
                    async with aiofiles.open(image_path, 'wb') as f:
                        await f.write(response.content)
                    
                    return image_path
                    
        except Exception as e:
            logger.warning(f"Ошибка Hugging Face API: {e}")
            
        return None
    
    async def _translate_to_english(self, text: str) -> str:
        """Простой перевод русских слов на английский для промпта"""
        translations = {
            'искусственный интеллект': 'artificial intelligence',
            'технологии': 'technology',
            'наука': 'science',
            'образование': 'education',
            'здоровье': 'health',
            'путешествия': 'travel',
            'еда': 'food',
            'спорт': 'sport',
            'музыка': 'music',
            'искусство': 'art',
            'природа': 'nature',
            'бизнес': 'business'
        }
        
        text_lower = text.lower()
        for ru_word, en_word in translations.items():
            if ru_word in text_lower:
                text = text.replace(ru_word, en_word)
                
        return text
    
    async def _download_image(self, image_url: str) -> Optional[str]:
        """Скачивание изображения по URL"""
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.get(image_url)
                
                if response.status_code == 200:
                    image_filename = f"downloaded_{uuid.uuid4().hex}.jpg"
                    image_path = os.path.join(settings.static_files_path, image_filename)
                    
                    # Создаем директорию если не существует
                    os.makedirs(settings.static_files_path, exist_ok=True)
                    
                    async with aiofiles.open(image_path, 'wb') as f:
                        await f.write(response.content)
                    
                    return image_path
                    
        except Exception as e:
            logger.error(f"Ошибка скачивания изображения: {e}")
            
        return None
    
    async def _create_placeholder_image(self, title: str, prompt: str) -> Optional[str]:
        """Создание изображения-заглушки"""
        try:
            from PIL import Image, ImageDraw, ImageFont
            
            # Создаем простое изображение с текстом
            img = Image.new('RGB', (1024, 1024), color=(70, 130, 180))
            draw = ImageDraw.Draw(img)
            
            # Пытаемся загрузить шрифт
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 60)
                small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
            except:
                font = ImageFont.load_default()
                small_font = ImageFont.load_default()
            
            # Рисуем заголовок
            title_text = title[:30] + "..." if len(title) > 30 else title
            
            # Получаем размеры текста
            bbox = draw.textbbox((0, 0), title_text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            # Позиционируем текст по центру
            x = (1024 - text_width) // 2
            y = (1024 - text_height) // 2 - 100
            
            # Рисуем тень
            draw.text((x + 3, y + 3), title_text, font=font, fill=(0, 0, 0, 128))
            # Рисуем основной текст
            draw.text((x, y), title_text, font=font, fill=(255, 255, 255))
            
            # Добавляем подпись
            subtitle = "Generated Content"
            bbox_sub = draw.textbbox((0, 0), subtitle, font=small_font)
            sub_width = bbox_sub[2] - bbox_sub[0]
            sub_x = (1024 - sub_width) // 2
            sub_y = y + text_height + 50
            
            draw.text((sub_x, sub_y), subtitle, font=small_font, fill=(200, 200, 200))
            
            # Сохраняем изображение
            os.makedirs(settings.static_files_path, exist_ok=True)
            image_filename = f"placeholder_{uuid.uuid4().hex}.jpg"
            image_path = os.path.join(settings.static_files_path, image_filename)
            
            img.save(image_path, "JPEG", quality=85)
            return image_path
            
        except Exception as e:
            logger.error(f"Ошибка создания заглушки изображения: {e}")
            return None
    
    def get_image_url(self, image_path: str) -> str:
        """Получение URL изображения для отображения"""
        if not image_path or not os.path.exists(image_path):
            return None
            
        filename = os.path.basename(image_path)
        return f"/static/{filename}"