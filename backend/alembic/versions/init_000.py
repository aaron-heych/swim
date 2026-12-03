"""初始空迁移（先 stamp 到 head，让 Alembic 跟踪现状）。"""

from alembic import op
import sqlalchemy as sa

revision = "init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("username", sa.String(length=64), unique=True, index=True, nullable=False),
        sa.Column("phone", sa.String(length=32), unique=True, nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("role", sa.Enum("HEAD_COACH", "COACH", name="roleenum"), nullable=False),
        sa.Column("avatar_url", sa.String(length=255), nullable=True),
        sa.Column("venue", sa.String(length=128), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "students",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("coach_id", sa.String(length=32), sa.ForeignKey("users.id"), index=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("gender", sa.Enum("MALE", "FEMALE", "OTHER", name="genderenum"), nullable=True),
        sa.Column("birth_date", sa.DateTime(), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("guardian_name", sa.String(length=64), nullable=True),
        sa.Column("guardian_phone", sa.String(length=32), nullable=True),
        sa.Column("height", sa.Float(), nullable=True),
        sa.Column("weight", sa.Float(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "videos",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("coach_id", sa.String(length=32), sa.ForeignKey("users.id"), index=True, nullable=False),
        sa.Column("student_id", sa.String(length=32), sa.ForeignKey("students.id"), index=True, nullable=False),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("url", sa.String(length=512), nullable=False),
        sa.Column("thumbnail_url", sa.String(length=512), nullable=True),
        sa.Column("duration_sec", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("stroke", sa.Enum("FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED", name="strokeenum"), nullable=True),
        sa.Column("sex", sa.String(length=16), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "templates",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("author_id", sa.String(length=32), sa.ForeignKey("users.id"), index=True, nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("stroke", sa.Enum("FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED", name="strokeenum"), nullable=False),
        sa.Column("sex", sa.String(length=16), nullable=False),
        sa.Column("visibility", sa.Enum("PUBLIC", "PRIVATE", name="templatevisibilityenum"), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("video_id", sa.String(length=32), nullable=True),
        sa.Column("landmarks_path", sa.String(length=512), nullable=True),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("coach_id", sa.String(length=32), sa.ForeignKey("users.id"), index=True, nullable=False),
        sa.Column("video_id", sa.String(length=32), sa.ForeignKey("videos.id"), index=True, nullable=False),
        sa.Column("student_id", sa.String(length=32), sa.ForeignKey("students.id"), index=True, nullable=False),
        sa.Column("stroke", sa.Enum("FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED", name="strokeenum"), nullable=False),
        sa.Column("sex", sa.String(length=16), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "RUNNING", "DONE", "FAILED", name="analysisstatusenum"), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("duration_sec", sa.Float(), nullable=True),
        sa.Column("landmarks_path", sa.String(length=512), nullable=True),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.Column("findings_json", sa.JSON(), nullable=True),
        sa.Column("targets_json", sa.JSON(), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("compare_type", sa.String(length=16), nullable=True),
        sa.Column("compare_run_id", sa.String(length=32), nullable=True),
        sa.Column("template_id", sa.String(length=32), nullable=True),
        sa.Column("report_pdf_path", sa.String(length=512), nullable=True),
        sa.Column("annotated_video_url", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("analysis_runs")
    op.drop_table("templates")
    op.drop_table("videos")
    op.drop_table("students")
    op.drop_table("users")
