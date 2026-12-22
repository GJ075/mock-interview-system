"""voice answer support on interview turns

Revision ID: 0004_voice
Revises: 0003_interview
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_voice"
down_revision: str | None = "0003_interview"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "interview_turns",
        sa.Column("audio_mime_type", sa.String(length=100), nullable=True),
    )
    op.drop_constraint("ck_interview_turns_status", "interview_turns", type_="check")
    op.create_check_constraint(
        "ck_interview_turns_status",
        "interview_turns",
        "status IN ('asking', 'answered', 'scored', 'transcribed')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_interview_turns_status", "interview_turns", type_="check")
    op.execute("UPDATE interview_turns SET status = 'asking' WHERE status = 'transcribed'")
    op.create_check_constraint(
        "ck_interview_turns_status",
        "interview_turns",
        "status IN ('asking', 'answered', 'scored')",
    )
    op.drop_column("interview_turns", "audio_mime_type")
