import uuid
from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.models.conversation import Conversation
from app.models.user import User
from app.services.auth_service import get_current_user

async def get_user_conversation(id: uuid.UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)) -> Conversation:
    try:
        query = select(Conversation).where(Conversation.id == id)
        result = await db.execute(query)
        conversation = result.scalar_one_or_none()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
            
        if str(conversation.user_id) != str(current_user.id):
            raise HTTPException(status_code=403, detail="Not authorized")
            
        return conversation
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal server error")
