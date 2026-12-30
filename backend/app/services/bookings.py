"""Turns held seats into a paid booking, and cancels one.

Everything that changes a booking first locks the show, then the booking, always in that
order. A vendor cancelling the show does the same, so the two can never get half mixed.
"""

import logging
import math
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Movie,
    Payment,
    PaymentStatus,
    Screen,
    Seat,
    SeatSaleStatus,
    Show,
    ShowStatus,
    Theatre,
    User,
)
from app.schemas.bookings import BookedSeat, BookingOut
from app.services.expiry import expire
from app.services.holds import get_holds, now_ms
from app.services.live import hub
from app.services.owned import missing
from app.services.seats import load_hall, refuse_closed
from app.services.storage import poster_url

logger = logging.getLogger("cineverse")
# No 0, O, 1, I or L, so a code can be read aloud.
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
HOLD_ENDED = "Your five minutes ended, so the seats were released. Please choose again."


def percent_of(paise: int, percent: int) -> int:
    """Whole paise, with half a paisa rounded up."""
    return (paise * percent + 50) // 100


def price(ticket_paise: int) -> dict[str, int]:
    settings = get_settings()
    fee = percent_of(ticket_paise, settings.convenience_fee_percent)
    tax = percent_of(fee, settings.tax_percent)
    return {
        "ticket_paise": ticket_paise,
        "fee_paise": fee,
        "tax_paise": tax,
        "total_paise": ticket_paise + fee + tax,
    }


def new_code() -> str:
    return "CV" + "".join(secrets.choice(CODE_LETTERS) for _ in range(8))


async def held_by(show_id: uuid.UUID, user: User) -> tuple[set[str], int]:
    """The seats this person holds, and when the hold ends in milliseconds."""
    mine = {
        seat: held
        for seat, held in (await get_holds().current(show_id)).items()
        if held.user_id == str(user.id)
    }
    return set(mine), min((held.ends_ms for held in mine.values()), default=0)


async def start_booking(db: AsyncSession, user: User, show_id: uuid.UUID) -> Booking:
    """Writes down what is being bought, at the backend's own prices."""
    # Two clicks at once take turns here, so they give the same booking.
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    hall = await load_hall(db, show_id)
    refuse_closed(hall)
    held, ends_ms = await held_by(show_id, user)
    seats = [seat for seat in hall.seats if str(seat.id) in held]
    if not seats or len(seats) != len(held):
        raise AppError(410, "HOLD_EXPIRED", HOLD_ENDED)

    unpaid = (
        Booking.user_id == user.id,
        Booking.show_id == show_id,
        Booking.status == BookingStatus.PENDING,
    )
    for booking in await db.scalars(
        select(Booking).where(*unpaid, Booking.expires_at > func.now())
    ):
        booked = await db.scalars(
            select(BookingSeat.seat_id).where(BookingSeat.booking_id == booking.id)
        )
        if {str(seat) for seat in booked} == held:
            return booking
    await expire(db, *unpaid)

    booking = Booking(
        id=uuid.uuid4(),
        booking_code=new_code(),
        user_id=user.id,
        show_id=show_id,
        ticket_token=secrets.token_urlsafe(32),
        expires_at=datetime.fromtimestamp(ends_ms / 1000, UTC),
        **price(sum(hall.prices[seat.category] for seat in seats)),
    )
    db.add(booking)
    await db.flush()
    db.add_all(
        BookingSeat(
            booking_id=booking.id,
            show_id=show_id,
            screen_id=hall.screen.id,
            seat_id=seat.id,
            category=seat.category,
            price_paise=hall.prices[seat.category],
            status=SeatSaleStatus.PENDING,
        )
        for seat in seats
    )
    await db.commit()
    return booking


async def own_booking(
    db: AsyncSession, user: User, booking_id: uuid.UUID, lock: bool = False
) -> Booking:
    """Someone else's booking gives the same "not found" as a missing one."""
    mine = (Booking.id == booking_id, Booking.user_id == user.id)
    if lock:
        show_id = select(Booking.show_id).where(*mine).scalar_subquery()
        await db.execute(select(Show.id).where(Show.id == show_id).with_for_update(read=True))
    query = select(Booking).where(*mine)
    booking = await db.scalar(query.with_for_update() if lock else query)
    if booking is None:
        raise missing("Booking")
    return booking


async def pay(
    db: AsyncSession, user: User, booking_id: uuid.UUID, request_key: str, succeed: bool
) -> tuple[Booking, bool]:
    """The simulated payment. Sending the same request twice changes nothing more."""
    booking = await own_booking(db, user, booking_id, lock=True)
    if booking.status == BookingStatus.CONFIRMED:
        return booking, True
    if booking.status == BookingStatus.CANCELLED:
        raise AppError(409, "BOOKING_CANCELLED", "This booking was cancelled.")
    key = f"{booking.id}:{request_key}"
    if await db.scalar(select(Payment.id).where(Payment.request_key == key)):
        return booking, False
    show_id = booking.show_id

    held, _ = await held_by(show_id, user)
    seats = {
        str(seat)
        for seat in await db.scalars(
            select(BookingSeat.seat_id).where(BookingSeat.booking_id == booking.id)
        )
    }
    late = booking.expires_at is None or booking.expires_at <= datetime.now(UTC)
    if booking.status == BookingStatus.EXPIRED or late or not seats or seats - held:
        await expire(db, Booking.id == booking.id)
        await db.commit()
        raise AppError(410, "HOLD_EXPIRED", HOLD_ENDED)
    refuse_closed(await load_hall(db, show_id))

    db.add(
        Payment(
            booking_id=booking.id,
            request_key=key,
            amount_paise=booking.total_paise,
            status=PaymentStatus.SUCCEEDED if succeed else PaymentStatus.FAILED,
        )
    )
    if not succeed:
        # The seats stay held, so the customer can try again until the time runs out.
        await db.commit()
        return booking, False
    booking.status = BookingStatus.CONFIRMED
    booking.confirmed_at = func.now()
    user_id = user.id
    try:
        await mark_seats(db, booking, SeatSaleStatus.CONFIRMED)
        await db.commit()
    except IntegrityError as exc:
        if "uq_active_show_seat" not in str(exc.orig):
            raise
        # The database's last word. Payment, booking and seats are all undone together.
        await db.rollback()
        await expire(db, Booking.id == booking_id)
        await db.commit()
        await let_go(show_id, user_id)
        raise AppError(
            409, "SEATS_TAKEN", "Someone else booked one of these seats. You haven't paid."
        ) from exc
    await let_go(show_id, user_id)
    await db.refresh(booking)
    return booking, True


