from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Telegram Bot
    telegram_bot_token: str
    
    # API Keys
    chatess_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    
    # Social Media
    vk_access_token: Optional[str] = None
    instagram_access_token: Optional[str] = None
    facebook_access_token: Optional[str] = None
    
    # Database
    database_url: str = "postgresql://postgres:postgres@localhost:5432/content_bot"
    redis_url: str = "redis://localhost:6379"
    
    # Application
    debug: bool = True
    log_level: str = "INFO"
    max_audio_duration: int = 600  # 10 minutes
    max_file_size: int = 50000000  # 50MB
    
    # File Storage
    temp_files_path: str = "/app/temp_files"
    static_files_path: str = "/app/static"
    
    # Security
    secret_key: Optional[str] = None
    admin_username: str = "admin"
    admin_password: str = "admin123"  # В продакшене должен быть сложный
    admin_email: str = "admin@contentbot.local"
    
    # Rate Limiting
    api_rate_limit: int = 100  # запросов в час
    bot_rate_limit: int = 30   # сообщений в 10 минут
    
    # User Limits
    free_daily_limit: int = 10
    premium_daily_limit: int = 1000
    
    # Security Features
    enable_webhook_validation: bool = True
    session_expire_hours: int = 24
    
    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()