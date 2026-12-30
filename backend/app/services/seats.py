"""Reads a show's hall: which seats it has, what they cost and who has taken them."""

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import (
    BookingSeat,
    Movie,
    Screen,
    Seat,
    SeatSaleStatus,
    Show,
    ShowPrice,
    ShowStatus,
    Theatre,
)
from app.services.discovery import UPCOMING, join_places
from app.services.holds import get_holds


@dataclass
class HallView:
    show: Show
    movie: Movie
    screen: Screen
    theatre: Theatre
    prices: dict[str, int]
    seats: list[Seat]

    @property
    def open(self) -> bool:
        return self.show.status == ShowStatus.SCHEDULED


async def load_hall(db: AsyncSession, show_id: uuid.UUID) -> HallView:
    row = (
        await db.execute(
            join_places(
                select(Show, Movie, Screen, Theatre).join(Movie, Movie.id == Show.movie_id)
            ).where(Show.id == show_id, *UPCOMING)
        )
    ).first()
    if row is None:
        raise AppError(404, "NOT_FOUND", "This show has started, been cancelled or doesn't exist.")
    show, movie, screen, theatre = row
    prices = {
        price.category: price.price_paise
        for price in await db.scalars(select(ShowPrice).where(ShowPrice.show_id == show_id))
    }
    # A seat without a price can't be sold, so it isn't drawn.
    seats = await db.scalars(
        select(Seat)
        .where(Seat.screen_id == screen.id, Seat.category.in_(prices))
        .order_by(Seat.grid_row, Seat.grid_col)
    )
    return HallView(show, movie, screen, theatre, prices, list(seats))


def refuse_closed(hall: HallView) -> None:
    if not hall.open:
        raise AppError(409, "SALES_CLOSED", "Ticket sales for this show are closed.")


async def booked_seats(db: AsyncSession, show_id: uuid.UUID) -> set[str]:
    rows = await db.scalars(
        select(BookingSeat.seat_id).where(
            BookingSeat.show_id == show_id, BookingSeat.status == SeatSaleStatus.CONFIRMED
        )
    )
    return {str(seat) for seat in rows}


async def seat_states(db: AsyncSession, show_id: uuid.UUID) -> tuple[dict[str, str], int | None]:
    """Seats that aren't free, and when the next hold ends in milliseconds."""
    # Holds first: a seat moving from held to booked is then never seen as free.
    held = await get_holds().current(show_id)
    states = dict.fromkeys(held, "PROCESSING")
    states |= dict.fromkeys(await booked_seats(db, show_id), "BOOKED")
    return states, min((item.ends_ms for item in held.values()), default=None)


async def hall_version(db: AsyncSession, show_id: uuid.UUID) -> tuple | None:
    """Changes when a vendor changes the show, its prices or its seats."""
    prices = (
        select(func.string_agg(text("category || price_paise"), text("',' ORDER BY category")))
        .where(ShowPrice.show_id == Show.id)
        .scalar_subquery()
    )
    seats = (
        select(func.md5(func.string_agg(text("seats.id::text"), text("',' ORDER BY seats.id"))))
        .select_from(Seat)
        .where(Seat.screen_id == Show.screen_id)
        .scalar_subquery()
    )
    row = (
        await db.execute(
            join_places(select(Show.status, Show.starts_at, prices, seats).select_from(Show)).where(
                Show.id == show_id, *UPCOMING
            )
        )
    ).first()
    return tuple(row) if row else None
