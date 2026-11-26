"""Alembic environment.

Migrations are hand-written (no ORM metadata / autogenerate), so this file only
needs to know how to connect. The URL comes from the same settings the app uses,
overridable with -x url=... (used by the test suite to target pharma_test).
"""
from alembic import context
from sqlalchemy import create_engine, pool

from app.config import settings

config = context.config


def _url() -> str:
    return context.get_x_argument(as_dictionary=True).get("url", settings.database_url)


def run_migrations_offline() -> None:
    # `alembic upgrade head --sql` prints the DDL instead of executing it.
    context.configure(url=_url(), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, transaction_per_migration=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
