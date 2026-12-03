"""课表增加泳姿字段。"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "schedule_stroke_001"
down_revision = "venue_schedule_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    stroke_enum = postgresql.ENUM(
        "FREESTYLE",
        "BREASTSTROKE",
        "BACKSTROKE",
        "BUTTERFLY",
        "MIXED",
        name="strokeenum",
        create_type=False,
    )
    op.add_column("schedules", sa.Column("stroke", stroke_enum, nullable=True))


def downgrade() -> None:
    op.drop_column("schedules", "stroke")
