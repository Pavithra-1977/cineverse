"""Finds what customers can see: open theatres of approved vendors, and their shows."""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

from sqlalchemy import Date, Select, cast, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    BookingSeat,
    City,
    Movie,
    MovieCredit,
    MovieReview,
    Screen,
    Seat,
    SeatCategory,
    SeatSaleStatus,
    Show,
    ShowPrice,
    ShowStatus,
    Theatre,
    TheatreReview,
    VendorProfile,
    VendorStatus,
)
from app.schemas.discovery import CategoryOut, MovieCard, ShowTime, TheatreCard
from app.services.ranking import Facts, distance_km, reason, score
from app.services.shows import INDIA
from app.services.storage import poster_url

Section = Literal["showing", "upcoming", "all"]
# A suspended vendor's theatres disappear from every page at once.
VISIBLE_THEATRE = (Theatre.is_active, VendorProfile.status == VendorStatus.APPROVED)
UPCOMING = (Show.starts_at > func.now(), Show.status != ShowStatus.CANCELLED)
ON_SALE = (Show.starts_at > func.now(), Show.status == ShowStatus.SCHEDULED)
# Beyond this, someone is planning a trip, so we measure from the city centre instead.
SAME_AREA_KM = 100


def today() -> date:
    return datetime.now(INDIA).date()


def join_places(query: Select) -> Select:
    """Adds the screen, theatre and vendor to a query about shows."""
    return (
        query.join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Screen.theatre_id)
        .join(VendorProfile, VendorProfile.id == Theatre.vendor_id)
        .where(*VISIBLE_THEATRE)
    )


def on_day(day: date) -> tuple:
    start = datetime.combine(day, time(), INDIA)
    return Show.starts_at >= start, Show.starts_at < start + timedelta(days=1)


async def show_dates(db: AsyncSession, *where) -> list[date]:
    """The Indian dates that have upcoming shows, soonest first."""
    day = cast(func.timezone("Asia/Kolkata", Show.starts_at), Date)
    query = join_places(select(day).select_from(Show)).where(*UPCOMING, *where)
    return list(await db.scalars(query.distinct().order_by(day).limit(30)))


# ---------- movies ----------


async def movie_cards(
    db: AsyncSession, movies: Iterable[Movie], city_id: uuid.UUID | None
) -> list[MovieCard]:
    movies = list(movies)
    ids = [movie.id for movie in movies]
    ratings = {
        row.movie_id: (float(row.average), row.total)
        for row in await db.execute(
            select(
                MovieReview.movie_id,
                func.avg(MovieReview.rating).label("average"),
                func.count().label("total"),
            )
            .where(MovieReview.movie_id.in_(ids))
            .group_by(MovieReview.movie_id)
        )
    }
    # Only prices for seat types the screen really has.
    has_seats = exists().where(
        Seat.screen_id == Show.screen_id, Seat.category == ShowPrice.category
    )
    lowest = join_places(
        select(Show.movie_id, func.min(ShowPrice.price_paise)).join(
            ShowPrice, ShowPrice.show_id == Show.id
        )
    ).where(Show.movie_id.in_(ids), has_seats, *ON_SALE)
    if city_id:
        lowest = lowest.where(Theatre.city_id == city_id)
    prices = {movie: price for movie, price in await db.execute(lowest.group_by(Show.movie_id))}
    cards = []
    for movie in movies:
        average, total = ratings.get(movie.id, (None, 0))
        cards.append(
            MovieCard(
                id=movie.id, title=movie.title, poster_url=poster_url(movie.poster_path),
                age_rating=movie.age_rating, duration_min=movie.duration_min,
                release_date=movie.release_date, genres=movie.genres, languages=movie.languages,
                formats=movie.formats, rating=average and round(average, 1), reviews=total,
                from_paise=prices.get(movie.id),
            )
        )  # fmt: skip
    return cards


def shown_in(city_id: uuid.UUID | None, *where):
    """True for movies with a show on sale, in one city or anywhere."""
    query = join_places(select(Show.id)).where(Show.movie_id == Movie.id, *ON_SALE, *where)
    if city_id:
        query = query.where(Theatre.city_id == city_id)
    return query.correlate(Movie).exists()


def from_trusted_source():
    """Hides movies added by a vendor who has since been suspended."""
    return or_(
        Movie.created_by_vendor_id.is_(None),
        exists()
        .where(
            VendorProfile.id == Movie.created_by_vendor_id,
            VendorProfile.status == VendorStatus.APPROVED,
        )
        .correlate(Movie),
    )


def movie_query(
    section: Section,
    city_id: uuid.UUID | None = None,
    search: str = "",
    genre: str = "",
    language: str = "",
    format: str = "",
) -> Select:
    query = select(Movie).where(from_trusted_source())
    if section == "showing":
        # Someone who picks Hindi wants a Hindi show here, not a movie that exists in Hindi.
        show = []
        if language:
            show.append(Show.language == language)
        if format:
            show.append(Show.format == format)
        query = query.where(Movie.release_date <= today(), shown_in(city_id, *show))
    else:
        if section == "upcoming":
            query = query.where(Movie.release_date > today())
        if language:
            query = query.where(Movie.languages.contains([language]))
        if format:
            query = query.where(Movie.formats.contains([format]))
    if genre:
        query = query.where(Movie.genres.contains([genre]))
    if words := search.strip():
        query = query.where(
            or_(
                Movie.title.icontains(words, autoescape=True),
                exists().where(
                    MovieCredit.movie_id == Movie.id,
                    MovieCredit.person_name.icontains(words, autoescape=True),
                ),
            )
        )
    return query


