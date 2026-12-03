"""增加场馆、课表、课表分享与学员状态。"""

from alembic import op
import sqlalchemy as sa

revision = "venue_schedule_001"
down_revision = "student_course_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "venues",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.Enum("GYM", "POOL", name="venuekindenum"), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.execute("CREATE UNIQUE INDEX uq_venues_name_lower ON venues (lower(name))")

    op.add_column("users", sa.Column("default_venue_id", sa.String(length=32), nullable=True))
    op.create_foreign_key(
        "fk_users_default_venue", "users", "venues", ["default_venue_id"], ["id"],
        ondelete="SET NULL",
    )

    op.add_column("students", sa.Column("venue_id", sa.String(length=32), nullable=True))
    op.create_foreign_key(
        "fk_students_venue", "students", "venues", ["venue_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_students_venue_id", "students", ["venue_id"])
    student_status = sa.Enum("LEARNING", "GRADUATED", name="studentstatusenum")
    student_status.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "students",
        sa.Column(
            "status",
            student_status,
            nullable=False,
            server_default="LEARNING",
        ),
    )
    op.create_index("ix_students_status", "students", ["status"])
    op.create_index("ix_students_coach_status", "students", ["coach_id", "status"])

    op.create_table(
        "schedules",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("coach_id", sa.String(length=32), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "venue_id",
            sa.String(length=32),
            sa.ForeignKey("venues.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.String(length=32),
            sa.ForeignKey("students.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("start_at", sa.DateTime(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column(
            "status",
            sa.Enum("SCHEDULED", "DONE", "CANCELLED", name="schedulestatusenum"),
            nullable=False,
            server_default="SCHEDULED",
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_schedules_coach_id", "schedules", ["coach_id"])
    op.create_index("ix_schedules_venue_id", "schedules", ["venue_id"])
    op.create_index("ix_schedules_student_id", "schedules", ["student_id"])
    op.create_index("ix_schedules_start_at", "schedules", ["start_at"])
    op.create_index("ix_schedules_status", "schedules", ["status"])
    op.execute(
        "CREATE UNIQUE INDEX uq_schedules_coach_slot ON schedules (coach_id, start_at) "
        "WHERE status <> 'CANCELLED'"
    )

    op.create_table(
        "schedule_shares",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("coach_id", sa.String(length=32), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "venue_id",
            sa.String(length=32),
            sa.ForeignKey("venues.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
            sa.String(length=32),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_schedule_shares_token", "schedule_shares", ["token"], unique=True)
    op.create_index("ix_schedule_shares_coach_id", "schedule_shares", ["coach_id"])


def downgrade() -> None:
    op.drop_table("schedule_shares")

    op.execute("DROP INDEX IF EXISTS uq_schedules_coach_slot")
    op.drop_table("schedules")

    op.drop_index("ix_students_coach_status", table_name="students")
    op.drop_index("ix_students_status", table_name="students")
    op.drop_index("ix_students_venue_id", table_name="students")
    op.drop_constraint("fk_students_venue", "students", type_="foreignkey")
    op.drop_column("students", "status")
    op.drop_column("students", "venue_id")

    op.drop_constraint("fk_users_default_venue", "users", type_="foreignkey")
    op.drop_column("users", "default_venue_id")

    op.drop_table("venues")

    for enum_name in (
        "schedulestatusenum",
        "studentstatusenum",
        "venuekindenum",
    ):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
