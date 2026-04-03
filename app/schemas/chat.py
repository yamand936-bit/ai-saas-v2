import uuid
from typing import Optional
from pydantic import BaseModel, Field, validator
from app.models.message import MessageRole

class MessageCreate(BaseModel):
    conversation_id: uuid.UUID
    role: MessageRole
    content: str
    tokens_used: Optional[int] = None
    provider: Optional[str] = None
    latency_ms: Optional[int] = None

class MessageResponse(MessageCreate):
    id: uuid.UUID

    class Config:
        from_attributes = True

class SendMessageResponse(BaseModel):
    task_id: str
    status: str

class ConversationCreate(BaseModel):
    business_id: uuid.UUID
    user_id: uuid.UUID
    title: str
    metadata: dict = Field(default_factory=dict)

class ChatMessageRequest(BaseModel):
    content: str = Field(..., max_length=5000)

    @validator("content")
    def validate_content(cls, v):
        if not v.strip():
            raise ValueError("Empty message")
        return v.strip()
