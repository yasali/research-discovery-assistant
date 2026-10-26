"""Durable root-resource reservations, including unresolved attempts."""

import sqlalchemy as sa
from alembic import op

revision = "0002_reservations"
down_revision = "0001_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reservations",
        sa.Column("task_id", sa.String(128), sa.ForeignKey("tasks.task_id"), primary_key=True),
        sa.Column("operation_id", sa.String(128), primary_key=True),
        sa.Column("record", sa.Text(), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("explicit_rollback_plan_required")
