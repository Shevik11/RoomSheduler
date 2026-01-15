import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as redis
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from dependencies.redis import get_redis_dependency, health_check, init_redis_pool, close_redis_pool
from dependencies.database import SessionLocal
from routers import days, groups, lessons, rooms, teachers, week_type


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Lifespan context manager for FastAPI startup/shutdown events."""
    # Startup
    await init_redis_pool()
    
    # Wait for database connection
    max_attempts = 30  # ~2.5 minutes
    delay_seconds = 5
    
    for _ in range(max_attempts):
        try:
            db = SessionLocal()
            db.execute(text("SELECT 1"))
            db.close()
            break
        except Exception:
            import time
            time.sleep(delay_seconds)
    
    yield
    
    # Shutdown
    await close_redis_pool()


# Get CORS origins from environment variable
cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:8080,http://localhost:3000,http://localhost:5173")
cors_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Include routers
app.include_router(days.router)
app.include_router(rooms.router)
app.include_router(lessons.router)
app.include_router(groups.router)
app.include_router(teachers.router)
app.include_router(week_type.router)




@app.get("/health/redis")
async def redis_health_check():
    # Check Redis connection status
    is_healthy = await health_check()
    return {"redis": "healthy" if is_healthy else "unhealthy"}


@app.get("/test-redis")
async def test_redis(redis_client: redis.Redis = Depends(get_redis_dependency)):
    # Test endpoint for Redis functionality
    if redis_client is None:
        return {"message": "Redis is not available", "test_value": None}
    await redis_client.set("test_key", "test_value")
    value = await redis_client.get("test_key")
    return {"message": "Redis is working!", "test_value": value}


@app.delete("/cache/clear-all")
async def clear_all_caches(redis_client: redis.Redis = Depends(get_redis_dependency)):
    # Clear all cache using scan_iter instead of keys() for better performance
    if redis_client is None:
        return {
            "message": "Redis is not available, cannot clear cache",
            "cleared_entries": 0,
            "patterns": [],
        }
    
    cache_patterns = [
        "days_cache:*",
        "lessons_suggestions:*",
        "lessons_all_subjects",
        "rooms_suggestions:*",
        "rooms_busy:*",
        "room_schedule:*",
        "rooms_all_rooms",
        "groups_suggestions:*",
        "groups_all_groups",
        "teachers_suggestions:*",
        "teachers_all_teachers",
        "week_type:*",
    ]

    all_keys = []
    for pattern in cache_patterns:
        async for key in redis_client.scan_iter(match=pattern):
            all_keys.append(key)

    if all_keys:
        # Delete in batches to avoid overwhelming Redis
        batch_size = 100
        for i in range(0, len(all_keys), batch_size):
            batch = all_keys[i:i + batch_size]
            await redis_client.delete(*batch)

    return {
        "message": "Cleared all caches",
        "cleared_entries": len(all_keys),
        "patterns": cache_patterns,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
