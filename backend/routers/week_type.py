import hashlib
import json

import redis.asyncio as redis
from fastapi import APIRouter, Depends, Query

from dependencies.redis import get_redis
from services.week_type_service import week_type_service

router = APIRouter()


def generate_week_type_cache_key(**kwargs):
    params_str = "&".join(
        [f"{k}={v}" for k, v in sorted(kwargs.items()) if v is not None]
    )
    return f"week_type:{hashlib.sha512(params_str.encode()).hexdigest()}"



@router.get("/week-type")
async def get_current_week_type(redis_client: redis.Redis = Depends(get_redis)):
    cache_key = "week_type_current"


    cached_data = await redis_client.get(cache_key)
    if cached_data:
        return json.loads(cached_data)

    result = week_type_service.get_current_week_type()


    await redis_client.setex(cache_key, 3600, json.dumps(result))

    return result


@router.get("/week-type/range")
async def get_week_type_for_range(
    start_date: str = Query(..., description="Start date in YYYY-MM-DD format"),
    end_date: str = Query(..., description="End date in YYYY-MM-DD format"),
    redis_client: redis.Redis = Depends(get_redis),
):
    cache_key = generate_week_type_cache_key(start_date=start_date, end_date=end_date)


    cached_data = await redis_client.get(cache_key)
    if cached_data:
        return json.loads(cached_data)

    result = week_type_service.get_week_type_for_date_range(start_date, end_date)


    await redis_client.setex(cache_key, 1800, json.dumps(result))

    return result


@router.delete("/cache/clear")
async def clear_week_type_cache(redis_client: redis.Redis = Depends(get_redis)):
    """Clear week_type cache using scan_iter for better performance."""
    keys = []
    async for key in redis_client.scan_iter(match="week_type:*"):
        keys.append(key)
    
    if keys:
        # Delete in batches
        batch_size = 100
        for i in range(0, len(keys), batch_size):
            batch = keys[i:i + batch_size]
            await redis_client.delete(*batch)
    return {"message": f"Cleared {len(keys)} cache entries"}
