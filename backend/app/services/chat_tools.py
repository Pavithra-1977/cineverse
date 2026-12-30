"""The chatbot's only three tools. They read the database and can't change it.

Each call runs in a PostgreSQL transaction marked READ ONLY, so even a mistake in this
file could not write anything. Every tool returns two things: facts for the model to
read, and cards for the website to show.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, time
from itertools import pairwise
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Time, cast, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.core.errors import AppError
from app.core.options import FORMATS, GENRES, LANGUAGES
from app.models import City, Movie, Screen, Show, Theatre, VendorProfile
from app.schemas.suggestions import MovieFound, SeatPrice, ShowCard, TheatreFound
from app.services import discovery as find
from app.services.seats import load_hall, seat_states
from app.services.shows import INDIA

MOST_RESULTS = 8  # the website shows a card for each, so keep it short
Genre = Literal["", *GENRES]
Language = Literal["", *LANGUAGES]
Format = Literal["", *FORMATS]
Card = MovieFound | ShowCard | TheatreFound


@dataclass
class Found:
    facts: dict
    cards: list[Card] = field(default_factory=list)


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


CityName = Annotated[
    str, Field(max_length=80, description="City name. Leave out to use the customer's own city.")
]
Words = Annotated[str, Field(max_length=100)]


class SearchMovies(ToolInput):
    """Finds movies in CineVerse by title, actor or director, genre, language or format.
    Returns each movie's id, details, rating and lowest ticket price in the city."""

    search: Words = Field("", description="Words from the title, or a person's name.")
    genre: Genre = ""
    language: Language = ""
    format: Format = ""
    section: Literal["showing", "upcoming", "all"] = Field(
        "showing", description="showing: on sale in the city. upcoming: not released yet."
    )
    city: CityName = ""


class GetShows(ToolInput):
    """Finds show times with their theatre, address, lowest price and seats left. With
    list set to theatres, returns the city's theatres and their addresses instead."""

    list: Literal["shows", "theatres"] = "shows"
    movie_id: uuid.UUID | None = Field(None, description="From search_movies.")
    movie: Words = Field("", description="Words from the title, if you don't have the id.")
    theatre: Words = Field("", description="Words from the theatre's name or address.")
    on: date | None = Field(None, description="Indian date. Leave out for the next day with shows.")
    after: time | None = Field(None, description="Only shows from this time, 24-hour, like 18:00.")
    before: time | None = Field(None, description="Only shows starting before this time.")
    language: Language = ""
    format: Format = ""
    sort: Literal["time", "price"] = "time"
    city: CityName = ""


class GetSeats(ToolInput):
    """Counts the seats free right now in one show, by seat type, with the price of each type
    and the most free seats side by side."""

    show_id: uuid.UUID = Field(description="From get_shows.")


def money(paise: int) -> str:
    return f"₹{paise / 100:,.2f}".removesuffix(".00")


def moment(when: datetime) -> dict:
    local = when.astimezone(INDIA)
    clock = local.strftime("%I:%M %p").lstrip("0")
    return {"date": f"{local:%A} {local.day} {local:%B %Y}", "time": clock}


class NoSuchCity(Exception):
    def __init__(self, cities: list[str]) -> None:
        self.cities = cities


async def city_for(db: AsyncSession, name: str, home: uuid.UUID | None) -> City:
    if name.strip():
        found = await db.scalar(select(City).where(func.lower(City.name) == name.strip().lower()))
    else:
        found = await db.get(City, home) if home else None
    if found is None:
        raise NoSuchCity(list(await db.scalars(select(City.name).order_by(City.name))))
    return found


async def search_movies(db: AsyncSession, home: uuid.UUID | None, ask: SearchMovies) -> Found:
    city = await city_for(db, ask.city, home)
    query = find.movie_query(ask.section, city.id, ask.search, ask.genre, ask.language, ask.format)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    movies = await db.scalars(
        query.order_by(Movie.release_date.desc(), Movie.title, Movie.id).limit(MOST_RESULTS)
    )
    movies = list(movies)
    cards = await find.movie_cards(db, movies, city.id)
    facts = [
        {
            "movie_id": str(card.id),
            "title": card.title,
            "about": movie.description[:200],
            "genres": card.genres,
            "languages": card.languages,
            "formats": card.formats,
            "age_rating": card.age_rating,
            "running_time": f"{card.duration_min} minutes "
            f"({card.duration_min // 60} h {card.duration_min % 60} min)",
            "release_date": str(card.release_date),
            "rating_out_of_5": card.rating,
            "reviews": card.reviews,
            "tickets_from": money(card.from_paise) if card.from_paise else "not on sale here",
        }
        for card, movie in zip(cards, movies, strict=True)
    ]
    return Found(
        {"city": city.name, "found": total, "movies": facts},
        [MovieFound(**card.model_dump()) for card in cards],
    )


async def list_theatres(db: AsyncSession, city: City, ask: GetShows) -> Found:
    query = (
        select(Theatre).join(VendorProfile).where(Theatre.city_id == city.id, *find.VISIBLE_THEATRE)
    )
    if ask.theatre.strip():
        query = query.where(theatre_like(ask.theatre))
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.scalars(query.order_by(Theatre.name, Theatre.id).limit(MOST_RESULTS))
    cards = (await find.theatre_cards(db, rows, find.origin_for(city, None, None))).values()
    facts = [
        {
            "theatre": card.name,
            "address": card.address,
            "facilities": card.facilities,
            "rating_out_of_5": card.rating,
            "km_from_city_centre": card.distance_km,
        }
        for card in cards
    ]
    return Found(
        {"city": city.name, "found": total, "theatres": facts},
        [TheatreFound(**card.model_dump()) for card in cards],
    )