async def mark_seats(db: AsyncSession, booking: Booking, status: SeatSaleStatus) -> None:
    await db.flush()
    await db.execute(
        update(BookingSeat).where(BookingSeat.booking_id == booking.id).values(status=status)
    )


async def let_go(show_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Removes the hold. If Redis is down it ends by itself, so the booking still stands."""
    try:
        await get_holds().release(show_id, user_id)
    except AppError:
        logger.warning("A finished booking's hold will run out by itself")
    await hub.announce(show_id)


def cancel_by(show: Show) -> datetime:
    return show.starts_at - timedelta(hours=get_settings().cancel_until_hours)


async def cancel(db: AsyncSession, user: User, booking_id: uuid.UUID) -> Booking:
    booking = await own_booking(db, user, booking_id, lock=True)
    if booking.status == BookingStatus.PENDING:
        await expire(db, Booking.id == booking.id)
        await db.commit()
        await let_go(booking.show_id, user.id)
        await db.refresh(booking)
        return booking
    if booking.status != BookingStatus.CONFIRMED:
        return booking
    show = await db.get_one(Show, booking.show_id, populate_existing=True)
    if datetime.now(UTC) >= cancel_by(show):
        hours = get_settings().cancel_until_hours
        raise AppError(
            409, "TOO_LATE", f"Bookings can be cancelled until {hours} hours before the show."
        )
    booking.status = BookingStatus.CANCELLED
    booking.cancelled_at = func.now()
    await mark_seats(db, booking, SeatSaleStatus.CANCELLED)
    db.add(
        Payment(
            booking_id=booking.id,
            request_key=f"refund:{booking.id}",
            amount_paise=booking.ticket_paise,
            status=PaymentStatus.REFUNDED,
        )
    )
    await db.commit()
    await hub.announce(booking.show_id)
    await db.refresh(booking)
    return booking


async def bookings_out(db: AsyncSession, bookings: list[Booking]) -> list[BookingOut]:
    ids = [booking.id for booking in bookings]
    places = {
        row[0].id: row
        for row in await db.execute(
            select(Show, Movie, Screen, Theatre)
            .join(Movie, Movie.id == Show.movie_id)
            .join(Screen, Screen.id == Show.screen_id)
            .join(Theatre, Theatre.id == Screen.theatre_id)
            .where(Show.id.in_([booking.show_id for booking in bookings]))
        )
    }
    seats: dict[uuid.UUID, list[BookedSeat]] = {key: [] for key in ids}
    for sold, seat in await db.execute(
        select(BookingSeat, Seat)
        .join(Seat, Seat.id == BookingSeat.seat_id)
        .where(BookingSeat.booking_id.in_(ids))
        .order_by(Seat.grid_row, Seat.grid_col)
    ):
        seats[sold.booking_id].append(
            BookedSeat(
                label=f"{seat.row_label}{seat.seat_number}",
                category=sold.category,
                price_paise=sold.price_paise,
            )
        )
    refunds = {
        payment.booking_id: payment.amount_paise
        for payment in await db.scalars(
            select(Payment).where(
                Payment.booking_id.in_(ids), Payment.status == PaymentStatus.REFUNDED
            )
        )
    }
    settings, now = get_settings(), datetime.now(UTC)
    result = []
    for booking in bookings:
        show, movie, screen, theatre = places[booking.show_id]
        status, seconds_left = booking.status, None
        if status == BookingStatus.PENDING:
            ends = booking.expires_at.timestamp() * 1000 if booking.expires_at else 0
            seconds_left = max(0, math.ceil((ends - now_ms()) / 1000))
            if not seconds_left:
                status, seconds_left = BookingStatus.EXPIRED, None
        result.append(
            BookingOut(
                id=booking.id, booking_code=booking.booking_code, status=status,
                movie_id=movie.id, movie_title=movie.title,
                poster_url=poster_url(movie.poster_path), age_rating=movie.age_rating,
                language=show.language, format=show.format,
                theatre_id=theatre.id, theatre_name=theatre.name, address=theatre.address,
                screen_name=screen.name, show_id=show.id, show_status=show.status,
                starts_at=show.starts_at, ends_at=show.ends_at, seats=seats[booking.id],
                ticket_paise=booking.ticket_paise, fee_paise=booking.fee_paise,
                tax_paise=booking.tax_paise, total_paise=booking.total_paise,
                fee_percent=settings.convenience_fee_percent, tax_percent=settings.tax_percent,
                created_at=booking.created_at, seconds_left=seconds_left,
                can_cancel=(
                    status == BookingStatus.CONFIRMED
                    and show.status != ShowStatus.CANCELLED
                    and now < cancel_by(show)
                ),
                cancel_by=cancel_by(show), refund_paise=refunds.get(booking.id),
                cancelled_at=booking.cancelled_at,
            )
        )  # fmt: skip
    return result
