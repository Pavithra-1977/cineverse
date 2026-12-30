"""Finds a vendor's own records.

Every vendor endpoint goes through these. Another vendor's record gives the same
"not found" as a missing one, so nobody can even learn that it exists.
"""

import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Booking, Screen, Show, ShowStatus, Theatre, VendorProfile
from app.services.expiry import still_counts

NOT_CANCELLED = Show.status != ShowStatus.CANCELLED
UPCOMING = (Show.starts_at > func.now(), NOT_CANCELLED)


def missing(what: str) -> AppError:
    return AppError(404, "NOT_FOUND", f"{what} not found.")


async def own_theatre(
    db: AsyncSession, vendor: VendorProfile, theatre_id: uuid.UUID, lock: bool = False
) -> Theatre:
    query = select(Theatre).where(Theatre.id == theatre_id, Theatre.vendor_id == vendor.id)
    theatre = await db.scalar(query.with_for_update() if lock else query)
    if theatre is None:
        raise missing("Theatre")
    return theatre


async def own_screen(
    db: AsyncSession, vendor: VendorProfile, screen_id: uuid.UUID, lock: bool = False
) -> tuple[Screen, Theatre]:
    query = (
        select(Screen, Theatre)
        .join(Theatre)
        .where(Screen.id == screen_id, Theatre.vendor_id == vendor.id)
    )
    # Locking makes layout changes, scheduling and closing a theatre take turns.
    row = (await db.execute(query.with_for_update(of=[Screen, Theatre]) if lock else query)).first()
    if row is None:
        raise missing("Screen")
    return row[0], row[1]


async def own_show(
    db: AsyncSession, vendor: VendorProfile, show_id: uuid.UUID, lock: bool = False
) -> Show:
    query = (
        select(Show)
        .join(Screen)
        .join(Theatre)
        .where(Show.id == show_id, Theatre.vendor_id == vendor.id)
    )
    show = await db.scalar(query.with_for_update(of=Show) if lock else query)
    if show is None:
        raise missing("Show")
    return show


async def screen_has_bookings(db: AsyncSession, screen_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(
                exists().where(
                    Booking.show_id == Show.id, Show.screen_id == screen_id, still_counts()
                )
            )
        )
    )


async def show_has_bookings(db: AsyncSession, show_id: uuid.UUID) -> bool:
    return bool(await db.scalar(select(exists().where(Booking.show_id == show_id, still_counts()))))
