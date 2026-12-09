from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

from app.config import settings
from app.infrastructure.models import Base

config = context.config
target_metadata = Base.metadata


def migration_url() -> str:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is required")
    url = make_url(settings.database_url)
    if url.drivername != "postgresql+psycopg" or url.database not in {"hotelhub_dev", "hotelhub_test"}:
        raise RuntimeError("Migrations are restricted to hotelhub_dev or hotelhub_test using psycopg")
    return settings.database_url


def run_migrations_offline() -> None:
    context.configure(url=migration_url(), target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(migration_url(), poolclass=pool.NullPool, isolation_level="READ COMMITTED")
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
