"""Add AI Chat conversations, messages, and attachments tables.

Revision ID: 0003_chat_and_voice
Revises: 0002_users_and_outputs
Create Date: 2026-12-08
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_chat_and_voice"
down_revision: Union[str, Sequence[str], None] = "0002_users_and_outputs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("conversations"):
        op.create_table(
            "conversations",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "user_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("title", sa.String(length=256), nullable=False),
            sa.Column("is_title_custom", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
        op.create_index("ix_conversations_updated_at", "conversations", ["updated_at"])

    if not insp.has_table("chat_messages"):
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "conversation_id",
                sa.String(length=64),
                sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("role", sa.String(length=16), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("mode", sa.String(length=24), nullable=False),
            sa.Column("attachment_ids", sa.JSON(), nullable=False),
            sa.Column("audio_url", sa.String(length=512), nullable=True),
            sa.Column("transcript", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_chat_messages_conversation_id", "chat_messages", ["conversation_id"])

    if not insp.has_table("conversation_attachments"):
        op.create_table(
            "conversation_attachments",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "conversation_id",
                sa.String(length=64),
                sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                sa.String(length=64),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "document_id",
                sa.String(length=64),
                sa.ForeignKey("documents.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("filename", sa.String(length=512), nullable=False),
            sa.Column("file_type", sa.String(length=16), nullable=False),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False),
            sa.Column("storage_path", sa.String(length=1024), nullable=False),
            sa.Column("pages_or_slides", sa.Integer(), nullable=False),
            sa.Column("unit_label", sa.String(length=32), nullable=False),
            sa.Column("word_count", sa.Integer(), nullable=False),
            sa.Column("extracted_text", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_conversation_attachments_conversation_id",
            "conversation_attachments",
            ["conversation_id"],
        )
        op.create_index(
            "ix_conversation_attachments_user_id",
            "conversation_attachments",
            ["user_id"],
        )


def downgrade() -> None:
    op.drop_index("ix_conversation_attachments_user_id", table_name="conversation_attachments")
    op.drop_index("ix_conversation_attachments_conversation_id", table_name="conversation_attachments")
    op.drop_table("conversation_attachments")
    op.drop_index("ix_chat_messages_conversation_id", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_conversations_updated_at", table_name="conversations")
    op.drop_index("ix_conversations_user_id", table_name="conversations")
    op.drop_table("conversations")
