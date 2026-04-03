import logging
import uuid as uuid_module
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.db.session import get_db
from app.models.business import Business, BusinessPlan
from app.models.user import User, UserRole
from app.services.api_key_service import APIKeyService
from app.services.auth_service import get_current_user
from app.services.usage_service import UsageService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="", tags=["business"])


# ── Schemas ──────────────────────────────────────────────────

class BusinessCreate(BaseModel):
    name: str
    plan: str = "free"


class BusinessSettingsUpdate(BaseModel):
    system_prompt: Optional[str] = None
    primary_provider: Optional[str] = None
    model: Optional[str] = None
    fallback_provider: Optional[str] = None


class ProductCreate(BaseModel):
    name: str
    sku: str
    price: float
    description: str = ""


# ── List businesses (admin only) ──────────────────────────────

@router.get("/admin/businesses", response_model=dict)
async def list_businesses(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=403, detail="Admin role required")

        result = await db.execute(select(Business))
        businesses = result.scalars().all()
        return {
            "businesses": [
                {
                    "id": str(b.id),
                    "name": b.name,
                    "plan": b.plan.value,
                    "is_active": True,
                }
                for b in businesses
            ]
        }
    except HTTPException:
        raise
    except Exception:
        logger.error("List businesses failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ── Business creation (admin only) ────────────────────────────

@router.post("/admin/businesses", response_model=dict)
async def create_business(
    data: BusinessCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=403, detail="Admin role required")

        try:
            plan = BusinessPlan(data.plan)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid plan: {data.plan}")

        raw_key, hashed_key = APIKeyService.generate_api_key()
        business = Business(
            name=data.name,
            plan=plan,
            api_key=hashed_key,
            settings={
                "primary_provider": "openai",
                "system_prompt": "You are a helpful assistant.",
                "api_keys": {},
                "products": [],
            },
        )
        db.add(business)
        await db.commit()
        await db.refresh(business)

        return {
            "id": str(business.id),
            "name": business.name,
            "plan": business.plan.value,
            "api_key": raw_key,
            "message": "Business created. Store the API key — it will not be shown again.",
        }
    except HTTPException:
        raise
    except Exception:
        logger.error("Business creation failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ── API key rotation ──────────────────────────────────────────

@router.post("/business/api-key/rotate", response_model=dict)
async def rotate_api_key(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=403, detail="Only admins can rotate API keys")
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        old_hashed_key: str = business.api_key
        raw_key, hashed_key = APIKeyService.generate_api_key()
        business.api_key = hashed_key
        await db.commit()
        await APIKeyService.invalidate_cache(old_hashed_key)

        return {"message": "API key rotated successfully", "api_key": raw_key}
    except HTTPException:
        raise
    except Exception:
        logger.error("API key rotation failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ── Settings read ─────────────────────────────────────────────

@router.get("/business/settings", response_model=dict)
async def get_settings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        return {"settings": dict(business.settings)}
    except HTTPException:
        raise
    except Exception:
        logger.error("Settings fetch failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ── Settings update ───────────────────────────────────────────

@router.patch("/business/settings", response_model=dict)
async def update_settings(
    data: BusinessSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        settings = dict(business.settings)
        if data.system_prompt is not None:
            settings["system_prompt"] = data.system_prompt
        if data.primary_provider is not None:
            settings["primary_provider"] = data.primary_provider
        if data.model is not None:
            settings["model"] = data.model
        if data.fallback_provider is not None:
            settings["fallback_provider"] = data.fallback_provider

        business.settings = settings
        flag_modified(business, "settings")
        await db.commit()

        return {"message": "Settings updated", "settings": settings}
    except HTTPException:
        raise
    except Exception:
        logger.error("Settings update failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ── Usage ─────────────────────────────────────────────────────

@router.get("/usage", response_model=dict)
async def get_usage(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        business_id_str = str(current_user.business_id)
        tokens_used = await UsageService.get_tokens_today(business_id_str)
        requests_used = await UsageService.get_requests_today(business_id_str)

        limits = {
            BusinessPlan.free: 1_000,
            BusinessPlan.pro: 100_000,
            BusinessPlan.enterprise: "unlimited",
        }

        return {
            "tokens_today": tokens_used,
            "requests_today": requests_used,
            "plan_limits": limits.get(business.plan, 1_000),
            "plan": business.plan.value,
        }
    except HTTPException:
        raise
    except Exception:
        logger.error("Usage fetch failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ── Products (stored in business.settings.products) ───────────

@router.get("/products", response_model=dict)
async def get_products(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        products = business.settings.get("products", [])
        return {"products": products, "count": len(products)}
    except HTTPException:
        raise
    except Exception:
        logger.error("Products fetch failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/products", response_model=dict)
async def add_product(
    data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        settings = dict(business.settings)
        products: list = list(settings.get("products", []))

        new_product = {
            "id": str(uuid_module.uuid4()),
            "name": data.name,
            "sku": data.sku,
            "price": data.price,
            "description": data.description,
        }
        products.append(new_product)
        settings["products"] = products
        business.settings = settings
        flag_modified(business, "settings")
        await db.commit()

        return {"message": "Product added", "product": new_product}
    except HTTPException:
        raise
    except Exception:
        logger.error("Product add failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/products/{product_id}", response_model=dict)
async def delete_product(
    product_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if not current_user.business_id:
            raise HTTPException(status_code=400, detail="User not associated with a business")

        query = select(Business).where(Business.id == current_user.business_id)
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        settings = dict(business.settings)
        products = [p for p in settings.get("products", []) if p.get("id") != product_id]
        settings["products"] = products
        business.settings = settings
        flag_modified(business, "settings")
        await db.commit()

        return {"message": "Product deleted", "remaining": len(products)}
    except HTTPException:
        raise
    except Exception:
        logger.error("Product delete failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")

# ── Admin Metrics ────────────────────────────────────────────────

from sqlalchemy import func

@router.get("/admin/metrics", response_model=dict)
async def get_admin_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=403, detail="Admin role required")

        businesses_count = (await db.execute(select(func.count(Business.id)))).scalar()
        users_count = (await db.execute(select(func.count(User.id)))).scalar()
        
        # Aggregate tokens across all businesses from Redis today
        from datetime import date
        today = date.today().isoformat()
        from app.core.redis import redis_client as _redis
        pattern = f"usage:*:{today}:tokens"
        keys = await _redis.keys(pattern)
        tokens_processed = 0
        for k in keys:
            val = await _redis.get(k)
            if val:
                try:
                    tokens_processed += int(val)
                except ValueError:
                    pass

        return {
            "total_businesses": businesses_count,
            "active_users": users_count,
            "tokens_processed": tokens_processed,
        }
    except HTTPException:
        raise
    except Exception:
        logger.error("Failed fetching admin metrics", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
