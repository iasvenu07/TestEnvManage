from alembic import context

from app.config import database_url
from app.db import database, metadata

engine = database(context.config.attributes.get("url") or database_url())
with engine.connect() as conn:
    context.configure(
        connection=conn, target_metadata=metadata, render_as_batch=engine.dialect.name == "sqlite"
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
