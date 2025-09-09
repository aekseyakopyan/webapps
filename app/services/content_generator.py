import httpx
import json
import re
from typing import Dict, Optional
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class ContentGeneratorService:
    def __init__(self):
        self.chatess_api_key = settings.chatess_api_key
        self.openai_api_key = settings.openai_api_key
        
    async def generate_content(self, transcription: str) -> Optional[Dict]:
        """Генерация контента на основе транскрипции"""
        
        # Анализируем запрос для определения типа контента
        content_analysis = self._analyze_request(transcription)
        
        # Генерируем контент через доступные API
        if self.chatess_api_key:
            try:
                result = await self._generate_with_chatess(transcription, content_analysis)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Ошибка Chatess.ai: {e}")
        
        if self.openai_api_key:
            try:
                result = await self._generate_with_openai(transcription, content_analysis)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Ошибка OpenAI: {e}")
        
        # Fallback на локальную генерацию
        return await self._generate_mock_content(transcription, content_analysis)
    
    def _analyze_request(self, transcription: str) -> Dict:
        """Анализ запроса для определения типа и параметров контента"""
        text_lower = transcription.lower()
        
        # Определяем тип контента
        if any(word in text_lower for word in ['статья', 'статью', 'article']):
            content_type = 'article'
        elif any(word in text_lower for word in ['пост', 'post', 'публикация']):
            content_type = 'post'
        elif any(word in text_lower for word in ['история', 'story', 'сторис']):
            content_type = 'story'
        elif any(word in text_lower for word in ['тред', 'thread', 'цепочка']):
            content_type = 'thread'
        else:
            content_type = 'post'  # по умолчанию
        
        # Определяем стиль
        if any(word in text_lower for word in ['официальный', 'профессиональный', 'деловой']):
            style = 'professional'
        elif any(word in text_lower for word in ['креативный', 'творческий', 'необычный']):
            style = 'creative'
        elif any(word in text_lower for word in ['дружеский', 'неформальный', 'простой']):
            style = 'friendly'
        else:
            style = 'neutral'
        
        # Извлекаем тему
        topic_keywords = self._extract_topic_keywords(transcription)
        
        return {
            'content_type': content_type,
            'style': style,
            'topic_keywords': topic_keywords,
            'original_request': transcription
        }
    
    def _extract_topic_keywords(self, text: str) -> str:
        """Извлечение ключевых слов темы из запроса"""
        # Простое извлечение темы после ключевых фраз
        patterns = [
            r'(?:про|о|об|about|on)\s+([^.!?]+)',
            r'(?:тему|topic|theme)\s+([^.!?]+)',
            r'(?:статью|пост|контент)(?:\s+про|\s+о|\s+об)?\s+([^.!?]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text.lower())
            if match:
                return match.group(1).strip()
        
        # Если не нашли, возвращаем весь текст как тему
        return text.strip()
    
    async def _generate_with_chatess(self, transcription: str, analysis: Dict) -> Optional[Dict]:
        """Генерация через Chatess.ai"""
        prompt = self._build_content_prompt(transcription, analysis)
        
        url = "https://api.chatess.ai/v1/chat/completions"
        
        data = {
            "model": "gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": "Ты - профессиональный копирайтер. Создавай качественный контент на русском языке."},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 2000,
            "temperature": 0.7
        }
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.chatess_api_key}",
                    "Content-Type": "application/json"
                },
                json=data
            )
            
            if response.status_code == 200:
                result = response.json()
                content_text = result["choices"][0]["message"]["content"]
                return self._parse_generated_content(content_text, analysis)
            else:
                logger.error(f"Chatess.ai API error: {response.status_code} - {response.text}")
                return None
    
    async def _generate_with_openai(self, transcription: str, analysis: Dict) -> Optional[Dict]:
        """Генерация через OpenAI API"""
        prompt = self._build_content_prompt(transcription, analysis)
        
        url = "https://api.openai.com/v1/chat/completions"
        
        data = {
            "model": "gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": "Ты - профессиональный копирайтер. Создавай качественный контент на русском языке."},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 2000,
            "temperature": 0.7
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
                content_text = result["choices"][0]["message"]["content"]
                return self._parse_generated_content(content_text, analysis)
            else:
                logger.error(f"OpenAI API error: {response.status_code} - {response.text}")
                return None
    
    def _build_content_prompt(self, transcription: str, analysis: Dict) -> str:
        """Формирование промпта для генерации контента"""
        content_type = analysis['content_type']
        style = analysis['style']
        topic = analysis['topic_keywords']
        
        style_instructions = {
            'professional': 'в профессиональном деловом стиле',
            'creative': 'в креативном творческом стиле', 
            'friendly': 'в дружеском неформальном стиле',
            'neutral': 'в нейтральном информативном стиле'
        }
        
        type_instructions = {
            'article': 'подробную статью (800-1200 слов) с заголовком',
            'post': 'краткий пост (200-400 слов) для социальных сетей',
            'story': 'короткую историю (100-200 слов) для Stories',
            'thread': 'цепочку постов (5-7 частей по 100-150 слов каждая)'
        }
        
        prompt = f"""
Запрос пользователя: "{transcription}"

Создай {type_instructions.get(content_type, 'пост')} {style_instructions.get(style, '')} на тему: {topic}

Требования:
1. Контент должен быть качественным и интересным
2. Использовать естественный русский язык
3. Включить подходящие эмоджи (2-3 штуки)
4. Добавить призыв к действию в конце

Формат ответа:
ЗАГОЛОВОК: [заголовок]
КОНТЕНТ: [основной текст]
ПРОМПТ_ИЗОБРАЖЕНИЯ: [описание для генерации изображения]
ТИП: {content_type}
СТИЛЬ: {style}
"""
        
        return prompt
    
    def _parse_generated_content(self, content_text: str, analysis: Dict) -> Dict:
        """Парсинг сгенерированного контента"""
        lines = content_text.strip().split('\n')
        
        result = {
            'content_type': analysis['content_type'],
            'style': analysis['style'],
            'title': '',
            'text_content': '',
            'image_prompt': '',
            'original_request': analysis['original_request']
        }
        
        current_section = None
        
        for line in lines:
            line = line.strip()
            if line.startswith('ЗАГОЛОВОК:'):
                result['title'] = line.replace('ЗАГОЛОВОК:', '').strip()
                current_section = 'title'
            elif line.startswith('КОНТЕНТ:'):
                result['text_content'] = line.replace('КОНТЕНТ:', '').strip()
                current_section = 'content'
            elif line.startswith('ПРОМПТ_ИЗОБРАЖЕНИЯ:'):
                result['image_prompt'] = line.replace('ПРОМПТ_ИЗОБРАЖЕНИЯ:', '').strip()
                current_section = 'image_prompt'
            elif line.startswith('ТИП:'):
                result['content_type'] = line.replace('ТИП:', '').strip()
            elif line.startswith('СТИЛЬ:'):
                result['style'] = line.replace('СТИЛЬ:', '').strip()
            elif line and current_section:
                # Продолжение предыдущей секции
                if current_section == 'content':
                    result['text_content'] += '\n' + line
                elif current_section == 'image_prompt':
                    result['image_prompt'] += ' ' + line
        
        # Если парсинг не удался, используем весь текст как контент
        if not result['text_content']:
            result['text_content'] = content_text
            result['title'] = analysis['topic_keywords'][:50] + '...'
            result['image_prompt'] = analysis['topic_keywords']
        
        return result
    
    async def _generate_mock_content(self, transcription: str, analysis: Dict) -> Dict:
        """Заглушка генерации контента для демонстрации"""
        topic = analysis['topic_keywords']
        content_type = analysis['content_type']
        
        mock_contents = {
            'article': {
                'title': f"Полное руководство по {topic}",
                'text_content': f"🔍 В этой статье мы подробно рассмотрим тему '{topic}' и изучим все ключевые аспекты.\n\n📝 Основные моменты:\n• Важность данной темы\n• Практические применения\n• Советы экспертов\n\n💡 Заключение: {topic} играет важную роль в современном мире.",
                'image_prompt': f"Профессиональная иллюстрация на тему {topic}, современный дизайн"
            },
            'post': {
                'title': f"Интересные факты о {topic}",
                'text_content': f"🚀 Что нужно знать про {topic}?\n\n✨ Это актуальная тема, которая интересует многих. Поделюсь полезной информацией!\n\n💭 А что вы думаете об этом? Пишите в комментариях! 👇",
                'image_prompt': f"Яркая иллюстрация {topic}, социальные сети стиль"
            }
        }
        
        template = mock_contents.get(content_type, mock_contents['post'])
        
        return {
            'content_type': content_type,
            'style': analysis['style'],
            'title': template['title'],
            'text_content': template['text_content'],
            'image_prompt': template['image_prompt'],
            'original_request': transcription
        }