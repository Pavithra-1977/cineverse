"""Vendors schedule shows, set prices, open or close sales, and cancel."""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import ApprovedVendor, CurrentUser
from app.models import (
    BookingSeat,
    Movie,
    Screen,
    Seat,
    SeatCategory,
    SeatSaleStatus,
    Show,
    ShowPrice,
    ShowStatus,
    Theatre,
    TheatreMovie,
)
from app.schemas.api import Page
from app.schemas.vendor import (
    AvailabilityIn,
    CreatedShows,
    PricesIn,
    ShowDetail,
    ShowIn,
    ShowOut,
    ShowUpdate,
)
from app.services import shows as rules
from app.services.live import hub
from app.services.owned import missing, own_screen, own_show, show_has_bookings

router = APIRouter(prefix="/vendor/shows", tags=["Vendor shows"])
Db = Annotated[AsyncSession, Depends(get_db)]
PAGE_SIZE = 30


async def shows_out(db: AsyncSession, query) -> list[ShowOut]:
    seats = select(func.count(Seat.id)).where(Seat.screen_id == Show.screen_id).scalar_subquery()
    sold = (
        select(func.count(BookingSeat.id))
        .where(BookingSeat.show_id == Show.id, BookingSeat.status == SeatSaleStatus.CONFIRMED)
        .scalar_subquery()
    )
    rows = (await db.execute(query.add_columns(seats, sold))).all()
    prices: dict[uuid.UUID, dict[str, int]] = {row[0].id: {} for row in rows}
    for price in await db.scalars(select(ShowPrice).where(ShowPrice.show_id.in_(prices))):
        prices[price.show_id][price.category] = price.price_paise
    return [
        ShowOut(
            id=show.id, movie_id=show.movie_id, movie_title=title,
            theatre_id=theatre.id, theatre_name=theatre.name,
            screen_id=screen.id, screen_name=screen.name,
            language=show.language, format=show.format,
            starts_at=show.starts_at, ends_at=show.ends_at, status=show.status,
            prices={k: prices[show.id][k] for k in SeatCategory if k in prices[show.id]},
            seats=seat_count, sold=sold_count,
        )
        for show, title, screen, theatre, seat_count, sold_count in rows
    ]  # fmt: skip


def base_query(vendor):
    return (
        select(Show, Movie.title, Screen, Theatre)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Screen.theatre_id)
        .where(Theatre.vendor_id == vendor.id)
    )


@router.get("")
async def list_shows(
    vendor: ApprovedVendor,
    db: Db,
    theatre_id: uuid.UUID | None = None,
    on: date | None = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> Page[ShowOut]:
    """Upcoming shows, or every show on one Indian calendar day."""
    query = base_query(vendor)
    if theatre_id:
        query = query.where(Theatre.id == theatre_id)
    if on:
        start = datetime.combine(on, time(), rules.INDIA)
        query = query.where(Show.starts_at >= start, Show.starts_at < start + timedelta(days=1))
    else:
        query = query.where(Show.ends_at > func.now())
    total = (
        await db.scalar(
            select(func.count()).select_from(query.with_only_columns(Show.id).subquery())
        )
        or 0
    )
    query = query.order_by(Show.starts_at, Show.id).limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)
    return Page(items=await shows_out(db, query), total=total, page=page, page_size=PAGE_SIZE)


