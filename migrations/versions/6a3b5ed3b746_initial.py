"""initial"""

import sqlalchemy as sa
from alembic import op

revision = "6a3b5ed3b746"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_keys",
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("project", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("digest"),
    )
    op.create_table(
        "runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project", sa.String(length=80), nullable=False),
        sa.Column("build_id", sa.String(length=128), nullable=False),
        sa.Column("branch", sa.String(length=150), nullable=False),
        sa.Column("commit_sha", sa.String(length=64), nullable=False),
        sa.Column("environment", sa.String(length=60), nullable=False),
        sa.Column("build_url", sa.String(length=2048), nullable=False),
        sa.Column("labels", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("week", sa.Date(), nullable=False),
        sa.Column("duration", sa.Float(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Integer(), nullable=False),
        sa.Column("failed", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project", "build_id", name="uq_build"),
    )
    with op.batch_alter_table("runs", schema=None) as batch_op:
        batch_op.create_index("ix_runs_day", ["day"], unique=False)
        batch_op.create_index("ix_runs_order", ["started_at", "id"], unique=False)
        batch_op.create_index("ix_runs_project_day", ["project", "day"], unique=False)
        batch_op.create_index(
            "ix_runs_stream", ["project", "branch", "environment", "started_at", "id"], unique=False
        )

    op.create_table(
        "results",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("suite", sa.String(length=200), nullable=False),
        sa.Column("classname", sa.String(length=250), nullable=False),
        sa.Column("name", sa.String(length=400), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("duration", sa.Float(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("exception_type", sa.String(length=250), nullable=False),
        sa.Column("stack_trace", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id", "position"),
    )
    with op.batch_alter_table("results", schema=None) as batch_op:
        batch_op.create_index("ix_results_status", ["run_id", "status", "position"], unique=False)

    op.create_table(
        "run_categories",
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id", "category"),
    )


def downgrade() -> None:
    op.drop_table("run_categories")
    with op.batch_alter_table("results", schema=None) as batch_op:
        batch_op.drop_index("ix_results_status")

    op.drop_table("results")
    with op.batch_alter_table("runs", schema=None) as batch_op:
        batch_op.drop_index("ix_runs_stream")
        batch_op.drop_index("ix_runs_project_day")
        batch_op.drop_index("ix_runs_order")
        batch_op.drop_index("ix_runs_day")

    op.drop_table("runs")
    op.drop_table("api_keys")