def theatre_like(words: str):
    words = words.strip()
    return or_(
        Theatre.name.icontains(words, autoescape=True),
        Theatre.address.icontains(words, autoescape=True),
    )


async def get_shows(db: AsyncSession, home: uuid.UUID | None, ask: GetShows) -> Found:
    city = await city_for(db, ask.city, home)
    if ask.list == "theatres":
        return await list_theatres(db, city, ask)
    where = [Theatre.city_id == city.id, *find.ON_SALE]
    if ask.movie_id:
        where.append(Show.movie_id == ask.movie_id)
    elif ask.movie.strip():
        named = select(Movie.id).where(Movie.title.icontains(ask.movie.strip(), autoescape=True))
        where.append(Show.movie_id.in_(named))
    if ask.theatre.strip():
        where.append(theatre_like(ask.theatre))
    if ask.language:
        where.append(Show.language == ask.language)
    if ask.format:
        where.append(Show.format == ask.format)
    clock = cast(func.timezone("Asia/Kolkata", Show.starts_at), Time)
    if ask.after:
        where.append(clock >= ask.after)
    if ask.before:
        where.append(clock < ask.before)
    days = await find.show_dates(db, *where)
    day = ask.on or (days[0] if days else None)
    facts = {"city": city.name, "days_with_matching_shows": [str(item) for item in days[:10]]}
    if day is None:
        return Found({**facts, "found": 0, "shows": []})
    rows = list(
        await db.execute(
            find.join_places(select(Show, Screen, Theatre, Movie.title))
            .join(Movie, Movie.id == Show.movie_id)
            .where(*where, *find.on_day(day))
            .order_by(Show.starts_at, Show.id)
            .limit(200)
        )
    )
    places = {row[0].id: (row[2], row[3]) for row in rows}
    times = await find.show_times(db, [(row[0], row[1]) for row in rows])
    if ask.sort == "price":
        times.sort(key=lambda item: (item.from_paise, item.starts_at))
    cards = [
        ShowCard(
            id=item.id, movie_title=places[item.id][1], theatre_name=places[item.id][0].name,
            address=places[item.id][0].address, starts_at=item.starts_at, language=item.language,
            format=item.format, from_paise=item.from_paise, available=item.available,
        )
        for item in times[:MOST_RESULTS]
    ]  # fmt: skip
    shows = [
        {
            "show_id": str(card.id),
            "movie": card.movie_title,
            "theatre": card.theatre_name,
            "address": card.address,
            **moment(card.starts_at),
            "language": card.language,
            "format": card.format,
            "tickets_from": money(card.from_paise),
            "seats_not_sold": card.available,
        }
        for card in cards
    ]
    return Found({**facts, "day": str(day), "found": len(times), "shows": shows}, cards)


async def get_seats(db: AsyncSession, home: uuid.UUID | None, ask: GetSeats) -> Found:
    hall = await load_hall(db, ask.show_id)
    states, _ = await seat_states(db, ask.show_id)
    free = [seat for seat in hall.seats if str(seat.id) not in states] if hall.open else []
    run = longest = 1 if free else 0
    for left, right in pairwise(free):
        beside = left.grid_row == right.grid_row and left.grid_col + 1 == right.grid_col
        run = run + 1 if beside else 1
        longest = max(longest, run)
    categories = [
        SeatPrice(
            category=name, price_paise=price, available=sum(seat.category == name for seat in free)
        )
        for name, price in sorted(hall.prices.items(), key=lambda item: item[1])
        if any(seat.category == name for seat in hall.seats)
    ]
    if not categories:
        raise AppError(404, "NOT_FOUND", "This show has no seats on sale.")
    show = hall.show
    card = ShowCard(
        id=show.id, movie_title=hall.movie.title, theatre_name=hall.theatre.name,
        address=hall.theatre.address, starts_at=show.starts_at, language=show.language,
        format=show.format, from_paise=min(item.price_paise for item in categories),
        available=len(free), categories=categories,
    )  # fmt: skip
    facts = {
        "movie": card.movie_title,
        "theatre": card.theatre_name,
        **moment(card.starts_at),
        "ticket_sales": "open" if hall.open else "closed",
        "free_seats": card.available,
        "most_free_seats_side_by_side": longest,
        "seat_types": [
            {
                "type": item.category.value.title(),
                "price": money(item.price_paise),
                "free": item.available,
            }
            for item in categories
        ],
    }
    return Found(facts, [card])


TOOLS = {
    "search_movies": (SearchMovies, search_movies),
    "get_shows": (GetShows, get_shows),
    "get_seats": (GetSeats, get_seats),
}


def described(name: str) -> dict:
    shape = TOOLS[name][0]
    schema = shape.model_json_schema()
    schema.pop("description", None)
    return {
        "name": name,
        "description": " ".join((shape.__doc__ or "").split()),
        "input_schema": schema,
    }


@asynccontextmanager
async def read_only() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as db:
        await db.execute(text("SET TRANSACTION READ ONLY"))
        yield db


async def run_tool(name: str, given: object, home: uuid.UUID | None) -> tuple[Found, bool]:
    """Runs one tool. The second value says whether something was wrong with the request."""
    if name not in TOOLS:
        return Found({"error": "There is no such tool."}), True
    shape, work = TOOLS[name]
    try:
        ask = shape.model_validate(given)
        async with read_only() as db:
            return await work(db, home, ask), False
    except ValidationError as exc:
        wrong = [f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in exc.errors()]
        return Found({"error": "; ".join(wrong)}), True
    except NoSuchCity as exc:
        note = "CineVerse has no such city, or the customer hasn't chosen one."
        return Found({"error": note, "cities": exc.cities}), True
    except AppError as exc:
        return Found({"error": exc.message}), True
