"""add booking creator

Revision ID: 8fd2c4a71b93
Revises: 7041b865367a
Create Date: 2026-12-24

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8fd2c4a71b93"
down_revision: str | Sequence[str] | None = "7041b865367a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bookings", sa.Column("created_by_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_bookings_created_by_id", "bookings", "users", ["created_by_id"], ["id"]
    )
    op.create_index(
        "idx_bookings_created_by_id", "bookings", ["created_by_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("idx_bookings_created_by_id", table_name="bookings")
    op.drop_constraint("fk_bookings_created_by_id", "bookings", type_="foreignkey")
    op.drop_column("bookings", "created_by_id")
