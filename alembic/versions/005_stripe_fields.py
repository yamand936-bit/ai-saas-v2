"""stripe fields

Revision ID: 005
Revises: 004
Create Date: 2026-04-02 22:20:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '005'
down_revision = '004'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('businesses', sa.Column('stripe_customer_id', sa.String(), nullable=True))
    op.create_index(op.f('ix_businesses_stripe_customer_id'), 'businesses', ['stripe_customer_id'], unique=False)
    
    op.add_column('subscriptions', sa.Column('stripe_subscription_id', sa.String(), nullable=True))
    op.create_index(op.f('ix_subscriptions_stripe_subscription_id'), 'subscriptions', ['stripe_subscription_id'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_subscriptions_stripe_subscription_id'), table_name='subscriptions')
    op.drop_column('subscriptions', 'stripe_subscription_id')
    
    op.drop_index(op.f('ix_businesses_stripe_customer_id'), table_name='businesses')
    op.drop_column('businesses', 'stripe_customer_id')
