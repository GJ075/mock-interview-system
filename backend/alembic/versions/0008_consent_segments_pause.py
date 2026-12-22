"""consent audit, asr segments, offline pause timing

Revision ID: 0008_consent_pause
Revises: 0007_admin
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_consent_pause"
down_revision: str | None = "0007_admin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 录音授权落库 + ASR 分段结果
    op.add_column(
        "interview_turns",
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "interview_turns",
        sa.Column("consent_version", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "interview_turns",
        sa.Column(
            "asr_segments",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    # 断点续面离线暂停计时
    op.add_column(
        "interview_sessions",
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "interview_sessions",
        sa.Column(
            "paused_seconds",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    # 存量会话以 updated_at 作为最近活动时间的近似回填
    op.execute(
        sa.text(
            "UPDATE interview_sessions SET last_active_at = updated_at "
            "WHERE last_active_at IS NULL"
        )
    )


def downgrade() -> None:
    op.drop_column("interview_sessions", "paused_seconds")
    op.drop_column("interview_sessions", "last_active_at")
    op.drop_column("interview_turns", "asr_segments")
    op.drop_column("interview_turns", "consent_version")
    op.drop_column("interview_turns", "consent_at")
