"""enum conversion

Revision ID: 004
Revises: 003
Create Date: 2026-04-02 18:25:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM

# revision identifiers, used by Alembic.
revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None

def upgrade() -> None:
    # conversation status
    conversation_status_enum = ENUM('active', 'archived', 'closed', name='conversation_status_enum')
    conversation_status_enum.create(op.get_bind(), checkfirst=True)
    op.execute("ALTER TABLE conversations ALTER COLUMN status TYPE conversation_status_enum USING status::text::conversation_status_enum")

    # subscription plan
    subscription_plan_enum = ENUM('free', 'pro', 'enterprise', name='subscription_plan_enum')
    subscription_plan_enum.create(op.get_bind(), checkfirst=True)
    op.execute("ALTER TABLE subscriptions ALTER COLUMN plan TYPE subscription_plan_enum USING plan::text::subscription_plan_enum")

    # subscription status
    subscription_status_enum = ENUM('active', 'canceled', 'expired', name='subscription_status_enum')
    subscription_status_enum.create(op.get_bind(), checkfirst=True)
    op.execute("ALTER TABLE subscriptions ALTER COLUMN status TYPE subscription_status_enum USING status::text::subscription_status_enum")

    # business plan
    business_plan_enum = ENUM('free', 'pro', 'enterprise', name='business_plan_enum')
    business_plan_enum.create(op.get_bind(), checkfirst=True)
    op.execute("ALTER TABLE businesses ALTER COLUMN plan TYPE business_plan_enum USING plan::text::business_plan_enum")

    # user role
    user_role_enum = ENUM('admin', 'user', name='user_role_enum')
    user_role_enum.create(op.get_bind(), checkfirst=True)
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE user_role_enum USING role::text::user_role_enum")


def downgrade() -> None:
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE varchar USING role::text")
    op.execute("DROP TYPE user_role_enum")

    op.execute("ALTER TABLE businesses ALTER COLUMN plan TYPE varchar USING plan::text")
    op.execute("DROP TYPE business_plan_enum")

    op.execute("ALTER TABLE subscriptions ALTER COLUMN status TYPE varchar USING status::text")
    op.execute("DROP TYPE subscription_status_enum")

    op.execute("ALTER TABLE subscriptions ALTER COLUMN plan TYPE varchar USING plan::text")
    op.execute("DROP TYPE subscription_plan_enum")

    op.execute("ALTER TABLE conversations ALTER COLUMN status TYPE varchar USING status::text")
    op.execute("DROP TYPE conversation_status_enum")
