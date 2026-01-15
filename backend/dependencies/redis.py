import logging
import os
from typing import Optional

import redis.asyncio as redis
from dotenv import load_dotenv
from fastapi import Depends

logger = logging.getLogger(__name__)

load_dotenv()

REDIS_HOST = os.getenv("REDIS_HOST")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")
REDIS_USERNAME = os.getenv("REDIS_USERNAME")

REDIS_DISABLED = os.getenv("REDIS_DISABLED", "false").lower() == "true"

# Global Redis connection pool
_redis_pool: Optional[redis.Redis] = None


async def init_redis_pool():
    """Initialize Redis connection pool on application startup."""
    global _redis_pool
    if REDIS_DISABLED:
        logger.warning("Redis is disabled")
        return
    
    try:
        _redis_pool = redis.ConnectionPool(
            host=REDIS_HOST,
            port=REDIS_PORT,
            username=REDIS_USERNAME,
            password=REDIS_PASSWORD,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30,
            max_connections=50,
        )
        # Test connection
        client = redis.Redis(connection_pool=_redis_pool)
        await client.ping()
        logger.info("Redis connection pool initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Redis connection pool: {e}")
        _redis_pool = None
        raise


async def close_redis_pool():
    """Close Redis connection pool on application shutdown."""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None
        logger.info("Redis connection pool closed")


def get_redis_client() -> redis.Redis:
    """Get Redis client from connection pool (synchronous for backwards compatibility)."""
    if REDIS_DISABLED or _redis_pool is None:
        raise RuntimeError("Redis is not available")
    return redis.Redis(connection_pool=_redis_pool)


async def get_redis_async() -> redis.Redis:
    """Get Redis client from connection pool (async)."""
    if REDIS_DISABLED or _redis_pool is None:
        raise RuntimeError("Redis is not available")
    return redis.Redis(connection_pool=_redis_pool)


async def get_redis_dependency():
    """FastAPI dependency to get Redis client."""
    if REDIS_DISABLED or _redis_pool is None:
        logger.warning("Redis is disabled or not initialized, returning None")
        yield None
        return
    
    try:
        redis_client = redis.Redis(connection_pool=_redis_pool)
        yield redis_client
    except Exception as e:
        logger.error(f"Redis dependency failed: {e}")
        raise


# Backwards compatibility alias
async def get_redis():
    """Backwards compatibility function."""
    return await get_redis_async()


async def health_check():
    """Check Redis health status."""
    if REDIS_DISABLED or _redis_pool is None:
        return False
    try:
        redis_client = redis.Redis(connection_pool=_redis_pool)
        await redis_client.ping()
        return True
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return False


async def safe_redis_operation(operation, fallback_value=None):
    """Safely execute Redis operation with error handling."""
    if REDIS_DISABLED or _redis_pool is None:
        logger.warning("Redis is not available, returning fallback value")
        return fallback_value
    try:
        redis_client = redis.Redis(connection_pool=_redis_pool)
        result = await operation(redis_client)
        return result
    except Exception as e:
        logger.error(f"Redis operation failed: {e}")
        return fallback_value


def is_redis_available():
    return not REDIS_DISABLED
