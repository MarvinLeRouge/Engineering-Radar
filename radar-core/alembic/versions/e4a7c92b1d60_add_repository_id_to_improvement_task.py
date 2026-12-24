"""add repository_id to improvement_task

Revision ID: e4a7c92b1d60
Revises: d81f3a6c5e27
Create Date: 2026-12-24 16:20:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "e4a7c92b1d60"
down_revision = "d81f3a6c5e27"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("improvement_task", schema=None) as batch_op:
        batch_op.add_column(sa.Column("repository_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_improvement_task_repository_id_repository", "repository", ["repository_id"], ["id"]
        )
        batch_op.drop_index(batch_op.f("ix_improvement_task_group_key"))
        batch_op.create_index(
            batch_op.f("ix_improvement_task_group_key"), ["group_key"], unique=False
        )
        batch_op.create_unique_constraint(
            "uq_improvement_task_repository_group_key", ["repository_id", "group_key"]
        )
    # A task belongs to the repository of its linked findings. One left without any finding
    # keeps NULL: nothing tells which repository it came from.
    op.execute(
        """
        WITH owner AS (
            SELECT link.improvement_task_id AS task_id, MIN(audit.repository_id) AS repository_id
            FROM finding_improvement_task_link AS link
            JOIN finding ON finding.id = link.finding_id
            JOIN scoring_run ON scoring_run.id = finding.scoring_run_id
            JOIN audit ON audit.id = scoring_run.audit_id
            GROUP BY link.improvement_task_id
        )
        UPDATE improvement_task
        SET repository_id = (SELECT repository_id FROM owner WHERE task_id = improvement_task.id)
        """
    )


def downgrade() -> None:
    # Fails on the unique index, on purpose, once two repositories hold the same group key:
    # merging their tasks would lose a roadmap status.
    with op.batch_alter_table("improvement_task", schema=None) as batch_op:
        batch_op.drop_constraint("uq_improvement_task_repository_group_key", type_="unique")
        batch_op.drop_index(batch_op.f("ix_improvement_task_group_key"))
        batch_op.create_index(
            batch_op.f("ix_improvement_task_group_key"), ["group_key"], unique=True
        )
        batch_op.drop_constraint("fk_improvement_task_repository_id_repository", type_="foreignkey")
        batch_op.drop_column("repository_id")
