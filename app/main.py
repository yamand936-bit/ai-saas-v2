from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.business import router as business_router
from app.api.v1.chat import router as chat_router
from app.api.v1.tasks import router as tasks_router
from app.core.config import settings
from app.core.logger import setup_logging

setup_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up FastAPI app", environment=settings.ENVIRONMENT)
    yield
    logger.info("Shutting down FastAPI app")


app = FastAPI(lifespan=lifespan)

app.include_router(health_router)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(business_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
