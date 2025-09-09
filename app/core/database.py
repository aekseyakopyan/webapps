from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
import redis
from app.core.config import settings

# PostgreSQL Database
engine = create_async_engine(
    settings.database_url.replace("postgresql://", "postgresql+asyncpg://"),
    echo=settings.debug
)

SessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()

# Redis Connection
redis_client = redis.from_url(settings.redis_url, decode_responses=True)

async def get_db():
    """Dependency для получения сессии базы данных"""
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

def get_redis():
    """Dependency для получения Redis клиента"""
    return redis_client