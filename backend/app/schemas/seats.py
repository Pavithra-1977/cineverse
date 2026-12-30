"""Shapes for the seat map, holds and suggestions."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.models import SeatCategory
from app.schemas.api import Input, Output

# "Selected" exists only in the customer's own browser until the seats are held.
SeatState = Literal["AVAILABLE", "PROCESSING", "BOOKED"]


class SeatOut(Output):
    id: uuid.UUID
    row_label: str
    number: int
    row: int
    column: int
    category: SeatCategory
    state: SeatState


class SeatMap(Output):
    show_id: uuid.UUID
    movie_id: uuid.UUID
    movie_title: str
    theatre_name: str
    screen_name: str
    screen_type: str
    language: str
    format: str
    starts_at: datetime
    open: bool
    rows: int
    columns: int
    prices: dict[SeatCategory, int]
    seats: list[SeatOut]
    max_seats: int
    hold_seconds: int


class HoldIn(Input):
    seat_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=100)]

    @field_validator("seat_ids")
    @classmethod
    def no_repeats(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        return list(dict.fromkeys(value))


class HeldSeat(Output):
    id: uuid.UUID
    label: str
    category: SeatCategory
    price_paise: int


class HoldOut(Output):
    show_id: uuid.UUID
    seats: list[HeldSeat]
    total_paise: int
    # Seconds rather than a time, so a wrong clock on someone's phone does no harm.
    seconds_left: int


class BestSeats(Output):
    seat_ids: list[uuid.UUID]
    labels: list[str]
    together: bool
    reason: str
    total_paise: int
