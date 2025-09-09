from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(Integer, unique=True, index=True, nullable=False)
    username = Column(String(255), nullable=True)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    language_code = Column(String(10), default="ru")
    
    # Настройки пользователя
    content_style = Column(String(50), default="neutral")  # neutral, friendly, professional, creative
    default_platforms = Column(Text, nullable=True)  # JSON строка с платформами по умолчанию
    
    # Статусы и метаинформация
    is_active = Column(Boolean, default=True)
    is_premium = Column(Boolean, default=False)
    is_admin = Column(Boolean, default=False)
    is_banned = Column(Boolean, default=False)
    
    # Лимиты и ограничения
    daily_requests_limit = Column(Integer, default=10)
    requests_used_today = Column(Integer, default=0)
    last_request_date = Column(DateTime(timezone=True), nullable=True)
    
    # Безопасность
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    contents = relationship("Content", back_populates="user")
    social_accounts = relationship("SocialAccount", back_populates="user")
    publications = relationship("Publication", back_populates="user")
    
    def __repr__(self):
        return f"<User(id={self.id}, telegram_id={self.telegram_id}, username={self.username})>"