from redis.asyncio import Redis
from app.core.config import settings

async def check_redis_connection() -> bool:
    try:
        redis = Redis.from_url(settings.REDIS_URL)
        res = await redis.ping()
        await redis.aclose()
        return res
    except Exception:
        return False
