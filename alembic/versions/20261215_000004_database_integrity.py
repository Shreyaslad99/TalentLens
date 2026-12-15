"""Normalize historical application quality values.

Revision ID: 20261215_000004
Revises: 20261201_000003
"""

from alembic import op
import sqlalchemy as sa

revision = "20261215_000004"
down_revision = "20261201_000003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(sa.text("""
        UPDATE applications
        SET text_quality = CASE
            WHEN LOWER(TRIM(text_quality))
                 IN ('1', 'true', 't') THEN 'high'
            WHEN LOWER(TRIM(text_quality))
                 IN ('0', 'false', 'f') THEN 'low'
            ELSE text_quality
        END
    """))


def downgrade():
    # Data normalization is intentionally not reversed.
    # The preceding revision also supports quality labels.
    pass
