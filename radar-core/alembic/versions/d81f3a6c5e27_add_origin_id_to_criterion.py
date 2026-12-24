"""add origin_id to criterion

Revision ID: d81f3a6c5e27
Revises: b5e2c7d41a90
Create Date: 2026-12-24 15:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "d81f3a6c5e27"
down_revision = "b5e2c7d41a90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # No backfill: every existing criterion belongs to the first version, so it is its own origin.
    with op.batch_alter_table("criterion", schema=None) as batch_op:
        batch_op.add_column(sa.Column("origin_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_criterion_origin_id_criterion", "criterion", ["origin_id"], ["id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("criterion", schema=None) as batch_op:
        batch_op.drop_constraint("fk_criterion_origin_id_criterion", type_="foreignkey")
        batch_op.drop_column("origin_id")
