import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimesMixin, one_of, status_column
from app.models.enums import BookingStatus, PaymentStatus, SeatCategory, SeatSaleStatus


class Booking(IdMixin, TimesMixin, Base):
    """All money is in whole paise, so 100 = one rupee."""

    __tablename__ = "bookings"
    __table_args__ = (
        one_of("status", BookingStatus),
        CheckConstraint("ticket_paise >= 0 AND fee_paise >= 0 AND tax_paise >= 0", name="amounts"),
        CheckConstraint("total_paise = ticket_paise + fee_paise + tax_paise", name="total"),
        UniqueConstraint("id", "show_id"),
        Index(None, "user_id", "created_at"),
    )

    booking_code: Mapped[str] = mapped_column(String(16), unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    show_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shows.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = status_column(BookingStatus.PENDING)
    ticket_paise: Mapped[int]
    fee_paise: Mapped[int]
    tax_paise: Mapped[int]
    total_paise: Mapped[int]
    ticket_token: Mapped[str] = mapped_column(String(64), unique=True)
    # An unpaid booking is worth nothing after this moment, which is when its hold ends.
    expires_at: Mapped[datetime | None]
    confirmed_at: Mapped[datetime | None]
    cancelled_at: Mapped[datetime | None]


class BookingSeat(IdMixin, Base):
    __tablename__ = "booking_seats"
    __table_args__ = (
        one_of("status", SeatSaleStatus),
        one_of("category", SeatCategory),
        CheckConstraint("price_paise >= 0", name="price_valid"),
        ForeignKeyConstraint(
            ["booking_id", "show_id"], ["bookings.id", "bookings.show_id"], ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["show_id", "screen_id"], ["shows.id", "shows.screen_id"], ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["seat_id", "screen_id"], ["seats.id", "seats.screen_id"], ondelete="RESTRICT"
        ),
        # The rule that makes double booking impossible.
        Index(
            "uq_active_show_seat",
            "show_id",
            "seat_id",
            unique=True,
            postgresql_where=text("status = 'CONFIRMED'"),
        ),
        Index(None, "booking_id"),
        Index(None, "seat_id"),
    )

    booking_id: Mapped[uuid.UUID]
    show_id: Mapped[uuid.UUID]
    screen_id: Mapped[uuid.UUID]
    seat_id: Mapped[uuid.UUID]
    category: Mapped[str] = status_column()
    price_paise: Mapped[int]
    status: Mapped[str] = status_column(SeatSaleStatus.CONFIRMED)


class Payment(IdMixin, Base):
    """Simulated only. No real money or card details are ever involved."""

    __tablename__ = "payments"
    __table_args__ = (
        one_of("status", PaymentStatus),
        CheckConstraint("amount_paise >= 0", name="amount_valid"),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"), index=True
    )
    request_key: Mapped[str] = mapped_column(String(80), unique=True)
    amount_paise: Mapped[int]
    status: Mapped[str] = status_column()
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
