from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Enum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import enum

class PublicationStatus(enum.Enum):
    PENDING = "pending"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"
    SCHEDULED = "scheduled"

class Publication(Base):
    __tablename__ = "publications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content_id = Column(Integer, ForeignKey("contents.id"), nullable=False)
    social_account_id = Column(Integer, ForeignKey("social_accounts.id"), nullable=False)
    
    # Данные публикации
    platform_post_id = Column(String(255), nullable=True)  # ID поста в социальной сети
    post_url = Column(Text, nullable=True)  # Ссылка на опубликованный пост
    
    # Адаптированный контент для платформы
    adapted_text = Column(Text, nullable=True)
    adapted_hashtags = Column(Text, nullable=True)
    
    # Статус и планирование
    status = Column(Enum(PublicationStatus), default=PublicationStatus.PENDING)
    is_scheduled = Column(Boolean, default=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    
    # Ошибки и повторы
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="publications")
    content = relationship("Content", back_populates="publications")
    social_account = relationship("SocialAccount", back_populates="publications")
    
    def __repr__(self):
        return f"<Publication(id={self.id}, content_id={self.content_id}, status={self.status})>"