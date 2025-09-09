from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Enum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import enum

class ContentStatus(enum.Enum):
    PROCESSING = "processing"
    GENERATED = "generated"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"

class ContentType(enum.Enum):
    ARTICLE = "article"
    POST = "post"
    STORY = "story"
    THREAD = "thread"

class Content(Base):
    __tablename__ = "contents"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Исходные данные
    voice_message_path = Column(String(500), nullable=True)
    transcription = Column(Text, nullable=True)
    original_request = Column(Text, nullable=True)
    
    # Тип и параметры контента
    content_type = Column(Enum(ContentType), nullable=False)
    topic = Column(String(500), nullable=True)
    style = Column(String(50), nullable=True)
    target_audience = Column(String(100), nullable=True)
    
    # Сгенерированный контент
    title = Column(String(500), nullable=True)
    text_content = Column(Text, nullable=True)
    image_path = Column(String(500), nullable=True)
    image_prompt = Column(Text, nullable=True)
    
    # Статус и метаинформация
    status = Column(Enum(ContentStatus), default=ContentStatus.PROCESSING)
    is_scheduled = Column(Boolean, default=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="contents")
    publications = relationship("Publication", back_populates="content")
    
    def __repr__(self):
        return f"<Content(id={self.id}, type={self.content_type}, status={self.status})>"