import logging
from datetime import datetime, timezone

from app.core.redis import redis_client
from app.models.subscription import SubscriptionPlan

logger = logging.getLogger(__name__)

PLAN_TOKEN_LIMITS = {
    SubscriptionPlan.free: 1_000,
    SubscriptionPlan.pro: 100_000,
    SubscriptionPlan.enterprise: float("inf"),
}


def _today_key(business_id: str, metric: str) -> str:
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"usage:{business_id}:{date_str}:{metric}"


class UsageService:
    @staticmethod
    async def track_usage(business_id: str, tokens: int = 0) -> None:
        req_key = _today_key(business_id, "requests")
        tok_key = _today_key(business_id, "tokens")
        async with redis_client.pipeline() as pipe:
            await pipe.incr(req_key, 1)
            await pipe.incr(tok_key, tokens)
            await pipe.expire(req_key, 86400 * 2)
            await pipe.expire(tok_key, 86400 * 2)
            await pipe.execute()

    @staticmethod
    async def track_request(business_id: str) -> None:
        req_key = _today_key(business_id, "requests")
        await redis_client.incr(req_key)
        await redis_client.expire(req_key, 86400 * 2)

    @staticmethod
    async def track_tokens(business_id: str, tokens: int) -> None:
        tok_key = _today_key(business_id, "tokens")
        await redis_client.incr(tok_key, tokens)
        await redis_client.expire(tok_key, 86400 * 2)

    @staticmethod
    async def check_quota(business_id: str, plan: SubscriptionPlan) -> bool:
        max_tokens = PLAN_TOKEN_LIMITS.get(plan, PLAN_TOKEN_LIMITS[SubscriptionPlan.free])
        if max_tokens == float("inf"):
            return True
        tok_key = _today_key(business_id, "tokens")
        tokens_used = await redis_client.get(tok_key)
        tokens_used = int(tokens_used) if tokens_used else 0
        return tokens_used < max_tokens

    @staticmethod
    async def get_usage(business_id: str) -> dict:
        req_key = _today_key(business_id, "requests")
        tok_key = _today_key(business_id, "tokens")
        req, tok = await redis_client.mget(req_key, tok_key)
        return {
            "requests_today": int(req) if req else 0,
            "tokens_today": int(tok) if tok else 0,
        }

    @staticmethod
    async def get_tokens_today(business_id: str) -> int:
        tok_key = _today_key(business_id, "tokens")
        val = await redis_client.get(tok_key)
        return int(val) if val else 0

    @staticmethod
    async def get_requests_today(business_id: str) -> int:
        req_key = _today_key(business_id, "requests")
        val = await redis_client.get(req_key)
        return int(val) if val else 0
