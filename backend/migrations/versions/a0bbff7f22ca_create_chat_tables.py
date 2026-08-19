"""create chat tables

Revision ID: a0bbff7f22ca
Revises: f1b4b7760893
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a0bbff7f22ca"
down_revision: Union[str, Sequence[str], None] = "f1b4b7760893"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CHAT_MESSAGE_ROLE = sa.Enum(
    "user",
    "assistant",
    name="chatmessagerole",
)


def upgrade() -> None:
    bind = op.get_bind()

    # Create PostgreSQL enum exactly once.
    CHAT_MESSAGE_ROLE.create(
        bind,
        checkfirst=True,
    )

    op.create_table(
        "conversations",
        sa.Column(
            "id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "knowledge_base_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "title",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_base_id"],
            ["knowledge_bases.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_conversations_tenant_id",
        "conversations",
        ["tenant_id"],
        unique=False,
    )

    op.create_index(
        "ix_conversations_knowledge_base_id",
        "conversations",
        ["knowledge_base_id"],
        unique=False,
    )

    op.create_index(
        "ix_conversations_user_id",
        "conversations",
        ["user_id"],
        unique=False,
    )

    op.create_index(
        "ix_conversations_tenant_user",
        "conversations",
        ["tenant_id", "user_id"],
        unique=False,
    )

    op.create_index(
        "ix_conversations_tenant_knowledge_base",
        "conversations",
        [
            "tenant_id",
            "knowledge_base_id",
        ],
        unique=False,
    )

    op.create_table(
        "chat_messages",
        sa.Column(
            "id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "role",
            CHAT_MESSAGE_ROLE,
            nullable=False,
        ),
        sa.Column(
            "content",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_chat_messages_conversation_id",
        "chat_messages",
        ["conversation_id"],
        unique=False,
    )

    op.create_index(
        "ix_chat_messages_conversation_created_at",
        "chat_messages",
        [
            "conversation_id",
            "created_at",
        ],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_chat_messages_conversation_created_at",
        table_name="chat_messages",
    )

    op.drop_index(
        "ix_chat_messages_conversation_id",
        table_name="chat_messages",
    )

    op.drop_table("chat_messages")

    op.drop_index(
        "ix_conversations_tenant_knowledge_base",
        table_name="conversations",
    )

    op.drop_index(
        "ix_conversations_tenant_user",
        table_name="conversations",
    )

    op.drop_index(
        "ix_conversations_user_id",
        table_name="conversations",
    )

    op.drop_index(
        "ix_conversations_knowledge_base_id",
        table_name="conversations",
    )

    op.drop_index(
        "ix_conversations_tenant_id",
        table_name="conversations",
    )

    op.drop_table("conversations")

    CHAT_MESSAGE_ROLE.drop(
        op.get_bind(),
        checkfirst=True,
    )