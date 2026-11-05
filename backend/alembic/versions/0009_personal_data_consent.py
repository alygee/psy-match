"""Store the moment a client consented to personal data processing.

Revision ID: 0009_personal_data_consent
Revises: 0008_profile_media
Create Date: 2026-11-05
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_personal_data_consent"
down_revision: str | None = "0008_profile_media"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("booking_requests") as batch:
        batch.add_column(sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("booking_requests") as batch:
        batch.drop_column("consent_at")
