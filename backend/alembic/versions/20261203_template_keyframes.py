"""标准参考视频的关键动作标注表。"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "template_keyframes_001"
down_revision = "template_video_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "template_keyframes",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("template_id", sa.String(length=32), nullable=False),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="correct"),
        sa.Column("timestamp_sec", sa.Float(), nullable=False),
        sa.Column("frame_index", sa.Integer(), nullable=True),
        sa.Column("image_path", sa.String(length=512), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("drills_text", sa.Text(), nullable=True),
        sa.Column("targets_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("angles_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("feature_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["template_id"], ["templates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id", "phase", "kind", name="uq_template_keyframe_slot"),
    )
    op.create_index(
        "ix_template_keyframes_template", "template_keyframes", ["template_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_template_keyframes_template", table_name="template_keyframes")
    op.drop_table("template_keyframes")
