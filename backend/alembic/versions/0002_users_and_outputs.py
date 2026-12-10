"""Add users table, user_id ownership, accessibility recommendations, and output directory tracking.

Revision ID: 0002_users_and_outputs
Revises: 0001_initial_schema
Create Date: 2026-12-07
"""

from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_users_and_outputs"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("email", sa.String(length=256), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    now = datetime.now(timezone.utc)
    op.execute(
        sa.table(
            "users",
            sa.column("id", sa.String),
            sa.column("display_name", sa.String),
            sa.column("email", sa.String),
            sa.column("role", sa.String),
            sa.column("created_at", sa.DateTime(timezone=True)),
        )
        .insert()
        .values(
            id="default-university-user",
            display_name="University Educator",
            email=None,
            role="educator",
            created_at=now,
        )
    )

    op.add_column(
        "user_sessions",
        sa.Column(
            "user_id",
            sa.String(length=64),
            nullable=False,
            server_default="default-university-user",
        ),
    )
    op.create_foreign_key(
        "fk_user_sessions_user_id",
        "user_sessions",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    op.add_column(
        "documents",
        sa.Column(
            "user_id",
            sa.String(length=64),
            nullable=False,
            server_default="default-university-user",
        ),
    )
    op.create_foreign_key(
        "fk_documents_user_id",
        "documents",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_documents_user_id", "documents", ["user_id"])

    op.add_column(
        "processing_jobs",
        sa.Column(
            "user_id",
            sa.String(length=64),
            nullable=False,
            server_default="default-university-user",
        ),
    )
    op.create_foreign_key(
        "fk_processing_jobs_user_id",
        "processing_jobs",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_processing_jobs_user_id", "processing_jobs", ["user_id"])

    op.add_column(
        "generated_results",
        sa.Column("accessibility_recommendations", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "generated_results",
        sa.Column("output_dir", sa.String(length=1024), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("generated_results", "output_dir")
    op.drop_column("generated_results", "accessibility_recommendations")

    op.drop_index("ix_processing_jobs_user_id", table_name="processing_jobs")
    op.drop_constraint("fk_processing_jobs_user_id", "processing_jobs", type_="foreignkey")
    op.drop_column("processing_jobs", "user_id")

    op.drop_index("ix_documents_user_id", table_name="documents")
    op.drop_constraint("fk_documents_user_id", "documents", type_="foreignkey")
    op.drop_column("documents", "user_id")

    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_constraint("fk_user_sessions_user_id", "user_sessions", type_="foreignkey")
    op.drop_column("user_sessions", "user_id")

    op.drop_table("users")
