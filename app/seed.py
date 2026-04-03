import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from app.models.business import Business, BusinessPlan
from app.models.user import User, UserRole
from app.core.security import get_password_hash
from app.services.api_key_service import APIKeyService

import uuid

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://app_user:app_password@db:5432/app_db")

async def seed():
    engine = create_async_engine(DATABASE_URL)
    async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    
    async with async_session() as db:
        query = select(Business).where(Business.name == "Demo SaaS")
        result = await db.execute(query)
        business = result.scalar_one_or_none()
        
        if not business:
            raw_key, hashed_key = APIKeyService.generate_api_key()
            business = Business(
                name="Demo SaaS",
                plan=BusinessPlan.pro,
                api_key=hashed_key,
                settings={}
            )
            db.add(business)
            await db.commit()
            await db.refresh(business)

            password = "AdminUser123!"
            hashed_password = get_password_hash(password)
            user = User(
                email="admin@demo.com",
                hashed_password=hashed_password,
                role=UserRole.admin,
                is_active=True,
                business_id=business.id
            )
            db.add(user)
            await db.commit()
            print(f"SEEDED:{business.id},{user.id},{raw_key}")
        else:
            print("ALREADY_SEEDED")

if __name__ == "__main__":
    asyncio.run(seed())
