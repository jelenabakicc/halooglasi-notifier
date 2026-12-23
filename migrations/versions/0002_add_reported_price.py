"""add reported price"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("reported_price", sa.Integer(), nullable=True))
    op.execute("UPDATE listings SET reported_price = price")


def downgrade() -> None:
    op.drop_column("listings", "reported_price")
