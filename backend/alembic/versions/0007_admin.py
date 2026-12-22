"""create model_configs table

Revision ID: 0007_admin
Revises: 0006_feedback
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_admin"
down_revision: str | None = "0006_feedback"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "model_configs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("base_url", sa.String(length=500), server_default="", nullable=False),
        sa.Column("quota", sa.Integer(), nullable=True),
        sa.Column(
            "degrade_policy",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quota IS NULL OR quota >= 0", name="ck_model_configs_quota"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", name="uq_model_configs_provider"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO model_configs (provider, model_name, base_url, quota, degrade_policy, is_active)
            VALUES
            (
                'deepseek',
                'deepseek-chat',
                'https://api.deepseek.com',
                NULL,
                '{"on_error": "rule_fallback", "retries": 1, "temperature": 0.1}'::jsonb,
                true
            ),
            (
                'embedding',
                'BAAI/bge-m3',
                '',
                NULL,
                '{"on_error": "skip_rag"}'::jsonb,
                true
            ),
            (
                'asr',
                'small',
                '',
                NULL,
                '{"on_error": "text_fallback"}'::jsonb,
                true
            )
            """
        )
    )


def downgrade() -> None:
    op.drop_table("model_configs")