# ---------- show times ----------


async def show_times(db: AsyncSession, rows: Iterable[tuple[Show, Screen]]) -> list[ShowTime]:
    """Adds prices and seats left. A show without any priced seats is left out."""
    rows = list(rows)
    show_ids = [show.id for show, _ in rows]
    screen_ids = {screen.id for _, screen in rows}
    seats: dict[tuple, int] = {
        (screen, category): total
        for screen, category, total in await db.execute(
            select(Seat.screen_id, Seat.category, func.count())
            .where(Seat.screen_id.in_(screen_ids))
            .group_by(Seat.screen_id, Seat.category)
        )
    }
    sold: dict[tuple, int] = {
        (show, category): total
        for show, category, total in await db.execute(
            select(BookingSeat.show_id, BookingSeat.category, func.count())
            .where(
                BookingSeat.show_id.in_(show_ids), BookingSeat.status == SeatSaleStatus.CONFIRMED
            )
            .group_by(BookingSeat.show_id, BookingSeat.category)
        )
    }
    prices: dict[tuple, int] = {
        (price.show_id, price.category): price.price_paise
        for price in await db.scalars(select(ShowPrice).where(ShowPrice.show_id.in_(show_ids)))
    }
    times = []
    for show, screen in rows:
        categories = [
            CategoryOut(
                category=category,
                price_paise=prices[show.id, category],
                seats=seats[screen.id, category],
                available=seats[screen.id, category] - sold.get((show.id, category), 0),
            )
            for category in SeatCategory
            if (show.id, category) in prices and (screen.id, category) in seats
        ]
        if not categories:
            continue
        times.append(
            ShowTime(
                id=show.id, starts_at=show.starts_at, screen_name=screen.name,
                screen_type=screen.screen_type, language=show.language, format=show.format,
                open=show.status == ShowStatus.SCHEDULED,
                from_paise=min(item.price_paise for item in categories),
                seats=sum(item.seats for item in categories),
                available=sum(item.available for item in categories),
                categories=categories,
            )
        )  # fmt: skip
    return times


# ---------- theatres ----------


@dataclass
class Origin:
    """Where distances are measured from."""

    latitude: float
    longitude: float
    city: City
    is_visitor: bool

    @property
    def place(self) -> str:
        return "away" if self.is_visitor else f"from the centre of {self.city.name}"

    @property
    def measured_from(self) -> str:
        return "you" if self.is_visitor else "city"


def origin_for(city: City, latitude: float | None, longitude: float | None) -> Origin:
    centre = float(city.latitude), float(city.longitude)
    if latitude is not None and longitude is not None:
        if distance_km(latitude, longitude, *centre) <= SAME_AREA_KM:
            return Origin(latitude, longitude, city, True)
    return Origin(*centre, city, False)


async def theatre_cards(
    db: AsyncSession, theatres: Iterable[Theatre], origin: Origin
) -> dict[uuid.UUID, TheatreCard]:
    theatres = list(theatres)
    ratings = {
        row.theatre_id: (float(row.average), row.total)
        for row in await db.execute(
            select(
                TheatreReview.theatre_id,
                func.avg(TheatreReview.rating).label("average"),
                func.count().label("total"),
            )
            .where(TheatreReview.theatre_id.in_([theatre.id for theatre in theatres]))
            .group_by(TheatreReview.theatre_id)
        )
    }
    cards = {}
    for theatre in theatres:
        average, total = ratings.get(theatre.id, (None, 0))
        away = distance_km(
            origin.latitude, origin.longitude, float(theatre.latitude), float(theatre.longitude)
        )
        cards[theatre.id] = TheatreCard(
            id=theatre.id, name=theatre.name, address=theatre.address, city=origin.city.name,
            facilities=theatre.facilities, rating=average and round(average, 1), reviews=total,
            distance_km=round(away, 1),
        )  # fmt: skip
    return cards


@dataclass
class Candidate:
    card: TheatreCard
    shows: list[ShowTime]
    movies: set[uuid.UUID]


def rank(candidates: list[Candidate], origin: Origin, about: str = "") -> list[tuple]:
    """Best first, as (candidate, score, reason, lowest price).

    Only shows someone can still book count. about adds words such as " in Hindi".
    """
    usable = []
    for item in candidates:
        bookable = [show for show in item.shows if show.open and show.available > 0]
        if bookable:
            usable.append((item, bookable))
    cheapest = min((show.from_paise for _, shows in usable for show in shows), default=0)
    ranked = []
    for item, shows in usable:
        facts = Facts(
            distance=item.card.distance_km,
            rating=item.card.rating,
            reviews=item.card.reviews,
            shows=len(shows),
            price=min(show.from_paise for show in shows),
            share_left=sum(show.available for show in shows) / sum(show.seats for show in shows),
        )
        count, thing = (len(item.movies), "movie") if len(item.movies) > 1 else (len(shows), "show")
        showing = f"{count} {thing}{'' if count == 1 else 's'}{about}"
        why = reason(facts, origin.place, showing)
        ranked.append((item, score(facts, cheapest), why, facts.price))
    ranked.sort(key=lambda entry: (-entry[1], entry[0].card.distance_km, entry[0].card.name))
    return ranked
