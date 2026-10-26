"""Alembic receives a transaction-owned connection from explicit migrate()."""

from alembic import context
from sqlalchemy.engine import Connection

connection = context.config.attributes.get("connection")
if not isinstance(connection, Connection):
    raise RuntimeError("migration_connection_required")
context.configure(connection=connection)
with context.begin_transaction():
    context.run_migrations()
