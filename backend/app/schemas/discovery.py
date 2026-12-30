"""Shapes for the pages customers browse."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.models import SeatCategory
from app.schemas.api import Input, Output
from app.schemas.vendor import Credit


class MovieCard(Output):
    id: uuid.UUID
    title: str
    poster_url: str | None
    age_rating: str
    duration_min: int
    release_date: date
    genres: list[str]
    languages: list[str]
    formats: list[str]
    rating: float | None
    reviews: int
    # The lowest price on sale in the chosen city, or nothing if it isn't on sale there.
    from_paise: int | None


class MoviePage(MovieCard):
    description: str
    trailer_url: str | None
    credits: list[Credit]


class CategoryOut(Output):
    category: SeatCategory
    price_paise: int
    seats: int
    available: int


class ShowTime(Output):
    id: uuid.UUID
    starts_at: datetime
    screen_name: str
    screen_type: str
    language: str
    format: str
    open: bool
    from_paise: int
    seats: int
    available: int
    categories: list[CategoryOut]


class TheatreCard(Output):
    id: uuid.UUID
    name: str
    address: str
    city: str
    facilities: list[str]
    rating: float | None
    reviews: int
    distance_km: float


class RankedTheatre(TheatreCard):
    """score runs from 0 to 100, and reason says in words where it came from."""

    score: int
    reason: str
    from_paise: int


class TheatreTimes(RankedTheatre):
    shows: list[ShowTime]


class NearbyTheatres(Output):
    # Distances are from the visitor, or from the city centre if we don't have a position.
    measured_from: Literal["you", "city"]
    items: list[RankedTheatre]


class MovieShows(Output):
    measured_from: Literal["you", "city"]
    dates: list[date]
    on: date | None
    theatres: list[TheatreTimes]


class TheatrePage(TheatreCard):
    city_id: uuid.UUID
    latitude: float
    longitude: float
    screens: list[str]


class MovieTimes(Output):
    movie: MovieCard
    shows: list[ShowTime]


class TheatreShows(Output):
    dates: list[date]
    on: date | None
    movies: list[MovieTimes]


class ShowPage(ShowTime):
    ends_at: datetime
    movie: MovieCard
    theatre_id: uuid.UUID
    theatre_name: str
    address: str


class ReviewIn(Input):
    rating: Annotated[int, Field(ge=1, le=5, strict=True)]
    comment: Annotated[str | None, Field(max_length=1000)] = None

    @field_validator("comment")
    @classmethod
    def tidy(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


class ReviewOut(Output):
    id: uuid.UUID
    # First name only, because reviews are public.
    author: str
    rating: int
    comment: str | None
    created_at: datetime


class MyReview(Output):
    allowed: bool
    why_not: str | None
    rating: int | None
    comment: str | None
