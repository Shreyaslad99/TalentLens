"""Stage 2 to 4 schema alignment and new tables

Revision ID: 20261201_000002
Revises: 20261122_000001
Create Date: 2026-12-01 13:12:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "20261201_000002"
down_revision = "20261122_000001"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            )
        )

    with op.batch_alter_table("jobs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("application_versions") as batch_op:
        batch_op.add_column(sa.Column("original_filename", sa.String(), nullable=True))
        batch_op.alter_column("uploaded_at", new_column_name="created_at")

    with op.batch_alter_table("status_histories") as batch_op:
        batch_op.add_column(sa.Column("changed_by_user_id", sa.Integer(), nullable=True))

    with op.batch_alter_table("analysis_results") as batch_op:
        batch_op.alter_column("overall_score", type_=sa.Float(), existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("semantic_score", type_=sa.Float(), existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("skill_coverage", type_=sa.Float(), existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("must_have_coverage", type_=sa.Float(), existing_type=sa.Integer(), nullable=True)
        batch_op.add_column(sa.Column("queued_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_unique_constraint("uq_analysis_application", ["application_id"])

    op.create_table(
        "self_check_logs",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_role", sa.String(), nullable=True),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("target_type", sa.String(), nullable=True),
        sa.Column("target_id", sa.String(), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(), primary_key=True, nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )


def downgrade():
    op.drop_table("app_settings")
    op.drop_table("audit_logs")
    op.drop_table("self_check_logs")

    with op.batch_alter_table("analysis_results") as batch_op:
        batch_op.drop_constraint("uq_analysis_application", type_="unique")
        batch_op.drop_column("completed_at")
        batch_op.drop_column("started_at")
        batch_op.drop_column("queued_at")
        batch_op.alter_column("must_have_coverage", type_=sa.Integer(), existing_type=sa.Float(), nullable=True)
        batch_op.alter_column("skill_coverage", type_=sa.Integer(), existing_type=sa.Float(), nullable=True)
        batch_op.alter_column("semantic_score", type_=sa.Integer(), existing_type=sa.Float(), nullable=True)
        batch_op.alter_column("overall_score", type_=sa.Integer(), existing_type=sa.Float(), nullable=True)

    with op.batch_alter_table("status_histories") as batch_op:
        batch_op.drop_column("changed_by_user_id")

    with op.batch_alter_table("application_versions") as batch_op:
        batch_op.alter_column("created_at", new_column_name="uploaded_at")
        batch_op.drop_column("original_filename")

    with op.batch_alter_table("jobs") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("created_at")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("created_at")
