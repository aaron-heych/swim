"""课程模板保存示范视频路径。"""

from alembic import op
import sqlalchemy as sa

revision = "template_video_001"
down_revision = "student_graduation_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("templates", sa.Column("video_path", sa.String(length=512), nullable=True))


def downgrade() -> None:
    op.drop_column("templates", "video_path")
