"""Track client deadline and proposed alternative time on booking requests.

Revision ID: 0004_booking_responses
Revises: 0003_booking_requests
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_booking_responses"
down_revision: str | None = "0003_booking_requests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("booking_requests") as batch:
        batch.add_column(sa.Column("client_deadline_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(
            sa.Column("alternative_proposed", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    with op.batch_alter_table("booking_requests") as batch:
        batch.drop_column("alternative_proposed")
        batch.drop_column("client_deadline_at")
