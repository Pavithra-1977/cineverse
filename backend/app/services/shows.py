"""Scheduling rules for shows."""

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import (
    AuditLog,
    Booking,
    BookingSeat,
    BookingStatus,
    Movie,
    Payment,
    PaymentStatus,
    Seat,
    SeatCategory,
    SeatSaleStatus,
    Show,
    ShowPrice,
    ShowStatus,
    User,
)
from app.services.owned import NOT_CANCELLED

INDIA = ZoneInfo("Asia/Kolkata")
CLEANING = timedelta(minutes=15)
FURTHEST_AHEAD = timedelta(days=180)


def names(categories) -> str:
    return ", ".join(item.title() for item in SeatCategory if item in categories)


async def check_prices(db: AsyncSession, screen_id: uuid.UUID, prices: dict) -> None:
    used = set(
        await db.scalars(select(Seat.category).where(Seat.screen_id == screen_id).distinct())
    )
    if not used:
        raise AppError(409, "NO_SEATS", "Set up this screen's seats before scheduling shows.")
    given = set(prices)
    if used - given:
        raise AppError(422, "INVALID_PRICES", f"Add a price for: {names(used - given)}.")
    if given - used:
        raise AppError(
            422, "INVALID_PRICES", f"This screen has no seats of type: {names(given - used)}."
        )


def check_details(movie: Movie, language: str, format: str) -> None:
    if language not in movie.languages:
        raise AppError(422, "INVALID_INPUT", f"{movie.title} isn't available in that language.")
    if format not in movie.formats:
        raise AppError(422, "INVALID_INPUT", f"{movie.title} isn't available in that format.")


def show_times(movie: Movie, first: datetime, days: int = 1) -> list[tuple[datetime, datetime]]:
    """The start and end of each show, including time to clean the hall."""
    now = datetime.now(UTC)
    if first <= now:
        raise AppError(422, "INVALID_TIME", "Choose a start time in the future.")
    if first + timedelta(days=days - 1) > now + FURTHEST_AHEAD:
        raise AppError(422, "INVALID_TIME", "Shows can be scheduled up to 180 days ahead.")
    if first.astimezone(INDIA).date() < movie.release_date:
        raise AppError(
            422, "INVALID_TIME", f"{movie.title} releases on {movie.release_date:%d %b %Y}."
        )
    # India has no clock changes, so adding whole days keeps the same local time.
    starts = [first.astimezone(UTC) + timedelta(days=day) for day in range(days)]
    return [(start, start + timedelta(minutes=movie.duration_min) + CLEANING) for start in starts]


async def refuse_overlap(
    db: AsyncSession,
    screen_id: uuid.UUID,
    times: list[tuple[datetime, datetime]],
    ignore: uuid.UUID | None = None,
) -> None:
    """A clear message. The database also has its own rule, which can never be skipped."""
    for start, end in times:
        query = (
            select(Movie.title, Show.starts_at)
            .join(Show, Show.movie_id == Movie.id)
            .where(
                Show.screen_id == screen_id,
                NOT_CANCELLED,
                Show.starts_at < end,
                Show.ends_at > start,
            )
        )
        if ignore:
            query = query.where(Show.id != ignore)
        clash = (await db.execute(query.limit(1))).first()
        if clash:
            when = clash.starts_at.astimezone(INDIA)
            raise AppError(
                409,
                "SCREEN_BUSY",
                f"This overlaps {clash.title} at {when:%I:%M %p on %d %b}. "
                "Each show also needs 15 minutes for cleaning.",
            )


def refuse_finished(show: Show) -> None:
    if show.status == ShowStatus.CANCELLED:
        raise AppError(409, "SHOW_CANCELLED", "This show has been cancelled.")
    if show.starts_at <= datetime.now(UTC):
        raise AppError(409, "SHOW_STARTED", "This show has already started.")


async def cancel_show(db: AsyncSession, show: Show, actor: User) -> None:
    """Cancels the show and gives every customer a full simulated refund, all or nothing."""
    refuse_finished(show)
    show.status = ShowStatus.CANCELLED
    bookings = list(
        await db.scalars(
            select(Booking)
            .where(
                Booking.show_id == show.id,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.PENDING]),
            )
            .with_for_update()
        )
    )
    for booking in bookings:
        if booking.status == BookingStatus.CONFIRMED:
            db.add(
                Payment(
                    booking_id=booking.id,
                    request_key=f"refund:{booking.id}",
                    amount_paise=booking.total_paise,
                    status=PaymentStatus.REFUNDED,
                )
            )
        booking.status = BookingStatus.CANCELLED
        booking.cancelled_at = func.now()
    await db.execute(
        update(BookingSeat)
        .where(BookingSeat.show_id == show.id)
        .values(status=SeatSaleStatus.CANCELLED)
    )
    db.add(
        AuditLog(
            actor_id=actor.id,
            action="show.cancel",
            target_type="show",
            target_id=show.id,
            details={"bookings": len(bookings)},
        )
    )


def price_rows(show_id: uuid.UUID, prices: dict) -> list[ShowPrice]:
    return [ShowPrice(show_id=show_id, category=k, price_paise=v) for k, v in prices.items()]
