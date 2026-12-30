"""The seat map, five-minute holds, best-seat suggestions and live updates."""

import asyncio
import math
import uuid
from collections.abc import Iterable
from typing import Annotated

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db, get_session_factory
from app.core.errors import AppError
from app.core.rate_limit import client_address, enforce_limit
from app.core.security import CurrentUser
from app.models import Booking, Role, Seat, SeatCategory, User
from app.schemas.seats import BestSeats, HeldSeat, HoldIn, HoldOut, SeatMap, SeatOut
from app.services.best_seats import Hall, Spot, explain, suggest
from app.services.expiry import expire
from app.services.holds import Held, get_holds, now_ms
from app.services.live import Viewer, hub
from app.services.seats import (
    HallView,
    booked_seats,
    hall_version,
    load_hall,
    refuse_closed,
    seat_states,
)

router = APIRouter(tags=["Seats"])
Db = Annotated[AsyncSession, Depends(get_db)]


async def get_customer(user: CurrentUser) -> User:
    if user.role != Role.USER:
        raise AppError(403, "NOT_ALLOWED", "Only customer accounts can book seats.")
    return user


Customer = Annotated[User, Depends(get_customer)]


def label(seat: Seat) -> str:
    return f"{seat.row_label}{seat.seat_number}"


def taken_error(hall: HallView, taken: Iterable[str]) -> AppError:
    taken = set(taken)
    names = ", ".join(label(seat) for seat in hall.seats if str(seat.id) in taken)
    word = "was" if len(taken) == 1 else "were"
    return AppError(
        409, "SEATS_TAKEN", f"{names} {word} just taken by someone else. Please choose again."
    )


@router.get("/shows/{show_id}/seats")
async def seat_map(show_id: uuid.UUID, db: Db) -> SeatMap:
    """Every seat with its price and state. Nobody is told who holds a seat."""
    hall = await load_hall(db, show_id)
    states, _ = await seat_states(db, show_id)
    settings = get_settings()
    return SeatMap(
        show_id=show_id, movie_id=hall.movie.id, movie_title=hall.movie.title,
        theatre_name=hall.theatre.name, screen_name=hall.screen.name,
        screen_type=hall.screen.screen_type, language=hall.show.language,
        format=hall.show.format, starts_at=hall.show.starts_at, open=hall.open,
        rows=hall.screen.row_count, columns=hall.screen.column_count,
        prices={
            category: hall.prices[category]
            for category in SeatCategory
            if any(seat.category == category for seat in hall.seats)
        },
        seats=[
            SeatOut(
                id=seat.id, row_label=seat.row_label, number=seat.seat_number,
                row=seat.grid_row, column=seat.grid_col, category=seat.category,
                state=states.get(str(seat.id), "AVAILABLE"),
            )
            for seat in hall.seats
        ],
        max_seats=settings.max_seats_per_booking, hold_seconds=settings.hold_seconds,
    )  # fmt: skip


@router.get("/shows/{show_id}/best-seats")
async def best_seats(
    show_id: uuid.UUID,
    db: Db,
    count: Annotated[int, Query(ge=1, le=get_settings().max_seats_per_booking)] = 2,
    category: SeatCategory | None = None,
) -> BestSeats:
    """Suggests seats without holding them. The customer can still choose any others."""
    hall = await load_hall(db, show_id)
    refuse_closed(hall)
    states, _ = await seat_states(db, show_id)
    free = [
        Spot(
            id=str(seat.id), row_label=seat.row_label, number=seat.seat_number,
            row=seat.grid_row, column=seat.grid_col, price_paise=hall.prices[seat.category],
        )
        for seat in hall.seats
        if str(seat.id) not in states and category in (None, seat.category)
    ]  # fmt: skip
    if len(free) < count:
        kind = f"{category.title()} " if category else ""
        left = f"only {len(free)}" if free else "no"
        seats = "seat" if len(free) == 1 else "seats"
        raise AppError(409, "NOT_ENOUGH_SEATS", f"There are {left} {kind}{seats} free right now.")
    shape = Hall(hall.screen.row_count, hall.screen.column_count)
    groups = suggest(shape, free, count)
    chosen = [spot for group in groups for spot in group]
    return BestSeats(
        seat_ids=[uuid.UUID(spot.id) for spot in chosen],
        labels=[spot.label for spot in chosen],
        together=len(groups) == 1,
        reason=explain(shape, groups),
        total_paise=sum(spot.price_paise for spot in chosen),
    )


