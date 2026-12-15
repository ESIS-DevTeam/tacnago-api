from alembic import context
from db.base import engine

with engine.begin() as connection:
    if connection.dialect.name != "postgresql":
        raise RuntimeError("Se requiere PostgreSQL.")
    context.configure(connection=connection, version_table_schema="public")
    with context.begin_transaction():
        context.run_migrations()
