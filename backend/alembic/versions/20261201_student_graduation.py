"""学员结课信息与结课奖状。"""

from alembic import op
import sqlalchemy as sa

revision = "student_graduation_001"
down_revision = "roles_settings_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("students", sa.Column("graduated_at", sa.DateTime(), nullable=True))
    op.add_column("students", sa.Column("graduation_comment", sa.Text(), nullable=True))
    op.add_column("students", sa.Column("graduation_course", sa.String(length=128), nullable=True))
    op.add_column("students", sa.Column("certificate_pdf_path", sa.String(length=512), nullable=True))


def downgrade() -> None:
    op.drop_column("students", "certificate_pdf_path")
    op.drop_column("students", "graduation_course")
    op.drop_column("students", "graduation_comment")
    op.drop_column("students", "graduated_at")
