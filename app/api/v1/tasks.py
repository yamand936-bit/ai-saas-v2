from fastapi import APIRouter, Depends
from celery.result import AsyncResult

from app.middleware.api_key_middleware import verify_api_key
from app.models.user import User
from app.services.auth_service import get_current_user
from app.worker.celery_app import celery_app

router = APIRouter(
    tags=["tasks"],
    dependencies=[Depends(verify_api_key)],
)


@router.get("/tasks/{task_id}/status")
async def get_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
):
    result = AsyncResult(task_id, app=celery_app)
    return {
        "task_id": task_id,
        "status": result.status,
        "result": result.result if result.ready() else None,
    }
