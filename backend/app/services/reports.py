"""Sales figures and booking lists, always counted from the booking records themselves."""

import uuid
from datetime import datetime, time, timedelta

from sqlalchemy import Date, Select, cast, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Movie,
    Screen,
    Seat,
    SeatCategory,
    SeatSaleStatus,
    Show,
    ShowStatus,
    Theatre,
    User,
)
from app.schemas.reports import AnalyticsOut, DaySales, NamedSales, SoldBooking, UpcomingShow
from app.services.shows import INDIA

PAID_AT = func.coalesce(Booking.confirmed_at, Booking.created_at)
# Unpaid and expired bookings were never sales, and neither were unpaid ones a vendor cancelled.
EVER_SOLD = (Booking.status == BookingStatus.CONFIRMED) | (
    (Booking.status == BookingStatus.CANCELLED) & Booking.confirmed_at.is_not(None)
)

SEAT_COUNT = (
    select(func.count(Seat.id))
    .where(Seat.screen_id == Show.screen_id)
    .correlate(Show)
    .scalar_subquery()
)
SOLD_COUNT = (
    select(func.count(BookingSeat.id))
    .where(BookingSeat.show_id == Show.id, BookingSeat.status == SeatSaleStatus.CONFIRMED)
    .correlate(Show)
    .scalar_subquery()
)


async def count_rows(db: AsyncSession, query: Select) -> int:
    return await db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0


async def analytics(db: AsyncSession, days: int, *where) -> AnalyticsOut:
    today = datetime.now(INDIA).date()
    first = today - timedelta(days=days - 1)
    tickets = (
        select(func.count(BookingSeat.id))
        .where(BookingSeat.booking_id == Booking.id)
        .correlate(Booking)
        .scalar_subquery()
    )
    sales = (
        select(
            Booking.id,
            Booking.status,
            Booking.ticket_paise,
            tickets.label("tickets"),
            cast(func.timezone(literal_column("'Asia/Kolkata'"), PAID_AT), Date).label("day"),
            Movie.id.label("movie_id"),
            Movie.title.label("movie"),
            Theatre.id.label("theatre_id"),
            Theatre.name.label("theatre"),
        )
        .join(Show, Show.id == Booking.show_id)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Screen.theatre_id)
        .where(EVER_SOLD, datetime.combine(first, time(), INDIA) <= PAID_AT, *where)
        .cte("sales")
    )
    paid = sales.c.status == BookingStatus.CONFIRMED
    sums = (func.sum(sales.c.tickets), func.sum(sales.c.ticket_paise))

    async def by(key, name) -> list[NamedSales]:
        rows = await db.execute(
            select(name, *sums).where(paid).group_by(key, name).order_by(sums[1].desc(), name)
        )
        return [NamedSales(name=n, tickets=t, revenue_paise=r) for n, t, r in rows]

    rows = await db.execute(
        select(sales.c.day, func.count(), *sums).where(paid).group_by(sales.c.day)
    )
    found = {row[0]: row for row in rows}
    lines = []
    for number in range(days):
        day = first + timedelta(days=number)
        _, bookings, sold, revenue = found.get(day, (day, 0, 0, 0))
        lines.append(DaySales(day=day, bookings=bookings, tickets=sold, revenue_paise=revenue))

    seat_rows = await db.execute(
        select(BookingSeat.category, func.count(), func.sum(BookingSeat.price_paise))
        .join(sales, sales.c.id == BookingSeat.booking_id)
        .where(paid)
        .group_by(BookingSeat.category)
    )
    seats = {row[0]: row for row in seat_rows}
    return AnalyticsOut(
        bookings=sum(line.bookings for line in lines),
        tickets=sum(line.tickets for line in lines),
        revenue_paise=sum(line.revenue_paise for line in lines),
        cancelled=await db.scalar(select(func.count()).select_from(sales).where(~paid)) or 0,
        days=lines,
        movies=await by(sales.c.movie_id, sales.c.movie),
        theatres=await by(sales.c.theatre_id, sales.c.theatre),
        categories=[
            NamedSales(name=kind, tickets=seats[kind][1], revenue_paise=seats[kind][2])
            for kind in SeatCategory
            if kind in seats
        ],
    )


def sold_bookings() -> Select:
    """Every booking that was ever paid for, newest first."""
    return (
        select(Booking, User, Show, Movie.title, Screen.name, Theatre.name)
        .join(User, User.id == Booking.user_id)
        .join(Show, Show.id == Booking.show_id)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Screen.theatre_id)
        .where(EVER_SOLD)
        .order_by(PAID_AT.desc(), Booking.id)
    )


async def bookings_out(db: AsyncSession, query: Select, shape=SoldBooking) -> list:
    rows = (await db.execute(query)).all()
    seats: dict[uuid.UUID, list[str]] = {row[0].id: [] for row in rows}
    for booking_id, row_label, number in await db.execute(
        select(BookingSeat.booking_id, Seat.row_label, Seat.seat_number)
        .join(Seat, Seat.id == BookingSeat.seat_id)
        .where(BookingSeat.booking_id.in_(seats))
        .order_by(Seat.grid_row, Seat.grid_col)
    ):
        seats[booking_id].append(f"{row_label}{number}")
    # Each shape keeps only its own fields, so a vendor's copy never has the email.
    return [
        shape(
            id=booking.id, booking_code=booking.booking_code, status=booking.status,
            customer_name=user.full_name or "No name", customer_email=user.email,
            movie_title=title, theatre_name=theatre, screen_name=screen,
            show_id=show.id, starts_at=show.starts_at, seats=seats[booking.id],
            ticket_paise=booking.ticket_paise, total_paise=booking.total_paise,
            booked_at=booking.confirmed_at or booking.created_at,
        )
        for booking, user, show, title, screen, theatre in rows
    ]  # fmt: skip


async def next_shows(db: AsyncSession, vendor_id: uuid.UUID, limit: int) -> list[UpcomingShow]:
    rows = await db.execute(
        select(Show, Movie.title, Theatre.name, Screen.name, SEAT_COUNT, SOLD_COUNT)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Screen.theatre_id)
        .where(
            Theatre.vendor_id == vendor_id,
            Show.starts_at > func.now(),
            Show.status != ShowStatus.CANCELLED,
        )
        .order_by(Show.starts_at, Show.id)
        .limit(limit)
    )
    return [
        UpcomingShow(
            id=show.id, movie_title=title, theatre_name=theatre, screen_name=screen,
            starts_at=show.starts_at, status=show.status, seats=seats, sold=sold,
        )
        for show, title, theatre, screen, seats, sold in rows
    ]  # fmt: skip
