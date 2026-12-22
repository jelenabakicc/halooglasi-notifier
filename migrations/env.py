import os

from alembic import context

from halooglasi_notifier.storage import connect
from halooglasi_notifier.storage.tables import Base

with connect(os.environ["DATABASE_URL"]).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
