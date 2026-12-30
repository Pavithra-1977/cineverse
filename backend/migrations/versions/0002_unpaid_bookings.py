"""unpaid bookings remember their seats and when they run out

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NAME = op.f("ck_booking_seats_status_valid")


def upgrade() -> None:
    op.add_column("bookings", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.drop_constraint(NAME, "booking_seats", type_="check")
    op.create_check_constraint(
        NAME, "booking_seats", "status IN ('PENDING', 'CONFIRMED', 'CANCELLED')"
    )


def downgrade() -> None:
    op.execute("DELETE FROM booking_seats WHERE status = 'PENDING'")
    op.drop_constraint(NAME, "booking_seats", type_="check")
    op.create_check_constraint(NAME, "booking_seats", "status IN ('CONFIRMED', 'CANCELLED')")
    op.drop_column("bookings", "expires_at")
