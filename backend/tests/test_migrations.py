"""Verify the Alembic migrations.

1. They run from an empty database up to the latest version and back down.
2. After upgrading, the database matches the SQLAlchemy models exactly.
   If you change a model and forget to write a migration, this test fails.
"""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.database.base import Base


def _alembic_config(db_url: str) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", db_url)
    return config


def test_migrations_upgrade_and_downgrade(tmp_path):
    db_url = f"sqlite:///{tmp_path}/migrations.db"
    config = _alembic_config(db_url)

    command.upgrade(config, "head")
    tables = set(inspect(create_engine(db_url)).get_table_names())
    assert {"users", "conversations", "messages"} <= tables

    command.downgrade(config, "base")
    assert inspect(create_engine(db_url)).get_table_names() == ["alembic_version"]


def test_migrations_match_models(tmp_path):
    db_url = f"sqlite:///{tmp_path}/migrations.db"
    command.upgrade(_alembic_config(db_url), "head")

    with create_engine(db_url).connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert differences == [], f"Models and migrations differ: {differences}"
