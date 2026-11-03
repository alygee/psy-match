"""Add psychologist availability slots.

Revision ID: 0002_slots
Revises: 0001_initial_schema
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_slots"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "slots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("psychologist_id", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("format", sa.Enum("online", "offline", name="slotformat", native_enum=False), nullable=False),
        sa.Column("status", sa.Enum("available", "held", "confirmed", name="slotstatus", native_enum=False), nullable=False, server_default="available"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.ForeignKeyConstraint(["psychologist_id"], ["users.id"]),
    )
    op.create_index("ix_slots_psychologist_id", "slots", ["psychologist_id"])
    op.create_index("ix_slots_starts_at", "slots", ["starts_at"])


def downgrade() -> None:
    op.drop_index("ix_slots_starts_at", table_name="slots")
    op.drop_index("ix_slots_psychologist_id", table_name="slots")
    op.drop_table("slots")
