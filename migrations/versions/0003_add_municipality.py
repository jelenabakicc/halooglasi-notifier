"""add municipality"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # existing rows get it on the next check
    op.add_column(
        "listings", sa.Column("municipality", sa.String(), nullable=False, server_default="")
    )


def downgrade() -> None:
    op.drop_column("listings", "municipality")
