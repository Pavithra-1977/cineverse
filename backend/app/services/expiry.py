"""Unpaid bookings stop counting the moment their hold ends.

Nothing has to run on a timer for that: every check compares expires_at with the clock.
Tidying up old rows happens only where they would be in the way.
"""

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, BookingSeat, BookingStatus


def still_counts():
    """Paid and cancelled bookings, and unpaid ones that still have time left."""
    return or_(
        Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.CANCELLED]),
        (Booking.status == BookingStatus.PENDING) & (Booking.expires_at > func.now()),
    )


async def expire(db: AsyncSession, *where) -> None:
    """Marks unpaid bookings as expired and lets go of their seats."""
    ids = list(
        await db.scalars(
            select(Booking.id)
            .where(Booking.status == BookingStatus.PENDING, *where)
            .with_for_update()
        )
    )
    if ids:
        await db.execute(delete(BookingSeat).where(BookingSeat.booking_id.in_(ids)))
        await db.execute(
            update(Booking).where(Booking.id.in_(ids)).values(status=BookingStatus.EXPIRED)
        )


async def expire_unpaid(db: AsyncSession, *where) -> None:
    await expire(db, Booking.expires_at <= func.now(), *where)
