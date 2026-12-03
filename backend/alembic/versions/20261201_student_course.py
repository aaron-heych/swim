"""细化学员档案、增加课程内容并清理遗留分析状态。"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "student_course_001"
down_revision = "init"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "students",
        "birth_date",
        existing_type=sa.DateTime(),
        type_=sa.Date(),
        existing_nullable=True,
        postgresql_using="birth_date::date",
    )
    op.add_column("students", sa.Column("guardian_relation", sa.String(length=32), nullable=True))
    op.alter_column(
        "students",
        "phone",
        existing_type=sa.String(length=32),
        nullable=False,
    )
    op.add_column("templates", sa.Column("course_json", postgresql.JSONB(), nullable=True))
    op.execute(
        "UPDATE analysis_runs "
        "SET status = 'FAILED', error = '服务升级导致任务中断，请重新解析' "
        "WHERE status IN ('PENDING', 'RUNNING')"
    )


def downgrade() -> None:
    op.drop_column("templates", "course_json")
    op.alter_column(
        "students",
        "phone",
        existing_type=sa.String(length=32),
        nullable=True,
    )
    op.drop_column("students", "guardian_relation")
    op.alter_column(
        "students",
        "birth_date",
        existing_type=sa.Date(),
        type_=sa.DateTime(),
        existing_nullable=True,
    )
