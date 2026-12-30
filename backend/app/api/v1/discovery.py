"""What anyone can browse without logging in: movies, theatres and show times."""

import json
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.models import City, Movie, MovieCredit, Screen, Show, Theatre, VendorProfile
from app.schemas.api import Page
from app.schemas.discovery import (
    MovieCard,
    MoviePage,
    MovieShows,
    MovieTimes,
    NearbyTheatres,
    RankedTheatre,
    ShowPage,
    ShowTime,
    TheatreCard,
    TheatrePage,
    TheatreShows,
    TheatreTimes,
)
from app.schemas.vendor import Credit
from app.services import discovery as find
from app.services.cache import cached
from app.services.owned import missing

router = APIRouter(tags=["Browse"])
Db = Annotated[AsyncSession, Depends(get_db)]
PageNumber = Annotated[int, Query(ge=1, le=10_000)]
Word = Annotated[str, Query(max_length=40)]
Search = Annotated[str, Query(max_length=100)]
Latitude = Annotated[float | None, Query(ge=-90, le=90)]
Longitude = Annotated[float | None, Query(ge=-180, le=180)]
MOVIES_PER_PAGE = 20
THEATRES_PER_PAGE = 20


async def city_or_404(db: AsyncSession, city_id: uuid.UUID) -> City:
    city = await db.get(City, city_id)
    if city is None:
        raise missing("City")
    return city


async def movie_or_404(db: AsyncSession, movie_id: uuid.UUID) -> Movie:
    movie = await db.get(Movie, movie_id)
    if movie is None:
        raise missing("Movie")
    return movie


async def theatre_or_404(db: AsyncSession, theatre_id: uuid.UUID) -> Theatre:
    theatre = await db.scalar(
        select(Theatre).join(VendorProfile).where(Theatre.id == theatre_id, *find.VISIBLE_THEATRE)
    )
    if theatre is None:
        raise missing("Theatre")
    return theatre


# ---------- movies ----------


@router.get("/movies", response_model=Page[MovieCard])
async def movies(
    db: Db,
    section: find.Section = "all",
    city_id: uuid.UUID | None = None,
    search: Search = "",
    genre: Word = "",
    language: Word = "",
    format: Word = "",
    page: PageNumber = 1,
) -> Response:
    async def read() -> Page[MovieCard]:
        query = find.movie_query(section, city_id, search, genre, language, format)
        total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
        order = Movie.release_date if section == "upcoming" else Movie.release_date.desc()
        rows = await db.scalars(
            query.order_by(order, Movie.title, Movie.id)
            .limit(MOVIES_PER_PAGE)
            .offset((page - 1) * MOVIES_PER_PAGE)
        )
        items = await find.movie_cards(db, rows, city_id)
        return Page(items=items, total=total, page=page, page_size=MOVIES_PER_PAGE)

    asked = json.dumps([section, str(city_id), search, genre, language, format, page])
    return await cached(Page[MovieCard], f"movies:{asked}", read)


@router.get("/movies/{movie_id}", response_model=MoviePage)
async def movie(movie_id: uuid.UUID, db: Db, city_id: uuid.UUID | None = None) -> Response:
    async def read() -> MoviePage:
        found = await movie_or_404(db, movie_id)
        [card] = await find.movie_cards(db, [found], city_id)
        credits = await db.scalars(
            select(MovieCredit)
            .where(MovieCredit.movie_id == found.id)
            .order_by(MovieCredit.position)
        )
        return MoviePage(
            **card.model_dump(),
            description=found.description,
            trailer_url=found.trailer_url,
            credits=[Credit.model_validate(credit, from_attributes=True) for credit in credits],
        )

    return await cached(MoviePage, f"movie:{movie_id}:{city_id}", read)


