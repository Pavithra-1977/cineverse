"""Shapes for theatres, screens, movies and shows managed by vendors."""

import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import parse_qs, urlsplit

from pydantic import AfterValidator, AwareDatetime, Field, StringConstraints, model_validator

from app.core import options
from app.models import SeatCategory
from app.schemas.api import Address, Input, Output, text_field


def choices(allowed: list[str], low: int = 1):
    def check(values: list[str]) -> list[str]:
        unknown = [value for value in values if value not in allowed]
        if unknown:
            raise ValueError(f"Not a valid choice: {unknown[0]}")
        return [value for value in allowed if value in values]  # no repeats, steady order

    return Annotated[
        list[str], Field(min_length=low, max_length=len(allowed)), AfterValidator(check)
    ]


def one_choice(allowed: list[str]):
    def check(value: str) -> str:
        if value not in allowed:
            raise ValueError("Choose one from the list")
        return value

    return Annotated[str, AfterValidator(check)]


def youtube_link(value: str | None) -> str | None:
    """Accepts the usual YouTube addresses and stores one tidy form."""
    if not value or not value.strip():
        return None
    parts = urlsplit(value.strip())
    host = (parts.hostname or "").removeprefix("www.").removeprefix("m.")
    video = ""
    if host == "youtu.be":
        video = parts.path.strip("/")
    elif host == "youtube.com" and parts.path == "/watch":
        video = parse_qs(parts.query).get("v", [""])[0]
    elif host == "youtube.com" and parts.path.startswith(("/embed/", "/shorts/")):
        video = parts.path.split("/")[2]
    if parts.scheme != "https" or not re.fullmatch(r"[\w-]{11}", video):
        raise ValueError("Paste a YouTube link, such as https://youtu.be/...")
    return f"https://www.youtube.com/watch?v={video}"


Facilities = choices(options.FACILITIES, low=0)
Latitude = Annotated[Decimal, Field(ge=-90, le=90, max_digits=9, decimal_places=6)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180, max_digits=9, decimal_places=6)]
TheatreName = Annotated[str, text_field(2, 160)]
ScreenName = Annotated[str, text_field(1, 60)]
ScreenType = one_choice(options.SCREEN_TYPES)
# 100 paise is one rupee, so this allows ₹1 to ₹10,000.
Price = Annotated[int, Field(ge=100, le=1_000_000)]
Prices = dict[SeatCategory, Price]


# ---------- theatres and screens ----------


class TheatreIn(Input):
    name: TheatreName
    city_id: uuid.UUID
    address: Address
    latitude: Latitude
    longitude: Longitude
    facilities: Facilities = []


class TheatreUpdate(Input):
    name: TheatreName | None = None
    city_id: uuid.UUID | None = None
    address: Address | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    facilities: Facilities | None = None
    is_active: bool | None = None


class ScreenIn(Input):
    name: ScreenName
    screen_type: ScreenType


class ScreenUpdate(Input):
    name: ScreenName | None = None
    screen_type: ScreenType | None = None


class ScreenOut(Output):
    id: uuid.UUID
    name: str
    screen_type: str
    seat_count: int
    categories: list[SeatCategory]


class TheatreSummary(Output):
    id: uuid.UUID
    name: str
    city: str
    address: str
    is_active: bool
    screens: int
    upcoming_shows: int


class MovieRef(Output):
    id: uuid.UUID
    title: str
    languages: list[str]
    formats: list[str]
    duration_min: int
    release_date: date


class TheatreOut(Output):
    id: uuid.UUID
    name: str
    city_id: uuid.UUID
    city: str
    address: str
    latitude: float
    longitude: float
    facilities: list[str]
    is_active: bool
    screens: list[ScreenOut]
    movies: list[MovieRef]


class LayoutRow(Input):
    """One row of the hall. Each cell is a seat (true) or a gap such as an aisle (false)."""

    label: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9]{1,3}$")
    ]
    category: SeatCategory
    cells: Annotated[list[bool], Field(min_length=1, max_length=60)]


class Layout(Input):
    rows: Annotated[list[LayoutRow], Field(min_length=1, max_length=40)]

    @model_validator(mode="after")
    def check(self) -> "Layout":
        if len({len(row.cells) for row in self.rows}) != 1:
            raise ValueError("Every row must be the same width")
        if len({row.label for row in self.rows}) != len(self.rows):
            raise ValueError("Every row needs a different label")
        empty = next((row.label for row in self.rows if not any(row.cells)), None)
        if empty:
            raise ValueError(f"Row {empty} has no seats. Add a seat or remove the row")
        return self


class ScreenDetail(ScreenOut):
    theatre_id: uuid.UUID
    theatre_name: str
    layout: list[LayoutRow]
    locked: bool


# ---------- movies ----------


class Credit(Input, Output):
    kind: Literal["CAST", "CREW"]
    person_name: Annotated[str, text_field(2, 120)]
    credited_as: Annotated[str, text_field(2, 120)]


Title = Annotated[str, text_field(1, 200)]
Description = Annotated[str, text_field(20, 2000)]
Duration = Annotated[int, Field(ge=20, le=400)]
ReleaseDate = Annotated[date, Field(ge=date(1900, 1, 1), le=date(2100, 1, 1))]
Trailer = Annotated[str | None, AfterValidator(youtube_link)]
Credits = Annotated[list[Credit], Field(max_length=30)]


class MovieIn(Input):
    title: Title
    description: Description
    duration_min: Duration
    release_date: ReleaseDate
    age_rating: one_choice(options.AGE_RATINGS)  # type: ignore[valid-type]
    genres: choices(options.GENRES)  # type: ignore[valid-type]
    languages: choices(options.LANGUAGES)  # type: ignore[valid-type]
    formats: choices(options.FORMATS)  # type: ignore[valid-type]
    trailer_url: Trailer = None
    credits: Credits = []


class MovieSummary(MovieRef):
    age_rating: str
    genres: list[str]
    poster_url: str | None
    mine: bool


class MovieOut(MovieSummary):
    description: str
    trailer_url: str | None
    credits: list[Credit]


# ---------- shows ----------


class ShowIn(Input):
    movie_id: uuid.UUID
    screen_id: uuid.UUID
    language: str
    format: str
    starts_at: AwareDatetime
    prices: Prices
    # The same time each day, for this many days in a row.
    days: Annotated[int, Field(ge=1, le=14)] = 1


class ShowUpdate(Input):
    language: str | None = None
    format: str | None = None
    starts_at: AwareDatetime | None = None


class PricesIn(Input):
    prices: Prices


class AvailabilityIn(Input):
    open: bool


class ShowOut(Output):
    id: uuid.UUID
    movie_id: uuid.UUID
    movie_title: str
    theatre_id: uuid.UUID
    theatre_name: str
    screen_id: uuid.UUID
    screen_name: str
    language: str
    format: str
    starts_at: datetime
    ends_at: datetime
    status: str
    prices: dict[str, int]
    seats: int
    sold: int


class ShowDetail(ShowOut):
    has_bookings: bool
    movie_languages: list[str]
    movie_formats: list[str]


class CreatedShows(Output):
    ids: list[uuid.UUID]


class Created(Output):
    id: uuid.UUID
