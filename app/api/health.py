from fastapi import APIRouter
from sqlalchemy import text
from app.db.session import engine
from app.services.redis_service import check_redis_connection

router = APIRouter()

async def check_db_connection() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False

@router.get("/health")
async def health_check():
    db_ok = await check_db_connection()
    redis_ok = await check_redis_connection()
    
    status = "ok" if db_ok and redis_ok else "error"
    
    return {
        "status": status,
        "services": {
            "api": "running",
            "db": "connected" if db_ok else "error",
            "redis": "connected" if redis_ok else "error"
        }
    }
