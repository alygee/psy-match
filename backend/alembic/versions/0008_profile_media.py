"""Add photo and video to psychologist profiles.

Revision ID: 0008_profile_media
Revises: 0007_notification_delivery
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_profile_media"
down_revision: str | None = "0007_notification_delivery"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("psychologist_profiles") as batch:
        batch.add_column(sa.Column("photo_path", sa.String(200), nullable=True))
        batch.add_column(sa.Column("video_url", sa.String(500), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("psychologist_profiles") as batch:
        batch.drop_column("video_url")
        batch.drop_column("photo_path")
