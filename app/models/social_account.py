from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import enum

class SocialPlatform(enum.Enum):
    INSTAGRAM = "instagram"
    VK = "vk"
    TELEGRAM = "telegram"
    FACEBOOK = "facebook"
    TWITTER = "twitter"

class SocialAccount(Base):
    __tablename__ = "social_accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Платформа и учетные данные
    platform = Column(Enum(SocialPlatform), nullable=False)
    account_name = Column(String(255), nullable=True)
    account_id = Column(String(255), nullable=True)
    
    # Токены и настройки доступа
    access_token = Column(Text, nullable=True)
    refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # Настройки публикации
    is_active = Column(Boolean, default=True)
    auto_publish = Column(Boolean, default=False)
    default_hashtags = Column(Text, nullable=True)  # JSON строка с хештегами
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="social_accounts")
    publications = relationship("Publication", back_populates="social_account")
    
    def __repr__(self):
        return f"<SocialAccount(id={self.id}, platform={self.platform}, account={self.account_name})>"