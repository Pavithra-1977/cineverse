"""A customer's own preferences and the movies suggested from them."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.seats import Customer
from app.core.database import get_db
from app.models import City, Movie, UserPreference
from app.schemas.suggestions import (
    MovieSuggestions,
    PreferencesIn,
    PreferencesOut,
    SuggestedMovie,
)
from app.services.discovery import movie_cards
from app.services.movie_suggestions import bookable, judge, taste_of
from app.services.owned import missing

router = APIRouter(prefix="/me", tags=["Suggestions"])
Db = Annotated[AsyncSession, Depends(get_db)]


@router.get("/preferences")
async def read_preferences(user: Customer, db: Db) -> PreferencesOut:
    found = await db.get(UserPreference, user.id)
    return found or PreferencesOut(genres=[], languages=[], formats=[])


@router.put("/preferences")
async def save_preferences(chosen: PreferencesIn, user: Customer, db: Db) -> PreferencesOut:
    values = chosen.model_dump()
    changes = {**values, "updated_at": func.now()}
    await db.execute(
        insert(UserPreference)
        .values(user_id=user.id, **values)
        .on_conflict_do_update(index_elements=["user_id"], set_=changes)
    )
    await db.commit()
    return PreferencesOut(**values)


@router.get("/recommendations")
async def recommendations(
    city_id: uuid.UUID, user: Customer, db: Db, limit: Annotated[int, Query(ge=1, le=20)] = 5
) -> MovieSuggestions:
    """Movies someone can still book in the city, best match first, each with its reason."""
    city = await db.get(City, city_id)
    if city is None:
        raise missing("City")
    taste = await taste_of(db, user.id)
    options = await bookable(db, city.id)
    new = await db.scalars(select(Movie).where(Movie.id.in_(options.keys() - taste.booked)))
    ranked = []
    for card in await movie_cards(db, new, city.id):
        option = options[card.id]
        option.rating, option.reviews = card.rating, card.reviews
        score, reason, personal = judge(option, taste, city.name)
        item = SuggestedMovie(**card.model_dump(), score=score, reason=reason)
        ranked.append((personal, item))
    # Same score: the newest movie first, then by name.
    ranked.sort(
        key=lambda entry: (-entry[1].score, -entry[1].release_date.toordinal(), entry[1].title)
    )
    # With at least one real match, movies that match nothing are left out.
    matches = [item for personal, item in ranked if personal]
    return MovieSuggestions(
        based_on="you" if matches else "city",
        has_preferences=taste.chosen,
        items=(matches or [item for _, item in ranked])[:limit],
    )
