"""Star ratings and comments for movies and theatres.

Only customers can review, so vendors can't rate their own theatres. A theatre can be
reviewed only by someone who has been to a show there.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.discovery import movie_or_404, theatre_or_404
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import enforce_limit
from app.core.security import CurrentUser
from app.models import (
    Booking,
    BookingStatus,
    MovieReview,
    Role,
    Screen,
    Show,
    TheatreReview,
    User,
)
from app.schemas.api import Page
from app.schemas.discovery import MyReview, ReviewIn, ReviewOut
from app.services.discovery import today

router = APIRouter(tags=["Reviews"])
Db = Annotated[AsyncSession, Depends(get_db)]
PageNumber = Annotated[int, Query(ge=1, le=10_000)]
PAGE_SIZE = 10
CUSTOMERS_ONLY = "Only customer accounts can leave reviews."


async def list_reviews(db: AsyncSession, model, column, target: uuid.UUID, page: int):
    total = await db.scalar(select(func.count(model.id)).where(column == target)) or 0
    rows = await db.execute(
        select(model, User.full_name)
        .join(User, User.id == model.user_id)
        .where(column == target)
        .order_by(model.created_at.desc(), model.id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    items = [
        ReviewOut(
            id=review.id, author=(name.split() or ["Customer"])[0], rating=review.rating,
            comment=review.comment, created_at=review.created_at,
        )
        for review, name in rows
    ]  # fmt: skip
    return Page[ReviewOut](items=items, total=total, page=page, page_size=PAGE_SIZE)


async def my_review(db: AsyncSession, model, column, target, user: User, why_not) -> MyReview:
    mine = await db.scalar(select(model).where(column == target, model.user_id == user.id))
    return MyReview(
        allowed=why_not is None,
        why_not=why_not,
        rating=mine.rating if mine else None,
        comment=mine.comment if mine else None,
    )


async def save_review(db: AsyncSession, model, key: dict, body: ReviewIn, user: User, why_not):
    if why_not:
        raise AppError(403, "NOT_ALLOWED", why_not)
    await enforce_limit("review", str(user.id), 20, 3600)
    values = body.model_dump()
    # Reviewing again replaces the earlier review, so each person counts once.
    await db.execute(
        insert(model)
        .values(**key, user_id=user.id, **values)
        .on_conflict_do_update(
            index_elements=[*key, "user_id"], set_={**values, "updated_at": func.now()}
        )
    )
    await db.commit()


async def movie_block(db: AsyncSession, movie_id: uuid.UUID, user: User) -> str | None:
    """Why this person can't review the movie, or None if they can."""
    movie = await movie_or_404(db, movie_id)
    if user.role != Role.USER:
        return CUSTOMERS_ONLY
    if movie.release_date > today():
        return "You can review this movie after it is released."
    return None


async def theatre_block(db: AsyncSession, theatre_id: uuid.UUID, user: User) -> str | None:
    await theatre_or_404(db, theatre_id)
    if user.role != Role.USER:
        return CUSTOMERS_ONLY
    visited = exists().where(
        Booking.user_id == user.id,
        Booking.status == BookingStatus.CONFIRMED,
        Booking.show_id == Show.id,
        Show.ends_at < func.now(),
        Show.screen_id == Screen.id,
        Screen.theatre_id == theatre_id,
    )
    if not await db.scalar(select(visited)):
        return "You can review this theatre after you've been to a show here."
    return None


@router.get("/movies/{movie_id}/reviews")
async def movie_reviews(movie_id: uuid.UUID, db: Db, page: PageNumber = 1) -> Page[ReviewOut]:
    await movie_or_404(db, movie_id)
    return await list_reviews(db, MovieReview, MovieReview.movie_id, movie_id, page)


@router.get("/movies/{movie_id}/my-review")
async def my_movie_review(movie_id: uuid.UUID, user: CurrentUser, db: Db) -> MyReview:
    why_not = await movie_block(db, movie_id, user)
    return await my_review(db, MovieReview, MovieReview.movie_id, movie_id, user, why_not)


@router.post("/movies/{movie_id}/reviews", status_code=204)
async def review_movie(movie_id: uuid.UUID, body: ReviewIn, user: CurrentUser, db: Db) -> None:
    why_not = await movie_block(db, movie_id, user)
    await save_review(db, MovieReview, {"movie_id": movie_id}, body, user, why_not)


@router.delete("/movies/{movie_id}/my-review", status_code=204)
async def delete_movie_review(movie_id: uuid.UUID, user: CurrentUser, db: Db) -> None:
    await db.execute(
        delete(MovieReview).where(MovieReview.movie_id == movie_id, MovieReview.user_id == user.id)
    )
    await db.commit()


@router.get("/theatres/{theatre_id}/reviews")
async def theatre_reviews(theatre_id: uuid.UUID, db: Db, page: PageNumber = 1) -> Page[ReviewOut]:
    await theatre_or_404(db, theatre_id)
    return await list_reviews(db, TheatreReview, TheatreReview.theatre_id, theatre_id, page)


@router.get("/theatres/{theatre_id}/my-review")
async def my_theatre_review(theatre_id: uuid.UUID, user: CurrentUser, db: Db) -> MyReview:
    why_not = await theatre_block(db, theatre_id, user)
    return await my_review(db, TheatreReview, TheatreReview.theatre_id, theatre_id, user, why_not)


@router.post("/theatres/{theatre_id}/reviews", status_code=204)
async def review_theatre(theatre_id: uuid.UUID, body: ReviewIn, user: CurrentUser, db: Db) -> None:
    why_not = await theatre_block(db, theatre_id, user)
    await save_review(db, TheatreReview, {"theatre_id": theatre_id}, body, user, why_not)


@router.delete("/theatres/{theatre_id}/my-review", status_code=204)
async def delete_theatre_review(theatre_id: uuid.UUID, user: CurrentUser, db: Db) -> None:
    await db.execute(
        delete(TheatreReview).where(
            TheatreReview.theatre_id == theatre_id, TheatreReview.user_id == user.id
        )
    )
    await db.commit()
