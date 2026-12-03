"""新增系统管理员角色、教练团队归属与系统设置表。"""

from alembic import op
import sqlalchemy as sa

revision = "roles_settings_001"
down_revision = "schedule_stroke_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL 枚举新增值需要独立事务。
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE roleenum ADD VALUE IF NOT EXISTS 'SYSTEM_ADMIN'")

    op.add_column("users", sa.Column("manager_id", sa.String(length=32), nullable=True))
    op.create_foreign_key(
        "fk_users_manager",
        "users",
        "users",
        ["manager_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_users_manager_id", "users", ["manager_id"])

    op.add_column(
        "users",
        sa.Column(
            "presets_seeded",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
    op.drop_column("users", "presets_seeded")
    op.drop_index("ix_users_manager_id", table_name="users")
    op.drop_constraint("fk_users_manager", "users", type_="foreignkey")
    op.drop_column("users", "manager_id")
