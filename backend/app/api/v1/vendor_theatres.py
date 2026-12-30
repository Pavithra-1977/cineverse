"""Vendors manage theatres, screens, seat layouts and each theatre's movie list."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import delete, exists, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import ApprovedVendor
from app.models import (
    Booking,
    City,
    Movie,
    Screen,
    Seat,
    SeatCategory,
    Show,
    ShowPrice,
    Theatre,
    TheatreMovie,
)
from app.schemas.vendor import (
    Created,
    Layout,
    LayoutRow,
    MovieRef,
    ScreenDetail,
    ScreenIn,
    ScreenOut,
    ScreenUpdate,
    TheatreIn,
    TheatreOut,
    TheatreSummary,
    TheatreUpdate,
)
from app.services.expiry import expire_unpaid
from app.services.owned import UPCOMING, missing, own_screen, own_theatre, screen_has_bookings
from app.services.ranking import distance_km

router = APIRouter(prefix="/vendor", tags=["Vendor theatres"])
Db = Annotated[AsyncSession, Depends(get_db)]
MAX_KM_FROM_CITY = 100


async def check_position(db: AsyncSession, city_id: uuid.UUID, latitude, longitude) -> None:
    """Catches swapped or mistyped map positions, which would spoil "near you" results."""
    city = await db.get(City, city_id)
    if city is None:
        raise AppError(422, "INVALID_INPUT", "Choose a city from the list.")
    away = distance_km(*map(float, (city.latitude, city.longitude, latitude, longitude)))
    if away > MAX_KM_FROM_CITY:
        raise AppError(
            422, "INVALID_POSITION", f"That map position is {away:,.0f} km from {city.name}."
        )


async def screens_of(db: AsyncSession, *where) -> list[ScreenOut]:
    seats = (
        select(
            Seat.screen_id,
            func.count().label("total"),
            func.array_agg(Seat.category.distinct()).label("categories"),
        )
        .group_by(Seat.screen_id)
        .subquery()
    )
    rows = await db.execute(
        select(Screen, seats.c.total, seats.c.categories)
        .outerjoin(seats, seats.c.screen_id == Screen.id)
        .where(*where)
        .order_by(Screen.name)
    )
    return [
        ScreenOut(
            id=screen.id,
            name=screen.name,
            screen_type=screen.screen_type,
            seat_count=total or 0,
            categories=[item for item in SeatCategory if item in (categories or [])],
        )
        for screen, total, categories in rows
    ]


@router.get("/theatres")
async def list_theatres(vendor: ApprovedVendor, db: Db) -> list[TheatreSummary]:
    screens = select(func.count(Screen.id)).where(Screen.theatre_id == Theatre.id).scalar_subquery()
    shows = (
        select(func.count(Show.id))
        .join(Screen)
        .where(Screen.theatre_id == Theatre.id, *UPCOMING)
        .correlate(Theatre)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(Theatre, City.name, screens, shows)
        .join(City)
        .where(Theatre.vendor_id == vendor.id)
        .order_by(Theatre.name)
    )
    return [
        TheatreSummary(
            id=item.id, name=item.name, city=city, address=item.address,
            is_active=item.is_active, screens=screen_count, upcoming_shows=show_count,
        )
        for item, city, screen_count, show_count in rows
    ]  # fmt: skip


@router.post("/theatres", status_code=201)
async def add_theatre(body: TheatreIn, vendor: ApprovedVendor, db: Db) -> Created:
    await check_position(db, body.city_id, body.latitude, body.longitude)
    theatre = Theatre(id=uuid.uuid4(), vendor_id=vendor.id, **body.model_dump())
    db.add(theatre)
    await db.commit()
    return Created(id=theatre.id)


@router.get("/theatres/{theatre_id}")
async def read_theatre(theatre_id: uuid.UUID, vendor: ApprovedVendor, db: Db) -> TheatreOut:
    theatre = await own_theatre(db, vendor, theatre_id)
    city = await db.get_one(City, theatre.city_id)
    movies = await db.scalars(
        select(Movie)
        .join(TheatreMovie, TheatreMovie.movie_id == Movie.id)
        .where(TheatreMovie.theatre_id == theatre.id)
        .order_by(Movie.title)
    )
    return TheatreOut(
        id=theatre.id,
        name=theatre.name,
        city_id=city.id,
        city=city.name,
        address=theatre.address,
        latitude=float(theatre.latitude),
        longitude=float(theatre.longitude),
        facilities=theatre.facilities,
        is_active=theatre.is_active,
        screens=await screens_of(db, Screen.theatre_id == theatre.id),
        movies=[MovieRef.model_validate(movie) for movie in movies],
    )


@router.patch("/theatres/{theatre_id}", status_code=204)
async def edit_theatre(
    theatre_id: uuid.UUID, body: TheatreUpdate, vendor: ApprovedVendor, db: Db
) -> None:
    theatre = await own_theatre(db, vendor, theatre_id, lock=True)
    values = body.model_dump(exclude_none=True)
    if values.get("is_active") is False and await db.scalar(
        select(
            exists().where(Show.screen_id == Screen.id, Screen.theatre_id == theatre.id, *UPCOMING)
        )
    ):
        raise AppError(409, "HAS_SHOWS", "Cancel this theatre's upcoming shows before closing it.")
    for name, value in values.items():
        setattr(theatre, name, value)
    if values.keys() & {"city_id", "latitude", "longitude"}:
        with db.no_autoflush:
            await check_position(db, theatre.city_id, theatre.latitude, theatre.longitude)
    await db.commit()


@router.put("/theatres/{theatre_id}/movies/{movie_id}", status_code=204)
async def list_movie(
    theatre_id: uuid.UUID, movie_id: uuid.UUID, vendor: ApprovedVendor, db: Db
) -> None:
    await own_theatre(db, vendor, theatre_id)
    if await db.get(Movie, movie_id) is None:
        raise missing("Movie")
    await db.execute(
        pg_insert(TheatreMovie)
        .values(theatre_id=theatre_id, movie_id=movie_id)
        .on_conflict_do_nothing()
    )
    await db.commit()


@router.delete("/theatres/{theatre_id}/movies/{movie_id}", status_code=204)
async def unlist_movie(
    theatre_id: uuid.UUID, movie_id: uuid.UUID, vendor: ApprovedVendor, db: Db
) -> None:
    await own_theatre(db, vendor, theatre_id, lock=True)
    if await db.scalar(
        select(
            exists().where(
                Show.screen_id == Screen.id,
                Screen.theatre_id == theatre_id,
                Show.movie_id == movie_id,
                *UPCOMING,
            )
        )
    ):
        raise AppError(409, "HAS_SHOWS", "This movie has upcoming shows here. Cancel them first.")
    await db.execute(
        delete(TheatreMovie).where(
            TheatreMovie.theatre_id == theatre_id, TheatreMovie.movie_id == movie_id
        )
    )
    await db.commit()


async def save_screen(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError as exc:
        if "uq_screens_theatre_id_name" not in str(exc.orig):
            raise
        raise AppError(409, "NAME_TAKEN", "This theatre has a screen by that name.") from exc


@router.post("/theatres/{theatre_id}/screens", status_code=201)
async def add_screen(
    theatre_id: uuid.UUID, body: ScreenIn, vendor: ApprovedVendor, db: Db
) -> Created:
    await own_theatre(db, vendor, theatre_id)
    screen = Screen(
        id=uuid.uuid4(), theatre_id=theatre_id, row_count=1, column_count=1, **body.model_dump()
    )
    db.add(screen)
    await save_screen(db)
    return Created(id=screen.id)


@router.patch("/screens/{screen_id}", status_code=204)
async def edit_screen(
    screen_id: uuid.UUID, body: ScreenUpdate, vendor: ApprovedVendor, db: Db
) -> None:
    screen, _ = await own_screen(db, vendor, screen_id)
    for name, value in body.model_dump(exclude_none=True).items():
        setattr(screen, name, value)
    await save_screen(db)


@router.get("/screens/{screen_id}")
async def read_screen(screen_id: uuid.UUID, vendor: ApprovedVendor, db: Db) -> ScreenDetail:
    screen, theatre = await own_screen(db, vendor, screen_id)
    seats = list(await db.scalars(select(Seat).where(Seat.screen_id == screen.id)))
    rows: dict[int, LayoutRow] = {}
    for seat in sorted(seats, key=lambda item: (item.grid_row, item.grid_col)):
        row = rows.setdefault(
            seat.grid_row,
            LayoutRow(
                label=seat.row_label,
                category=SeatCategory(seat.category),
                cells=[False] * screen.column_count,
            ),
        )
        row.cells[seat.grid_col] = True
    [summary] = await screens_of(db, Screen.id == screen.id)
    return ScreenDetail(
        **summary.model_dump(),
        theatre_id=theatre.id,
        theatre_name=theatre.name,
        layout=[rows[key] for key in sorted(rows)],
        locked=await screen_has_bookings(db, screen.id),
    )


@router.put("/screens/{screen_id}/layout", status_code=204)
async def set_layout(screen_id: uuid.UUID, body: Layout, vendor: ApprovedVendor, db: Db) -> None:
    screen, _ = await own_screen(db, vendor, screen_id, lock=True)
    await expire_unpaid(db, Booking.show_id.in_(select(Show.id).where(Show.screen_id == screen.id)))
    if await screen_has_bookings(db, screen.id):
        raise AppError(
            409,
            "LAYOUT_LOCKED",
            "This screen has bookings, so its seats can't change. Add a new screen instead.",
        )
    # Every seat needs a price, so upcoming shows must already price each category used.
    used = {row.category for row in body.rows}
    priced = await db.execute(
        select(Show.id, func.array_agg(ShowPrice.category))
        .outerjoin(ShowPrice, ShowPrice.show_id == Show.id)
        .where(Show.screen_id == screen.id, *UPCOMING)
        .group_by(Show.id)
    )
    unpriced = {name for _, categories in priced for name in used - set(categories)}
    if unpriced:
        names = ", ".join(item.title() for item in SeatCategory if item in unpriced)
        raise AppError(
            409, "PRICES_MISSING", f"Upcoming shows here have no price for: {names}. "
            "Cancel those shows first, or use the same seat types.",
        )  # fmt: skip
    await db.execute(delete(Seat).where(Seat.screen_id == screen.id))
    seats = []
    for grid_row, row in enumerate(body.rows):
        number = 0
        for grid_col, is_seat in enumerate(row.cells):
            if is_seat:
                number += 1
                seats.append(
                    dict(
                        id=uuid.uuid4(), screen_id=screen.id, row_label=row.label,
                        seat_number=number, grid_row=grid_row, grid_col=grid_col,
                        category=row.category,
                    )
                )  # fmt: skip
    await db.execute(insert(Seat), seats)
    screen.row_count = len(body.rows)
    screen.column_count = len(body.rows[0].cells)
    await db.commit()
