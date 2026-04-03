"""chat_models

Revision ID: 002
Revises: 001
Create Date: 2026-04-02 12:25:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("""
        CREATE TABLE conversations (
            id          UUID                     NOT NULL PRIMARY KEY,
            business_id UUID                     NOT NULL REFERENCES businesses(id),
            user_id     UUID                     NOT NULL REFERENCES users(id),
            title       VARCHAR                  NOT NULL,
            metadata    JSONB                    NOT NULL,
            status      VARCHAR                  NOT NULL,
            created_at  TIMESTAMPTZ              NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ              NOT NULL DEFAULT now()
        )
    """))
    op.execute(sa.text(
        "CREATE INDEX ix_conversations_business_id ON conversations (business_id)"
    ))

    op.execute(sa.text(
        "CREATE TYPE message_role_enum AS ENUM ('user', 'assistant', 'system')"
    ))

    op.execute(sa.text("""
        CREATE TABLE messages (
            id              UUID                NOT NULL PRIMARY KEY,
            conversation_id UUID                NOT NULL REFERENCES conversations(id),
            role            message_role_enum   NOT NULL,
            content         TEXT                NOT NULL,
            tokens_used     INTEGER,
            provider        VARCHAR,
            latency_ms      INTEGER,
            created_at      TIMESTAMPTZ         NOT NULL DEFAULT now(),
            updated_at      TIMESTAMPTZ         NOT NULL DEFAULT now()
        )
    """))
    op.execute(sa.text(
        "CREATE INDEX ix_messages_conversation_id ON messages (conversation_id)"
    ))


def downgrade() -> None:
    op.execute(sa.text("DROP INDEX ix_messages_conversation_id"))
    op.execute(sa.text("DROP TABLE messages"))
    op.execute(sa.text("DROP TYPE message_role_enum"))
    op.execute(sa.text("DROP INDEX ix_conversations_business_id"))
    op.execute(sa.text("DROP TABLE conversations"))