async def save(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError as exc:
        if "ex_shows_no_screen_overlap" not in str(exc.orig):
            raise
        raise AppError(409, "SCREEN_BUSY", "Another show already uses that time.") from exc


@router.post("", status_code=201)
async def add_shows(body: ShowIn, vendor: ApprovedVendor, db: Db) -> CreatedShows:
    screen, theatre = await own_screen(db, vendor, body.screen_id, lock=True)
    if not theatre.is_active:
        raise AppError(409, "THEATRE_CLOSED", "Reopen this theatre before scheduling shows.")
    movie = await db.scalar(
        select(Movie).where(Movie.id == body.movie_id).with_for_update(read=True)
    )
    if movie is None:
        raise missing("Movie")
    listed = exists().where(
        TheatreMovie.theatre_id == theatre.id, TheatreMovie.movie_id == movie.id
    )
    if not await db.scalar(select(listed)):
        raise AppError(409, "NOT_LISTED", f"Add {movie.title} to {theatre.name}'s movies first.")
    rules.check_details(movie, body.language, body.format)
    await rules.check_prices(db, screen.id, body.prices)
    times = rules.show_times(movie, body.starts_at, body.days)
    await rules.refuse_overlap(db, screen.id, times)

    created = [
        Show(
            id=uuid.uuid4(), movie_id=movie.id, screen_id=screen.id, language=body.language,
            format=body.format, starts_at=start, ends_at=end,
        )
        for start, end in times
    ]  # fmt: skip
    db.add_all(created)
    await db.flush()
    for show in created:
        db.add_all(rules.price_rows(show.id, body.prices))
    await save(db)
    return CreatedShows(ids=[show.id for show in created])


@router.get("/{show_id}")
async def read_show(show_id: uuid.UUID, vendor: ApprovedVendor, db: Db) -> ShowDetail:
    found = await shows_out(db, base_query(vendor).where(Show.id == show_id))
    if not found:
        raise missing("Show")
    movie = await db.get_one(Movie, found[0].movie_id)
    return ShowDetail(
        **found[0].model_dump(),
        has_bookings=await show_has_bookings(db, show_id),
        movie_languages=movie.languages,
        movie_formats=movie.formats,
    )


@router.patch("/{show_id}", status_code=204)
async def edit_show(show_id: uuid.UUID, body: ShowUpdate, vendor: ApprovedVendor, db: Db) -> None:
    show = await own_show(db, vendor, show_id, lock=True)
    rules.refuse_finished(show)
    if await show_has_bookings(db, show.id):
        raise AppError(
            409, "HAS_BOOKINGS", "People have booked this show. Cancel it and schedule a new one."
        )
    movie = await db.get_one(Movie, show.movie_id)
    show.language = body.language or show.language
    show.format = body.format or show.format
    rules.check_details(movie, show.language, show.format)
    if body.starts_at:
        [(start, end)] = rules.show_times(movie, body.starts_at)
        with db.no_autoflush:
            await rules.refuse_overlap(db, show.screen_id, [(start, end)], ignore=show.id)
        show.starts_at, show.ends_at = start, end
    await save(db)
    await hub.announce(show_id)


@router.put("/{show_id}/prices", status_code=204)
async def set_prices(show_id: uuid.UUID, body: PricesIn, vendor: ApprovedVendor, db: Db) -> None:
    """Affects new bookings only, because each booking keeps the price it was made at."""
    show = await own_show(db, vendor, show_id, lock=True)
    rules.refuse_finished(show)
    await rules.check_prices(db, show.screen_id, body.prices)
    await db.execute(delete(ShowPrice).where(ShowPrice.show_id == show.id))
    db.add_all(rules.price_rows(show.id, body.prices))
    await db.commit()
    await hub.announce(show_id)


@router.patch("/{show_id}/availability", status_code=204)
async def set_availability(
    show_id: uuid.UUID, body: AvailabilityIn, vendor: ApprovedVendor, db: Db
) -> None:
    show = await own_show(db, vendor, show_id, lock=True)
    rules.refuse_finished(show)
    show.status = ShowStatus.SCHEDULED if body.open else ShowStatus.CLOSED
    await db.commit()
    await hub.announce(show_id)


@router.post("/{show_id}/cancel", status_code=204)
async def cancel(show_id: uuid.UUID, vendor: ApprovedVendor, user: CurrentUser, db: Db) -> None:
    show = await own_show(db, vendor, show_id, lock=True)
    await rules.cancel_show(db, show, user)
    await db.commit()
    await hub.announce(show_id)
