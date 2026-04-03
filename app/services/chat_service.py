import logging
import uuid
from typing import AsyncGenerator, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.business import Business
from app.models.conversation import Conversation, ConversationStatus
from app.models.message import Message, MessageRole
from app.services.ai.provider_router import ProviderRouter

logger = logging.getLogger(__name__)
provider_router = ProviderRouter()


class ConversationNotFoundError(Exception):
    pass


class BusinessNotFoundError(Exception):
    pass


class UnauthorizedError(Exception):
    pass


class ChatService:
    @staticmethod
    async def verify_ownership(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        conv_query = select(Conversation).where(Conversation.id == conversation_id)
        result = await db.execute(conv_query)
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise ConversationNotFoundError("Conversation not found")
        if str(conversation.user_id) != str(user_id):
            raise UnauthorizedError("Not authorized")

    @staticmethod
    async def create_conversation(
        db: AsyncSession,
        business_id: uuid.UUID,
        user_id: uuid.UUID,
        title: str,
        metadata: dict,
    ) -> Conversation:
        conversation = Conversation(
            business_id=business_id,
            user_id=user_id,
            title=title,
            conv_metadata=metadata,
            status=ConversationStatus.active,
        )
        db.add(conversation)
        await db.commit()
        await db.refresh(conversation)
        return conversation

    @staticmethod
    async def get_messages(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        cursor: Optional[uuid.UUID] = None,
        limit: int = 50,
    ) -> List[Message]:
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
        )

        if cursor:
            cursor_msg_query = select(Message).where(Message.id == cursor)
            result = await db.execute(cursor_msg_query)
            cursor_msg = result.scalar_one_or_none()
            if cursor_msg:
                query = query.where(Message.created_at < cursor_msg.created_at)

        query = query.limit(limit)
        result = await db.execute(query)
        messages = result.scalars().all()
        return list(reversed(messages))

    @staticmethod
    async def trim_history(
        messages_formatted: List[dict], max_tokens: int = 4000
    ) -> List[dict]:
        total_tokens = sum(
            len(m.get("content", "")) // 4 for m in messages_formatted
        )
        while total_tokens > max_tokens and len(messages_formatted) > 1:
            if messages_formatted[0].get("role") != "system":
                removed = messages_formatted.pop(0)
                total_tokens -= len(removed.get("content", "")) // 4
            else:
                if len(messages_formatted) > 1:
                    removed = messages_formatted.pop(1)
                    total_tokens -= len(removed.get("content", "")) // 4
                else:
                    break
        return messages_formatted

    @staticmethod
    async def send_message(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        content: str,
    ) -> dict:
        # Lazy import to avoid circular dependency at module load
        from app.worker.tasks.ai_tasks import process_ai_request

        conv_query = select(Conversation).where(Conversation.id == conversation_id)
        result = await db.execute(conv_query)
        conversation = result.scalar_one_or_none()

        if not conversation:
            raise ConversationNotFoundError("Conversation not found")

        bus_query = select(Business).where(Business.id == conversation.business_id)
        bus_result = await db.execute(bus_query)
        business = bus_result.scalar_one_or_none()

        if not business:
            raise BusinessNotFoundError("Business not found")

        # Persist user message first
        user_message = Message(
            conversation_id=conversation_id,
            role=MessageRole.user,
            content=content,
        )
        db.add(user_message)
        try:
            await db.commit()
            await db.refresh(user_message)
        except Exception:
            await db.rollback()
            logger.error("Failed to persist user message", exc_info=True)
            raise RuntimeError("Failed to persist message")

        # Dispatch to Celery — if broker is down, mark the message so it is
        # not silently orphaned without an assistant response
        try:
            task = process_ai_request.delay(
                str(conversation_id), str(user_message.id)
            )
            return {"task_id": task.id, "status": "processing"}
        except Exception:
            logger.error(
                "Failed to dispatch AI task — broker unavailable", exc_info=True
            )
            # Update the already-committed message to signal failure
            user_message.content = f"[DISPATCH_FAILED] {user_message.content}"
            try:
                await db.commit()
            except Exception:
                await db.rollback()
            raise RuntimeError(
                "AI processing service unavailable. Please try again."
            )

    @staticmethod
    async def stream_message(
        db: AsyncSession,
        conversation_id: uuid.UUID,
        content: str,
    ) -> AsyncGenerator[str, None]:
        try:
            conv_query = select(Conversation).where(
                Conversation.id == conversation_id
            )
            result = await db.execute(conv_query)
            conversation = result.scalar_one_or_none()

            if not conversation:
                yield "data: Error: Conversation not found\n\n"
                yield "data: [DONE]\n\n"
                return

            bus_query = select(Business).where(
                Business.id == conversation.business_id
            )
            bus_result = await db.execute(bus_query)
            business = bus_result.scalar_one_or_none()

            if not business:
                yield "data: Error: Business not found\n\n"
                yield "data: [DONE]\n\n"
                return

            settings = dict(business.settings)
            messages = await ChatService.get_messages(db, conversation_id, limit=20)
            system_prompt = settings.get("system_prompt", "You are a helpful assistant.")
            products = settings.get("products", [])
            if products:
                product_lines = "\n".join(
                    f"- {p['name']} (SKU: {p['sku']}, Price: ${p['price']:.2f}): {p.get('description','')}"
                    for p in products
                )
                system_prompt = f"{system_prompt}\n\nProduct Catalog:\n{product_lines}"
            messages_formatted = [{"role": "system", "content": system_prompt}]

            for msg in messages:
                messages_formatted.append(
                    {"role": msg.role.value, "content": msg.content}
                )

            messages_formatted = await ChatService.trim_history(messages_formatted)

            user_message = Message(
                conversation_id=conversation_id,
                role=MessageRole.user,
                content=content,
            )
            db.add(user_message)
            await db.flush()

            full_content = ""
            async for chunk in provider_router.stream(messages_formatted, settings):
                full_content += chunk
                yield f"data: {chunk}\n\n"

            provider_name = settings.get("primary_provider", "openai")
            assistant_message = Message(
                conversation_id=conversation_id,
                role=MessageRole.assistant,
                content=full_content,
                provider=provider_name,
            )
            db.add(assistant_message)
            await db.commit()
            yield "data: [DONE]\n\n"

        except Exception:
            await db.rollback()
            logger.error("Error in stream_message", exc_info=True)
            yield "data: Error: Internal server error\n\n"
            yield "data: [DONE]\n\n"
