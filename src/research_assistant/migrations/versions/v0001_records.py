"""Initial corpus, passage and task journal schema."""

import sqlalchemy as sa
from alembic import op

revision = "0001_records"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "corpora",
        sa.Column("corpus_id", sa.String(128), primary_key=True),
        sa.Column("record", sa.Text(), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
    )
    op.create_table(
        "passages",
        sa.Column(
            "corpus_id", sa.String(128), sa.ForeignKey("corpora.corpus_id"), primary_key=True
        ),
        sa.Column("passage_id", sa.String(128), primary_key=True),
        sa.Column("record", sa.Text(), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
    )
    op.create_table(
        "tasks",
        sa.Column("task_id", sa.String(128), primary_key=True),
        sa.Column("owner_id", sa.String(128), nullable=False),
        sa.Column("corpus_id", sa.String(128), sa.ForeignKey("corpora.corpus_id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),
        sa.Column("record_hash", sa.String(64), nullable=False),
    )
    op.create_table(
        "task_events",
        sa.Column("event_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("task_id", sa.String(128), sa.ForeignKey("tasks.task_id"), nullable=False),
        sa.Column("kind", sa.String(64), nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("explicit_rollback_plan_required")
