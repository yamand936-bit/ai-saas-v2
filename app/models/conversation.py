import uuid
import enum
from sqlalchemy import String, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.db.base import Base

class ConversationStatus(str, enum.Enum):
    active = "active"
    archived = "archived"
    closed = "closed"

class Conversation(Base):
    __tablename__ = "conversations"

    business_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("businesses.id"), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    conv_metadata: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False, name="metadata")
    status: Mapped[ConversationStatus] = mapped_column(Enum(ConversationStatus, name="conversation_status_enum", create_type=True), nullable=False, default=ConversationStatus.active)

    messages = relationship("Message", back_populates="conversation")
