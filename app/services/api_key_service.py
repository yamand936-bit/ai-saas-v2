import hashlib
import logging
import secrets
import uuid as uuid_module

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import redis_client
from app.models.business import Business

logger = logging.getLogger(__name__)

API_KEY_CACHE_TTL = 60  # seconds


class APIKeyService:
    @staticmethod
    def generate_api_key(prefix: str = "sk_live_") -> tuple[str, str]:
        """Returns (raw_key, hashed_key). Store the hash; give raw to client once."""
        raw_key = f"{prefix}{secrets.token_urlsafe(32)}"
        hashed_key = hashlib.sha256(raw_key.encode()).hexdigest()
        return raw_key, hashed_key

    @staticmethod
    def hash_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode()).hexdigest()

    @staticmethod
    async def verify_api_key(db: AsyncSession, raw_key: str) -> Business | None:
        hashed_key = hashlib.sha256(raw_key.encode()).hexdigest()
        cache_key = f"api_key:{hashed_key}"

        # Redis cache hit — avoid DB round-trip
        cached_business_id = await redis_client.get(cache_key)
        if cached_business_id:
            try:
                query = select(Business).where(
                    Business.id == uuid_module.UUID(cached_business_id)
                )
                result = await db.execute(query)
                business = result.scalar_one_or_none()
                if business:
                    return business
            except Exception:
                pass
            # Stale entry — evict and fall through to DB
            await redis_client.delete(cache_key)

        # DB lookup
        query = select(Business).where(Business.api_key == hashed_key)
        result = await db.execute(query)
        business = result.scalar_one_or_none()

        if business:
            await redis_client.setex(cache_key, API_KEY_CACHE_TTL, str(business.id))

        return business

    @staticmethod
    async def invalidate_cache(hashed_key: str) -> None:
        """Evict a hashed API key from the Redis cache (call on rotation)."""
        cache_key = f"api_key:{hashed_key}"
        await redis_client.delete(cache_key)
