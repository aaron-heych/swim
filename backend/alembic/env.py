"""Alembic 配置入口（同步 engine，Alembic 官方不支持 async 迁移）。"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

from app.db import models  # noqa: F401  确保所有模型 import 进来
from app.db.models import Base
from app.core.config import get_settings

config = context.config
s = get_settings()
# Alembic 用 sync driver
config.set_main_option("sqlalchemy.url", s.database_url_sync)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
