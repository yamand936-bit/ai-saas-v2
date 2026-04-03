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

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://user:password@localhost:5432/app")
engine = create_async_engine(DATABASE_URL)
async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def seed():
    async with async_session() as db:
        # Create business
        raw_key, hashed_key = APIKeyService.generate_api_key()
        business = Business(
            name="Demo Business",
            plan=BusinessPlan.pro,
            api_key=hashed_key,
            settings={}
        )
        db.add(business)
        await db.commit()
        await db.refresh(business)

        # Create admin user
        password = "AdminUser123"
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

        print(f"EMAIL: {user.email}")
        print(f"PASSWORD: {password}")
        print(f"API_KEY: {raw_key}")

if __name__ == "__main__":
    asyncio.run(seed())
