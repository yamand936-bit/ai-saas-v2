import logging
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import get_user_conversation
from app.db.session import get_db
from app.middleware.api_key_middleware import verify_api_key
from app.models.business import Business
from app.models.conversation import Conversation
from app.models.user import User
from app.schemas.chat import ConversationCreate, ChatMessageRequest, MessageResponse
from app.services.auth_service import get_current_user
from app.services.chat_service import ChatService
from app.services.saas_guard import enforce_saas_limits

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/chat",
    tags=["chat"],
    dependencies=[Depends(verify_api_key)],
)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    user_id: uuid.UUID
    title: str
    metadata: dict = Field(validation_alias="conv_metadata")
    status: str


@router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(
    data: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        if str(data.user_id) != str(current_user.id):
            raise HTTPException(
                status_code=403,
                detail="Not authorized to create conversation for another user",
            )
        return await ChatService.create_conversation(
            db, data.business_id, current_user.id, data.title, data.metadata
        )
    except HTTPException:
        raise
    except Exception:
        logger.error("Error creating conversation", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/conversations/{id}/messages", response_model=dict)
async def send_message(
    data: ChatMessageRequest,
    conversation: Conversation = Depends(get_user_conversation),
    db: AsyncSession = Depends(get_db),
    _business: Business = Depends(enforce_saas_limits),
):
    try:
        return await ChatService.send_message(db, conversation.id, data.content)
    except HTTPException:
        raise
    except Exception:
        logger.error("Error sending message", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/conversations/{id}/messages", response_model=List[MessageResponse])
async def get_messages(
    cursor: Optional[uuid.UUID] = None,
    limit: int = Query(50, le=100),
    conversation: Conversation = Depends(get_user_conversation),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await ChatService.get_messages(db, conversation.id, cursor, limit)
    except HTTPException:
        raise
    except Exception:
        logger.error("Error getting messages", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/conversations/{id}/stream")
async def stream_message(
    data: ChatMessageRequest,
    conversation: Conversation = Depends(get_user_conversation),
    db: AsyncSession = Depends(get_db),
    _business: Business = Depends(enforce_saas_limits),
):
    try:
        return StreamingResponse(
            ChatService.stream_message(db, conversation.id, data.content),
            media_type="text/event-stream",
        )
    except HTTPException:
        raise
    except Exception:
        logger.error("Error starting stream", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
