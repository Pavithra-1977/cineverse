"""Booking, simulated payment, tickets, history and cancellation.

Every endpoint here works only on the caller's own bookings.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.seats import Customer
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import enforce_limit
from app.models import Booking, BookingStatus, Show
from app.schemas.api import Page
from app.schemas.bookings import BookingIn, BookingOut, PayIn, PayOut, TicketOut
from app.services import bookings as service

router = APIRouter(tags=["Bookings"])
Db = Annotated[AsyncSession, Depends(get_db)]
PAGE_SIZE = 10


async def shown(db: AsyncSession, booking: Booking) -> BookingOut:
    return (await service.bookings_out(db, [booking]))[0]


@router.post("/bookings", status_code=201)
async def start(body: BookingIn, user: Customer, db: Db) -> BookingOut:
    """Makes an unpaid booking from the seats this person is holding."""
    await enforce_limit("book", str(user.id), 30, 600)
    return await shown(db, await service.start_booking(db, user, body.show_id))


@router.get("/me/bookings")
async def my_bookings(
    user: Customer,
    db: Db,
    when: Literal["upcoming", "past"] = "upcoming",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> Page[BookingOut]:
    """Upcoming includes an unpaid booking with time left. Past includes cancelled ones."""
    confirmed = Booking.status == BookingStatus.CONFIRMED
    query = select(Booking).join(Show, Show.id == Booking.show_id).where(Booking.user_id == user.id)
    if when == "upcoming":
        unpaid = (Booking.status == BookingStatus.PENDING) & (Booking.expires_at > func.now())
        query = query.where(or_(confirmed & (Show.ends_at > func.now()), unpaid))
        order = (Show.starts_at, Booking.id)
    else:
        cancelled = (Booking.status == BookingStatus.CANCELLED) & Booking.confirmed_at.is_not(None)
        query = query.where(or_(confirmed & (Show.ends_at <= func.now()), cancelled))
        order = (Show.starts_at.desc(), Booking.id)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.scalars(query.order_by(*order).limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE))
    items = await service.bookings_out(db, list(rows))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get("/bookings/{booking_id}")
async def read(booking_id: uuid.UUID, user: Customer, db: Db) -> BookingOut:
    return await shown(db, await service.own_booking(db, user, booking_id))


@router.post("/bookings/{booking_id}/pay")
async def pay(booking_id: uuid.UUID, body: PayIn, user: Customer, db: Db) -> PayOut:
    """SIMULATED. The customer picks the outcome, and no money or card is involved."""
    await enforce_limit("pay", str(user.id), 30, 600)
    booking, paid = await service.pay(
        db, user, booking_id, body.request_key, body.outcome == "success"
    )
    return PayOut(paid=paid, booking=await shown(db, booking))


@router.get("/bookings/{booking_id}/ticket")
async def ticket(booking_id: uuid.UUID, user: Customer, db: Db) -> TicketOut:
    booking = await service.own_booking(db, user, booking_id)
    if booking.status != BookingStatus.CONFIRMED:
        raise AppError(409, "NO_TICKET", "Only a paid booking has a ticket.")
    return TicketOut(booking_code=booking.booking_code, qr_text=f"CINEVERSE:{booking.ticket_token}")


@router.post("/bookings/{booking_id}/cancel")
async def cancel(booking_id: uuid.UUID, user: Customer, db: Db) -> BookingOut:
    """Refunds the ticket price of a paid booking, or gives up an unpaid one."""
    return await shown(db, await service.cancel(db, user, booking_id))
