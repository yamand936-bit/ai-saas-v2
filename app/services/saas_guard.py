import logging
from fastapi import Request, HTTPException, status
from app.models.business import Business
from app.services.rate_limit_service import RateLimitService
from app.services.usage_service import UsageService

logger = logging.getLogger(__name__)


async def enforce_saas_limits(request: Request) -> Business:
    """
    Dependency applied to every billable endpoint.
    Requires verify_api_key to have already run (sets request.state.business).
    1. Checks per-minute rate limit for the business plan.
    2. Checks daily token quota for the business plan.
    Raises HTTP 429 on violation.
    """
    business: Business = getattr(request.state, "business", None)
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key validation did not complete",
        )

    plan = business.plan

    # Rate limit
    allowed = await RateLimitService.check_rate_limit(str(business.id), plan)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please slow down.",
            headers={"Retry-After": "60"},
        )

    # Daily token quota
    within_quota = await UsageService.check_quota(str(business.id), plan)
    if not within_quota:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily token quota exceeded for your plan.",
        )

    # Track this request
    await UsageService.track_request(str(business.id))

    return business
