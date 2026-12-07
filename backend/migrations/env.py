from alembic import context
from pydantic import ValidationError

from app.db import make_engine
from app.settings import Settings

if context.is_offline_mode():
    raise SystemExit("Run migrations against the configured PostgreSQL database.")

try:
    settings = Settings()
except ValidationError:
    raise SystemExit("Invalid ReviewIQ database configuration.") from None

engine = make_engine(settings)
try:
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            # Bound DDL separately from the short request/health timeout.
            connection.exec_driver_sql("SET LOCAL statement_timeout = '5min'")
            context.run_migrations()
finally:
    engine.dispose()
