import asyncio
import logging
import uuid

from sqlalchemy import select

from app.db.session import async_session_maker
from app.models.business import Business
from app.models.conversation import Conversation
from app.models.message import Message, MessageRole
from app.services.ai.provider_router import ProviderRouter
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)
provider_router = ProviderRouter()


async def _run_ai_pipeline(conversation_id: str, message_id: str):
    from app.services.chat_service import ChatService

    async with async_session_maker() as db:
        conv_query = select(Conversation).where(
            Conversation.id == uuid.UUID(conversation_id)
        )
        result = await db.execute(conv_query)
        conversation = result.scalar_one_or_none()

        if not conversation:
            logger.error("Conversation %s not found", conversation_id)
            return

        bus_query = select(Business).where(Business.id == conversation.business_id)
        bus_result = await db.execute(bus_query)
        business = bus_result.scalar_one_or_none()

        if not business:
            logger.error("Business not found for conversation %s", conversation_id)
            return

        settings = dict(business.settings)
        messages = await ChatService.get_messages(db, conversation.id, limit=20)

        system_prompt = settings.get("system_prompt", "You are a helpful assistant.")
        # Include products in system prompt when present
        products = settings.get("products", [])
        if products:
            product_lines = "\n".join(
                f"- {p['name']} (SKU: {p['sku']}, Price: ${p['price']:.2f}): {p.get('description', '')}"
                for p in products
            )
            system_prompt = f"{system_prompt}\n\nProduct Catalog:\n{product_lines}"

        messages_formatted = [{"role": "system", "content": system_prompt}]
        for msg in messages:
            messages_formatted.append({"role": msg.role.value, "content": msg.content})

        messages_formatted = await ChatService.trim_history(messages_formatted)

        try:
            ai_response = await provider_router.complete(messages_formatted, settings)
            provider_name = settings.get("primary_provider", "openai")

            assistant_message = Message(
                conversation_id=conversation.id,
                role=MessageRole.assistant,
                content=ai_response.content,
                tokens_used=ai_response.tokens_used,
                latency_ms=ai_response.latency_ms,
                provider=provider_name,
            )
            db.add(assistant_message)
            await db.commit()
            await db.refresh(assistant_message)

            return {
                "message_id": str(assistant_message.id),
                "content": ai_response.content,
                "tokens_used": ai_response.tokens_used,
            }
        except Exception as e:
            await db.rollback()
            raise e


@celery_app.task(bind=True, max_retries=3)
def process_ai_request(self, conversation_id: str, message_id: str):
    try:
        logger.info(
            "Processing AI request for Conv: %s, Msg: %s", conversation_id, message_id
        )
        result = asyncio.run(_run_ai_pipeline(conversation_id, message_id))
        return result
    except Exception as exc:
        logger.error("AI task failed", exc_info=True)
        try:
            self.retry(exc=exc, countdown=30)
        except self.MaxRetriesExceededError:
            logger.error("Dead-lettering AI request Conv: %s", conversation_id)
            raise