@router.get("/movies/{movie_id}/shows")
async def movie_shows(
    movie_id: uuid.UUID,
    city_id: uuid.UUID,
    db: Db,
    on: date | None = None,
    latitude: Latitude = None,
    longitude: Longitude = None,
) -> MovieShows:
    """Theatres showing a movie on one day, best first. Without a day, the soonest one."""
    city = await city_or_404(db, city_id)
    await movie_or_404(db, movie_id)
    origin = find.origin_for(city, latitude, longitude)
    here = (Show.movie_id == movie_id, Theatre.city_id == city.id)
    dates = await find.show_dates(db, *here)
    day = on or (dates[0] if dates else None)
    if day is None:
        return MovieShows(measured_from=origin.measured_from, dates=[], on=None, theatres=[])
    rows = await db.execute(
        find.join_places(select(Show, Screen, Theatre))
        .where(*here, *find.UPCOMING, *find.on_day(day))
        .order_by(Show.starts_at, Show.id)
    )
    candidates = await gather(db, rows, origin)
    ranked = {
        item.card.id: (points, why, price)
        for item, points, why, price in find.rank(candidates, origin)
    }
    theatres = []
    for item in candidates:
        # A theatre where everything is sold out or closed is still listed, but last.
        lowest = min(show.from_paise for show in item.shows)
        points, why, price = ranked.get(item.card.id, (0, "Nothing left to book here", lowest))
        theatres.append(
            TheatreTimes(
                **item.card.model_dump(),
                score=points,
                reason=why,
                from_paise=price,
                shows=item.shows,
            )
        )
    theatres.sort(key=lambda theatre: (-theatre.score, theatre.distance_km, theatre.name))
    return MovieShows(measured_from=origin.measured_from, dates=dates, on=day, theatres=theatres)


async def gather(db: AsyncSession, rows, origin: find.Origin) -> list[find.Candidate]:
    """Groups (show, screen, theatre) rows by theatre."""
    rows = list(rows)
    times = {
        time.id: time for time in await find.show_times(db, [(row[0], row[1]) for row in rows])
    }
    cards = await find.theatre_cards(db, {row[2].id: row[2] for row in rows}.values(), origin)
    groups: dict[uuid.UUID, find.Candidate] = {}
    for show, _, theatre in rows:
        if show.id in times:
            group = groups.setdefault(theatre.id, find.Candidate(cards[theatre.id], [], set()))
            group.shows.append(times[show.id])
            group.movies.add(show.movie_id)
    return list(groups.values())


# ---------- theatres ----------


@router.get("/theatres")
async def theatres(
    city_id: uuid.UUID,
    db: Db,
    search: Search = "",
    facility: Word = "",
    page: PageNumber = 1,
) -> Page[TheatreCard]:
    city = await city_or_404(db, city_id)
    query = (
        select(Theatre).join(VendorProfile).where(Theatre.city_id == city.id, *find.VISIBLE_THEATRE)
    )
    if words := search.strip():
        query = query.where(
            or_(
                Theatre.name.icontains(words, autoescape=True),
                Theatre.address.icontains(words, autoescape=True),
            )
        )
    if facility:
        query = query.where(Theatre.facilities.contains([facility]))
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.scalars(
        query.order_by(Theatre.name, Theatre.id)
        .limit(THEATRES_PER_PAGE)
        .offset((page - 1) * THEATRES_PER_PAGE)
    )
    cards = await find.theatre_cards(db, rows, find.origin_for(city, None, None))
    return Page(items=list(cards.values()), total=total, page=page, page_size=THEATRES_PER_PAGE)


