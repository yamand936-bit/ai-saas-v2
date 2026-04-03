"""hardening indexes

Revision ID: 003
Revises: 002
Create Date: 2026-04-02 18:20:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Adding requested indexes for hardening DB schema
    
    # messages.created_at
    op.create_index(op.f('ix_messages_created_at'), 'messages', ['created_at'], unique=False)
    
    # conversations.user_id
    # Note: If it already existed from models without explicit migration previously, 
    # we apply IF NOT EXISTS mechanism or just assume it is safe to create
    op.execute("CREATE INDEX IF NOT EXISTS ix_conversations_user_id ON conversations (user_id)")
    
    # users.business_id
    op.execute("CREATE INDEX IF NOT EXISTS ix_users_business_id ON users (business_id)")
    
    # subscriptions.business_id
    op.execute("CREATE INDEX IF NOT EXISTS ix_subscriptions_business_id ON subscriptions (business_id)")


def downgrade() -> None:
    op.drop_index(op.f('ix_subscriptions_business_id'), table_name='subscriptions', if_exists=True)
    op.drop_index(op.f('ix_users_business_id'), table_name='users', if_exists=True)
    op.drop_index(op.f('ix_conversations_user_id'), table_name='conversations', if_exists=True)
    op.drop_index(op.f('ix_messages_created_at'), table_name='messages', if_exists=True)
