"""Add guest booking requests, client tokens and status history.

Revision ID: 0003_booking_requests
Revises: 0002_slots
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_booking_requests"
down_revision: str | None = "0002_slots"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("awaiting_psychologist", "awaiting_client", "confirmed", "declined", "expired", "cancelled")


def upgrade() -> None:
    op.create_table(
        "booking_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("psychologist_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("slot_id", sa.Integer(), sa.ForeignKey("slots.id"), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("client_name", sa.String(120), nullable=False),
        sa.Column("contact_type", sa.Enum("phone", "email", name="contacttype", native_enum=False), nullable=False),
        sa.Column("contact_value", sa.String(320), nullable=False),
        sa.Column("status", sa.Enum(*STATUSES, name="bookingstatus", native_enum=False), nullable=False),
        sa.Column("psychologist_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_booking_requests_psychologist_id", "booking_requests", ["psychologist_id"])
    op.create_index("ix_booking_requests_slot_id", "booking_requests", ["slot_id"])
    op.create_index("ix_booking_requests_status", "booking_requests", ["status"])
    op.create_table(
        "request_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("booking_requests.id"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_request_tokens_request_id", "request_tokens", ["request_id"])
    op.create_table(
        "booking_status_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("booking_requests.id"), nullable=False),
        sa.Column("from_status", sa.Enum(*STATUSES, name="bookingstatus", native_enum=False), nullable=True),
        sa.Column("to_status", sa.Enum(*STATUSES, name="bookingstatus", native_enum=False), nullable=False),
        sa.Column("actor", sa.Enum("client", "psychologist", "admin", "system", name="statusactor", native_enum=False), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_booking_status_history_request_id", "booking_status_history", ["request_id"])


def downgrade() -> None:
    op.drop_index("ix_booking_status_history_request_id", table_name="booking_status_history")
    op.drop_table("booking_status_history")
    op.drop_index("ix_request_tokens_request_id", table_name="request_tokens")
    op.drop_table("request_tokens")
    op.drop_index("ix_booking_requests_status", table_name="booking_requests")
    op.drop_index("ix_booking_requests_slot_id", table_name="booking_requests")
    op.drop_index("ix_booking_requests_psychologist_id", table_name="booking_requests")
    op.drop_table("booking_requests")
