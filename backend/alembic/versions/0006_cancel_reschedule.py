"""Rescheduling fields and admin notification outbox.

Revision ID: 0006_cancel_reschedule
Revises: 0005_meeting_url
Create Date: 2026-11-03

Статус `reschedule_requested` добавляется без изменения схемы: enum хранится
строкой (native_enum=False) без CHECK-ограничения, длина поля достаточна.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_cancel_reschedule"
down_revision: str | None = "0005_meeting_url"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("booking_requests") as batch:
        batch.add_column(sa.Column("pending_slot_id", sa.Integer(), nullable=True))
        batch.add_column(
            sa.Column(
                "reschedule_initiator",
                sa.Enum("client", "psychologist", "admin", "system", name="statusactor", native_enum=False),
                nullable=True,
            )
        )
        batch.add_column(sa.Column("reschedule_deadline_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key("fk_booking_requests_pending_slot_id", "slots", ["pending_slot_id"], ["id"])
    op.create_table(
        "admin_notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("booking_requests.id"), nullable=False),
        sa.Column("event", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_admin_notifications_request_id", "admin_notifications", ["request_id"])
    op.create_index("ix_admin_notifications_sent_at", "admin_notifications", ["sent_at"])


def downgrade() -> None:
    op.drop_index("ix_admin_notifications_sent_at", table_name="admin_notifications")
    op.drop_index("ix_admin_notifications_request_id", table_name="admin_notifications")
    op.drop_table("admin_notifications")
    with op.batch_alter_table("booking_requests") as batch:
        batch.drop_constraint("fk_booking_requests_pending_slot_id", type_="foreignkey")
        batch.drop_column("reschedule_deadline_at")
        batch.drop_column("reschedule_initiator")
        batch.drop_column("pending_slot_id")