def hold_out(hall: HallView, user: User, held: dict[str, Held]) -> HoldOut | None:
    mine = {seat: item for seat, item in held.items() if item.user_id == str(user.id)}
    seats = [
        HeldSeat(
            id=seat.id, label=label(seat), category=seat.category,
            price_paise=hall.prices[seat.category],
        )
        for seat in hall.seats
        if str(seat.id) in mine
    ]  # fmt: skip
    if not seats:
        return None
    ends = min(item.ends_ms for item in mine.values())
    return HoldOut(
        show_id=hall.show.id,
        seats=seats,
        total_paise=sum(seat.price_paise for seat in seats),
        seconds_left=max(0, math.ceil((ends - now_ms()) / 1000)),
    )


@router.post("/shows/{show_id}/holds")
async def hold_seats(show_id: uuid.UUID, body: HoldIn, user: Customer, db: Db) -> HoldOut:
    """Holds seats for five minutes, replacing any hold this person has on this show."""
    await enforce_limit("holds", str(user.id), 30, 600)
    settings = get_settings()
    if len(body.seat_ids) > settings.max_seats_per_booking:
        raise AppError(
            422, "TOO_MANY_SEATS", f"You can book up to {settings.max_seats_per_booking} seats."
        )
    hall = await load_hall(db, show_id)
    refuse_closed(hall)
    wanted = {str(seat) for seat in body.seat_ids}
    if wanted - {str(seat.id) for seat in hall.seats}:
        raise AppError(409, "SEATS_CHANGED", "The seats have changed. Please choose again.")
    if sold := wanted & await booked_seats(db, show_id):
        raise taken_error(hall, sold)
    holds = get_holds()
    if taken := await holds.take(show_id, user.id, wanted, settings.hold_seconds):
        raise taken_error(hall, taken)
    # Look again: someone may have finished booking between the check above and our hold.
    if sold := wanted & await booked_seats(db, show_id):
        await holds.release(show_id, user.id)
        await hub.announce(show_id)
        raise taken_error(hall, sold)
    await hub.announce(show_id)
    result = hold_out(hall, user, await holds.current(show_id))
    if result is None:
        raise AppError(410, "HOLD_EXPIRED", "Your hold has ended. Please choose again.")
    return result


@router.get("/shows/{show_id}/holds/mine")
async def my_hold(show_id: uuid.UUID, user: Customer, db: Db) -> HoldOut | None:
    hall = await load_hall(db, show_id)
    return hold_out(hall, user, await get_holds().current(show_id))


@router.delete("/shows/{show_id}/holds/mine", status_code=204)
async def release_hold(show_id: uuid.UUID, user: Customer, db: Db) -> None:
    await expire(db, Booking.show_id == show_id, Booking.user_id == user.id)
    await db.commit()
    if await get_holds().release(show_id, user.id):
        await hub.announce(show_id)


# ---------- live updates ----------


@router.websocket("/ws/shows/{show_id}")
async def live_seats(socket: WebSocket, show_id: uuid.UUID) -> None:
    """Seat states are public, like the seat map, so no login is needed here.

    There is deliberately no database dependency: it would keep a connection busy for as
    long as the page stays open.
    """
    origin = socket.headers.get("origin")
    if origin and origin not in get_settings().cors_origin_list:
        return await socket.close(1008)
    try:
        await enforce_limit("live", client_address(socket), 60, 60)
    except AppError:
        return await socket.close(1013)
    async with get_session_factory()() as db:
        exists = await hall_version(db, show_id) is not None
    if not exists or hub.full:
        return await socket.close(1013 if exists else 1008)
    await socket.accept()
    viewer = hub.join(show_id)
    jobs = [asyncio.create_task(send(socket, viewer)), asyncio.create_task(wait_closed(socket))]
    try:
        await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
    finally:
        hub.leave(show_id, viewer)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)


async def send(socket: WebSocket, viewer: Viewer) -> None:
    while (message := await viewer.messages.get()) is not None:
        await socket.send_json(message)
    await socket.close(1013)


async def wait_closed(socket: WebSocket) -> None:
    """Viewers have nothing to say. This only notices when they leave."""
    try:
        while True:
            await socket.receive_text()
    except (WebSocketDisconnect, KeyError, RuntimeError):
        return
