"""Track Telegram delivery attempts for admin notifications.

Revision ID: 0007_notification_delivery
Revises: 0006_cancel_reschedule
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_notification_delivery"
down_revision: str | None = "0006_cancel_reschedule"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("admin_notifications") as batch:
        batch.add_column(sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("last_error", sa.String(300), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("admin_notifications") as batch:
        batch.drop_column("last_error")
        batch.drop_column("last_attempt_at")
        batch.drop_column("attempts")
