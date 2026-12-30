"""Shapes for booking, paying and tickets."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import StringConstraints

from app.models import BookingStatus, SeatCategory, ShowStatus
from app.schemas.api import Input, Output


class BookingIn(Input):
    """There are no seats or prices here. Both come from the hold and the database."""

    show_id: uuid.UUID


class PayIn(Input):
    # Made by the website for each press of Pay, so a repeated request is recognised.
    request_key: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{8,40}$")]
    outcome: Literal["success", "failure"]


class BookedSeat(Output):
    label: str
    category: SeatCategory
    price_paise: int


class BookingOut(Output):
    id: uuid.UUID
    booking_code: str
    status: BookingStatus
    movie_id: uuid.UUID
    movie_title: str
    poster_url: str | None
    age_rating: str
    language: str
    format: str
    theatre_id: uuid.UUID
    theatre_name: str
    address: str
    screen_name: str
    show_id: uuid.UUID
    show_status: ShowStatus
    starts_at: datetime
    ends_at: datetime
    seats: list[BookedSeat]
    ticket_paise: int
    fee_paise: int
    tax_paise: int
    total_paise: int
    fee_percent: int
    tax_percent: int
    created_at: datetime
    # Only for an unpaid booking.
    seconds_left: int | None
    # Whether, and until when, the customer may still cancel a paid booking.
    can_cancel: bool
    cancel_by: datetime
    refund_paise: int | None
    cancelled_at: datetime | None


class PayOut(Output):
    paid: bool
    booking: BookingOut


class TicketOut(Output):
    booking_code: str
    # The text inside the QR code. It is random and says nothing about the customer.
    qr_text: str
