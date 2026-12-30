"""Suggests movies, using a formula that can explain itself. No AI is involved.

Weights: preferred genres 30, earlier bookings 25, languages 20, rating 15, formats 10.
"""

import uuid
from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Movie,
    Seat,
    SeatSaleStatus,
    Show,
    ShowPrice,
    Theatre,
    UserPreference,
)
from app.services.discovery import ON_SALE, from_trusted_source, join_places
from app.services.ranking import fair_rating

WEIGHTS = {"genres": 30, "history": 25, "languages": 20, "rating": 15, "formats": 10}
NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


@dataclass
class Taste:
    """What one customer chose in their profile, and what they booked before."""

    genres: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    formats: list[str] = field(default_factory=list)
    booked: set[uuid.UUID] = field(default_factory=set)
    booked_genres: Counter = field(default_factory=Counter)
    booked_languages: Counter = field(default_factory=Counter)

    @property
    def chosen(self) -> bool:
        return bool(self.genres or self.languages or self.formats)


@dataclass
class Option:
    """A movie someone can book in the city, with the languages and formats of its shows."""

    genres: list[str]
    languages: set[str] = field(default_factory=set)
    formats: set[str] = field(default_factory=set)
    rating: float | None = None
    reviews: int = 0


def overlap(chosen: list[str], offered) -> float:
    """1 when everything that could match does. Choosing many genres is no disadvantage."""
    shared = len(set(chosen) & set(offered))
    return shared / min(len(chosen), len(offered)) if shared else 0.0


def familiar(counts: Counter, offered, movies: int) -> tuple[float, str | None]:
    """The share of booked movies like this one, and the genre or language they had in common."""
    best = max(offered, key=lambda name: (counts[name], name), default=None)
    if best is None or not counts[best]:
        return 0.0, None
    return counts[best] / movies, best


def words(items: list[str]) -> str:
    return " and ".join(items)


def many(count: int, noun: str) -> str:
    number = NUMBERS[count] if count < len(NUMBERS) else str(count)
    return f"{number} {noun}{'' if count == 1 else 's'}"


def judge(option: Option, taste: Taste, city: str) -> tuple[int, str, bool]:
    """The score, the reason, and whether the reason is about this customer."""
    genre_share, genre = familiar(taste.booked_genres, option.genres, len(taste.booked))
    language_share, language = familiar(taste.booked_languages, option.languages, len(taste.booked))
    parts = {
        "genres": overlap(taste.genres, option.genres),
        "history": 0.6 * genre_share + 0.4 * language_share,
        "languages": 1.0 if set(taste.languages) & option.languages else 0.0,
        "rating": (fair_rating(option.rating, option.reviews) - 1) / 4,
        "formats": 1.0 if set(taste.formats) & option.formats else 0.0,
    }
    score = round(sum(WEIGHTS[name] * value for name, value in parts.items()))

    liked = [name for name in taste.genres if name in option.genres][:2]
    if not liked:
        liked = [name for name in taste.languages if name in option.languages][:2]
    if not liked:
        liked = [name for name in taste.formats if name in option.formats][:1]
    because = []
    if liked:
        because.append(f"you like {words(liked)}")
    if genre:
        because.append(f"you booked {many(taste.booked_genres[genre], f'{genre} movie')}")
    elif language:
        because.append(f"you booked {many(taste.booked_languages[language], f'{language} movie')}")
    rated = ""
    if option.rating is not None:
        people = "1 person" if option.reviews == 1 else f"{option.reviews} people"
        rated = f"Rated {option.rating:.1f} by {people}"
    if because:
        reason = "Because " + words(because).replace(" and you booked", " and booked", 1)
        return score, f"{reason}. {rated}" if rated else reason, True
    return score, rated or f"Showing now in {city}", False


async def taste_of(db: AsyncSession, user_id: uuid.UUID) -> Taste:
    chosen = await db.get(UserPreference, user_id)
    taste = Taste(chosen.genres, chosen.languages, chosen.formats) if chosen else Taste()
    rows = await db.execute(
        select(Movie.id, Movie.genres, Show.language)
        .join(Show, Show.movie_id == Movie.id)
        .join(Booking, Booking.show_id == Show.id)
        .where(Booking.user_id == user_id, Booking.status == BookingStatus.CONFIRMED)
        .distinct()
    )
    for movie_id, genres, language in rows:
        # A movie counts once, however many times it was booked.
        if movie_id not in taste.booked:
            taste.booked.add(movie_id)
            taste.booked_genres.update(genres)
            taste.booked_languages[language] += 1
    return taste


async def bookable(db: AsyncSession, city_id: uuid.UUID) -> dict[uuid.UUID, Option]:
    """Movies with at least one unsold seat in a coming show in this city."""
    sold = exists().where(
        BookingSeat.show_id == Show.id,
        BookingSeat.seat_id == Seat.id,
        BookingSeat.status == SeatSaleStatus.CONFIRMED,
    )
    free_seat = exists().where(
        Seat.screen_id == Show.screen_id,
        ShowPrice.show_id == Show.id,
        ShowPrice.category == Seat.category,
        ~sold,
    )
    rows = await db.execute(
        join_places(select(Movie.id, Movie.genres, Show.language, Show.format).select_from(Show))
        .join(Movie, Movie.id == Show.movie_id)
        .where(Theatre.city_id == city_id, *ON_SALE, free_seat, from_trusted_source())
        .distinct()
    )
    options: dict[uuid.UUID, Option] = {}
    for movie_id, genres, language, format in rows:
        option = options.setdefault(movie_id, Option(genres))
        option.languages.add(language)
        option.formats.add(format)
    return options