@router.get("/theatres/recommended", response_model=NearbyTheatres)
async def best_theatres(
    city_id: uuid.UUID,
    db: Db,
    latitude: Latitude = None,
    longitude: Longitude = None,
    movie_id: uuid.UUID | None = None,
    genre: Word = "",
    language: Word = "",
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> Response:
    """The best theatres near a position, or near the city centre, over the next 7 days.

    The position is used for this one answer. It is never saved or logged.
    """

    async def read() -> NearbyTheatres:
        city = await city_or_404(db, city_id)
        origin = find.origin_for(city, latitude, longitude)
        query = (
            find.join_places(select(Show, Screen, Theatre))
            .join(Movie, Movie.id == Show.movie_id)
            .where(
                Theatre.city_id == city.id,
                Show.starts_at < func.now() + timedelta(days=7),
                *find.ON_SALE,
            )
        )
        if movie_id:
            query = query.where(Show.movie_id == movie_id)
        if genre:
            query = query.where(Movie.genres.contains([genre]))
        if language:
            query = query.where(Show.language == language)
        candidates = await gather(db, await db.execute(query), origin)
        ranked = find.rank(candidates, origin, f" in {language}" if language else "")
        items = [
            RankedTheatre(**item.card.model_dump(), score=points, reason=why, from_paise=price)
            for item, points, why, price in ranked[:limit]
        ]
        return NearbyTheatres(measured_from=origin.measured_from, items=items)

    if latitude is not None or longitude is not None:
        return JSONResponse((await read()).model_dump(mode="json"))
    asked = json.dumps([str(city_id), str(movie_id), genre, language, limit])
    return await cached(NearbyTheatres, f"best:{asked}", read)


@router.get("/theatres/{theatre_id}")
async def theatre(theatre_id: uuid.UUID, db: Db) -> TheatrePage:
    found = await theatre_or_404(db, theatre_id)
    city = await db.get_one(City, found.city_id)
    cards = await find.theatre_cards(db, [found], find.origin_for(city, None, None))
    screens = await db.scalars(
        select(Screen).where(Screen.theatre_id == found.id).order_by(Screen.name)
    )
    return TheatrePage(
        **cards[found.id].model_dump(),
        city_id=city.id,
        latitude=float(found.latitude),
        longitude=float(found.longitude),
        screens=[f"{screen.name}, {screen.screen_type}" for screen in screens],
    )


@router.get("/theatres/{theatre_id}/shows")
async def theatre_shows(theatre_id: uuid.UUID, db: Db, on: date | None = None) -> TheatreShows:
    """Everything showing at one theatre on one day. Without a day, the soonest one."""
    found = await theatre_or_404(db, theatre_id)
    dates = await find.show_dates(db, Theatre.id == found.id)
    day = on or (dates[0] if dates else None)
    if day is None:
        return TheatreShows(dates=[], on=None, movies=[])
    rows = list(
        await db.execute(
            find.join_places(select(Show, Screen))
            .where(Theatre.id == found.id, *find.UPCOMING, *find.on_day(day))
            .order_by(Show.starts_at, Show.id)
        )
    )
    movie_of = {show.id: show.movie_id for show, _ in rows}
    groups: dict[uuid.UUID, list[ShowTime]] = defaultdict(list)
    for time in await find.show_times(db, rows):
        groups[movie_of[time.id]].append(time)
    playing = await db.scalars(select(Movie).where(Movie.id.in_(groups)).order_by(Movie.title))
    cards = await find.movie_cards(db, playing, found.city_id)
    return TheatreShows(
        dates=dates, on=day, movies=[MovieTimes(movie=c, shows=groups[c.id]) for c in cards]
    )


@router.get("/shows/{show_id}")
async def show(show_id: uuid.UUID, db: Db) -> ShowPage:
    row = (
        await db.execute(
            find.join_places(select(Show, Screen, Theatre)).where(
                Show.id == show_id, *find.UPCOMING
            )
        )
    ).first()
    times = await find.show_times(db, [(row[0], row[1])]) if row else []
    if not times:
        raise AppError(404, "NOT_FOUND", "This show has started, been cancelled or doesn't exist.")
    found, _, place = row
    [card] = await find.movie_cards(db, [await db.get_one(Movie, found.movie_id)], place.city_id)
    return ShowPage(
        **times[0].model_dump(),
        ends_at=found.ends_at,
        movie=card,
        theatre_id=place.id,
        theatre_name=place.name,
        address=place.address,
    )
