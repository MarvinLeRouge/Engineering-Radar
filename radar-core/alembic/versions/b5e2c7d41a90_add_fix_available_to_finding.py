"""add fix_available to finding

Revision ID: b5e2c7d41a90
Revises: 43c9409b28bd
Create Date: 2026-12-16 10:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "b5e2c7d41a90"
down_revision = "43c9409b28bd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # No server default: existing rows stay NULL, meaning "fix status unknown".
    with op.batch_alter_table("finding", schema=None) as batch_op:
        batch_op.add_column(sa.Column("fix_available", sa.Boolean(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("finding", schema=None) as batch_op:
        batch_op.drop_column("fix_available")
