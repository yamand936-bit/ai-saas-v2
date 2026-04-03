import logging
import time

from app.core.redis import redis_client
from app.models.subscription import SubscriptionPlan

logger = logging.getLogger(__name__)

PLAN_RATE_LIMITS = {
    SubscriptionPlan.free: 20,
    SubscriptionPlan.pro: 200,
    SubscriptionPlan.enterprise: 2000,
}


class RateLimitService:
    @staticmethod
    async def check_rate_limit(
        business_id: str,
        plan: SubscriptionPlan,
        window_secs: int = 60,
    ) -> bool:
        limit = PLAN_RATE_LIMITS.get(plan, PLAN_RATE_LIMITS[SubscriptionPlan.free])
        current_window = int(time.time() // window_secs)
        key = f"rate_limit:{business_id}:{current_window}"

        current_requests = await redis_client.incr(key)
        if current_requests == 1:
            await redis_client.expire(key, window_secs * 2)

        return current_requests <= limit


async def check_auth_limit(
    ip: str,
    max_attempts: int = 5,
    window_secs: int = 900,
) -> bool:
    """
    Returns True if the IP is within the auth attempt limit.
    Allows max_attempts per window_secs (default: 5 per 15 minutes).
    """
    key = f"auth_limit:{ip}"
    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, window_secs)
    return count <= max_attempts
