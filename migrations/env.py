"""
Alembic environment configuration for BharatMarket AI.

Configured to:
1. Read DATABASE_URL from environment variables
2. Import our SQLAlchemy models for autogenerate support
"""
import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Import our models for autogenerate support
try:
    from backend.services.db_models import Base
except Exception as e:
    import_reason = str(e)
    if os.getenv("ALEMBIC_SKIP_MODELS"):
        Base = None
        # Use print since logging may not be configured yet
        print(f"[alembic] WARNING: Base import failed, running in schema-less mode: {import_reason}")
    else:
        raise RuntimeError(
            f"Failed to import SQLAlchemy Base: {import_reason}. "
            "Set ALEMBIC_SKIP_MODELS=1 to skip model import for raw SQL migrations."
        ) from e

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Override sqlalchemy.url with environment variable if available
database_url = os.getenv("DATABASE_URL")
if database_url:
    # Handle Heroku/Render postgres:// vs postgresql:// issue
    if database_url.startswith(("postgres://", "pgsql://")):
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        else:
            database_url = database_url.replace("pgsql://", "postgresql://", 1)
    config.set_main_option("sqlalchemy.url", database_url)

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set target_metadata to our model's metadata for autogenerate support
target_metadata = Base.metadata if Base else None


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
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
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
