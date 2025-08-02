"""
Database connection and session management
"""
import asyncio
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool
from contextlib import asynccontextmanager
import redis.asyncio as redis
from loguru import logger

from config.settings import settings
from models.database import Base


class DatabaseManager:
    """Manages database connections and sessions"""
    
    def __init__(self):
        self.engine = None
        self.async_session_factory = None
        self.redis_client = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize database connections"""
        if self._initialized:
            return
        
        try:
            # PostgreSQL connection
            self.engine = create_async_engine(
                settings.database_url.replace('postgresql://', 'postgresql+asyncpg://'),
                echo=settings.debug,
                poolclass=NullPool if settings.environment == "development" else None,
                pool_pre_ping=True,
                pool_recycle=3600,
            )
            
            self.async_session_factory = async_sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
            
            # Redis connection
            self.redis_client = redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
                health_check_interval=30
            )
            
            # Test connections
            await self._test_connections()
            
            self._initialized = True
            logger.info("Database connections initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database connections: {e}")
            raise
    
    async def _test_connections(self):
        """Test database connections"""
        # Test PostgreSQL
        async with self.engine.begin() as conn:
            await conn.execute("SELECT 1")
        
        # Test Redis
        await self.redis_client.ping()
        
        logger.info("Database connection tests passed")
    
    async def create_tables(self):
        """Create all database tables"""
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    async def drop_tables(self):
        """Drop all database tables (use with caution!)"""
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
            logger.info("Database tables dropped successfully")
        except Exception as e:
            logger.error(f"Failed to drop database tables: {e}")
            raise
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get database session with automatic cleanup"""
        if not self._initialized:
            await self.initialize()
        
        async with self.async_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()
    
    async def get_redis(self) -> redis.Redis:
        """Get Redis client"""
        if not self._initialized:
            await self.initialize()
        return self.redis_client
    
    async def close(self):
        """Close all database connections"""
        if self.engine:
            await self.engine.dispose()
        
        if self.redis_client:
            await self.redis_client.close()
        
        self._initialized = False
        logger.info("Database connections closed")


# Global database manager instance
db_manager = DatabaseManager()


# Convenience functions
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Get database session - convenience function"""
    async with db_manager.get_session() as session:
        yield session


async def get_redis_client() -> redis.Redis:
    """Get Redis client - convenience function"""
    return await db_manager.get_redis()


# Cache utilities
class CacheManager:
    """Redis cache management utilities"""
    
    def __init__(self):
        self.default_ttl = 3600  # 1 hour
    
    async def get(self, key: str) -> str | None:
        """Get value from cache"""
        redis_client = await get_redis_client()
        return await redis_client.get(key)
    
    async def set(self, key: str, value: str, ttl: int = None) -> bool:
        """Set value in cache"""
        redis_client = await get_redis_client()
        ttl = ttl or self.default_ttl
        return await redis_client.setex(key, ttl, value)
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache"""
        redis_client = await get_redis_client()
        return bool(await redis_client.delete(key))
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        redis_client = await get_redis_client()
        return bool(await redis_client.exists(key))
    
    async def increment(self, key: str, amount: int = 1) -> int:
        """Increment counter in cache"""
        redis_client = await get_redis_client()
        return await redis_client.incrby(key, amount)
    
    async def set_hash(self, key: str, mapping: dict, ttl: int = None) -> bool:
        """Set hash in cache"""
        redis_client = await get_redis_client()
        await redis_client.hset(key, mapping=mapping)
        if ttl:
            await redis_client.expire(key, ttl)
        return True
    
    async def get_hash(self, key: str) -> dict:
        """Get hash from cache"""
        redis_client = await get_redis_client()
        return await redis_client.hgetall(key)
    
    async def add_to_set(self, key: str, *values: str) -> int:
        """Add values to set in cache"""
        redis_client = await get_redis_client()
        return await redis_client.sadd(key, *values)
    
    async def get_set_members(self, key: str) -> set:
        """Get all members of a set"""
        redis_client = await get_redis_client()
        return await redis_client.smembers(key)
    
    async def flush_pattern(self, pattern: str) -> int:
        """Delete all keys matching pattern"""
        redis_client = await get_redis_client()
        keys = await redis_client.keys(pattern)
        if keys:
            return await redis_client.delete(*keys)
        return 0


# Global cache manager instance
cache_manager = CacheManager()