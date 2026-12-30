"""Shapes for preferences, movie suggestions and the chatbot."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from app.core.options import FORMATS, GENRES, LANGUAGES
from app.models import SeatCategory
from app.schemas.api import Input, Output, text_field
from app.schemas.discovery import MovieCard, TheatreCard
from app.schemas.vendor import choices


class PreferencesIn(Input):
    genres: choices(GENRES, 0) = []
    languages: choices(LANGUAGES, 0) = []
    formats: choices(FORMATS, 0) = []


class PreferencesOut(Output):
    genres: list[str]
    languages: list[str]
    formats: list[str]


class SuggestedMovie(MovieCard):
    """score runs from 0 to 100, and reason says in words where it came from."""

    score: int
    reason: str


class MovieSuggestions(Output):
    # "you" when choices or bookings counted, "city" for the best rated movies there.
    based_on: Literal["you", "city"]
    has_preferences: bool
    items: list[SuggestedMovie]


class Question(Input):
    question: Annotated[str, text_field(1, 500)]
    city_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None


class SeatPrice(Output):
    category: SeatCategory
    price_paise: int
    available: int


class ShowCard(Output):
    """One show. categories is filled in when the chatbot looked at its seats."""

    kind: Literal["show"] = "show"
    id: uuid.UUID
    movie_title: str
    theatre_name: str
    address: str
    starts_at: datetime
    language: str
    format: str
    from_paise: int
    available: int
    categories: list[SeatPrice] = []


class MovieFound(MovieCard):
    kind: Literal["movie"] = "movie"


class TheatreFound(TheatreCard):
    kind: Literal["theatre"] = "theatre"


class ChatStatus(Output):
    available: bool


class Answer(Output):
    conversation_id: uuid.UUID
    text: str
    # Built from database results, never from the model's words.
    cards: list[MovieFound | ShowCard | TheatreFound]
