"""Sync schema for alembic check and add job_requirement_caches

Revision ID: 20261201_000003
Revises: 20261201_000002
Create Date: 2026-12-01 14:20:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "20261201_000003"
down_revision = "20261201_000002"
branch_labels = None
depends_on = None

NC = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}


def upgrade():
    # Backfill missing consent conservatively.
    op.execute(sa.text(
        "UPDATE users SET consent = FALSE "
        "WHERE consent IS NULL"
    ))

    op.execute(sa.text(
        "UPDATE applications SET status = 'Received' "
        "WHERE status IS NULL"
    ))

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("consent", existing_type=sa.Boolean(), nullable=False, server_default=sa.false())

    with op.batch_alter_table("jobs") as batch_op:
        batch_op.drop_column("skills")

    with op.batch_alter_table("job_skills", naming_convention=NC) as batch_op:
        batch_op.drop_constraint("fk_job_skills_job_id_jobs", type_="foreignkey")
        batch_op.create_foreign_key("fk_job_skills_job_id_jobs", "jobs", ["job_id"], ["id"], ondelete="CASCADE")

    with op.batch_alter_table("applications", naming_convention=NC) as batch_op:
        batch_op.alter_column("status", existing_type=sa.String(), nullable=False, server_default="Received")
        batch_op.alter_column(
            "text_quality",
            existing_type=sa.Boolean(),
            type_=sa.String(),
            nullable=False,
            server_default="low",
        )
        batch_op.drop_constraint("fk_applications_job_id_jobs", type_="foreignkey")
        batch_op.drop_constraint("fk_applications_candidate_id_users", type_="foreignkey")
        batch_op.create_foreign_key("fk_applications_job_id_jobs", "jobs", ["job_id"], ["id"], ondelete="CASCADE")
        batch_op.create_foreign_key(
            "fk_applications_candidate_id_users", "users", ["candidate_id"], ["id"], ondelete="CASCADE"
        )


    # Normalize historical Boolean quality values.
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

    with op.batch_alter_table("application_versions", naming_convention=NC) as batch_op:
        batch_op.drop_constraint("fk_application_versions_application_id_applications", type_="foreignkey")
        batch_op.create_foreign_key(
            "fk_application_versions_application_id_applications",
            "applications",
            ["application_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("status_histories", naming_convention=NC) as batch_op:
        batch_op.drop_constraint("fk_status_histories_application_id_applications", type_="foreignkey")
        batch_op.create_foreign_key(
            "fk_status_histories_application_id_applications",
            "applications",
            ["application_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_foreign_key("fk_status_histories_changed_by_user_id_users", "users", ["changed_by_user_id"], ["id"])

    with op.batch_alter_table("analysis_results", naming_convention=NC) as batch_op:
        batch_op.drop_constraint("fk_analysis_results_application_id_applications", type_="foreignkey")
        batch_op.create_foreign_key(
            "fk_analysis_results_application_id_applications",
            "applications",
            ["application_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "job_requirement_caches",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("jd_hash", sa.String(), nullable=False),
        sa.Column("model_name", sa.String(), nullable=False),
        sa.Column("requirements_json", sa.Text(), nullable=False),
        sa.Column("embeddings_json", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.UniqueConstraint("job_id", name="uq_job_requirement_cache_job"),
    )


def downgrade():
    op.drop_table("job_requirement_caches")

    with op.batch_alter_table(
        "analysis_results", naming_convention=NC
    ) as batch_op:
        name = "fk_analysis_results_application_id_applications"
        batch_op.drop_constraint(name, type_="foreignkey")
        batch_op.create_foreign_key(
            name, "applications", ["application_id"], ["id"]
        )

    with op.batch_alter_table(
        "status_histories", naming_convention=NC
    ) as batch_op:
        batch_op.drop_constraint(
            "fk_status_histories_changed_by_user_id_users",
            type_="foreignkey",
        )

        name = "fk_status_histories_application_id_applications"
        batch_op.drop_constraint(name, type_="foreignkey")
        batch_op.create_foreign_key(
            name, "applications", ["application_id"], ["id"]
        )

    with op.batch_alter_table(
        "application_versions", naming_convention=NC
    ) as batch_op:
        name = "fk_application_versions_application_id_applications"
        batch_op.drop_constraint(name, type_="foreignkey")
        batch_op.create_foreign_key(
            name, "applications", ["application_id"], ["id"]
        )

    # Downgrading quality labels to Boolean is lossy.
    op.execute(sa.text("""
        UPDATE applications
        SET text_quality = CASE
            WHEN LOWER(TRIM(text_quality))
                 IN ('high', '1', 'true', 't') THEN '1'
            ELSE '0'
        END
    """))

    with op.batch_alter_table(
        "applications", naming_convention=NC
    ) as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(),
            nullable=True,
            server_default="new",
        )

        batch_op.alter_column(
            "text_quality",
            existing_type=sa.String(),
            type_=sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        )

        batch_op.drop_constraint(
            "fk_applications_job_id_jobs",
            type_="foreignkey",
        )

        batch_op.drop_constraint(
            "fk_applications_candidate_id_users",
            type_="foreignkey",
        )

        batch_op.create_foreign_key(
            "fk_applications_job_id_jobs",
            "jobs", ["job_id"], ["id"]
        )

        batch_op.create_foreign_key(
            "fk_applications_candidate_id_users",
            "users", ["candidate_id"], ["id"]
        )

    with op.batch_alter_table(
        "job_skills", naming_convention=NC
    ) as batch_op:
        name = "fk_job_skills_job_id_jobs"
        batch_op.drop_constraint(name, type_="foreignkey")
        batch_op.create_foreign_key(
            name, "jobs", ["job_id"], ["id"]
        )

    with op.batch_alter_table("jobs") as batch_op:
        batch_op.add_column(
            sa.Column("skills", sa.Text(), nullable=True)
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "consent",
            existing_type=sa.Boolean(),
            nullable=True,
            server_default=None,
        )
