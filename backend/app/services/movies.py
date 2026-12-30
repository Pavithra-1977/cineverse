"""Saving movie details, for the vendor who added a movie and for administrators."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Movie, MovieCredit, Show
from app.schemas.vendor import Credit, MovieIn, MovieOut, MovieRef
from app.services.owned import UPCOMING
from app.services.storage import poster_url


def summary(movie: Movie, mine: bool) -> dict:
    return dict(
        **MovieRef.model_validate(movie).model_dump(),
        age_rating=movie.age_rating,
        genres=movie.genres,
        poster_url=poster_url(movie.poster_path),
        mine=mine,
    )


async def details(db: AsyncSession, movie: Movie, mine: bool) -> MovieOut:
    credits = await db.scalars(
        select(MovieCredit).where(MovieCredit.movie_id == movie.id).order_by(MovieCredit.position)
    )
    return MovieOut(
        **summary(movie, mine),
        description=movie.description,
        trailer_url=movie.trailer_url,
        credits=[Credit.model_validate(credit, from_attributes=True) for credit in credits],
    )


async def refuse_duplicate(
    db: AsyncSession, body: MovieIn, ignore: uuid.UUID | None = None
) -> None:
    same = select(Movie.id).where(
        func.lower(Movie.title) == body.title.lower(), Movie.release_date == body.release_date
    )
    if ignore:
        same = same.where(Movie.id != ignore)
    if await db.scalar(same.limit(1)):
        raise AppError(
            409, "ALREADY_LISTED", "This movie is already in the list. Search for it instead."
        )


def fill(db: AsyncSession, movie: Movie, body: MovieIn) -> None:
    for name, value in body.model_dump(exclude={"credits"}).items():
        setattr(movie, name, value)
    for position, credit in enumerate(body.credits):
        db.add(MovieCredit(movie_id=movie.id, position=position, **credit.model_dump()))


async def change(db: AsyncSession, movie: Movie, body: MovieIn) -> None:
    """Any vendor may have scheduled this movie, so their shows must stay correct."""
    await refuse_duplicate(db, body, ignore=movie.id)
    shows = (
        await db.execute(
            select(Show.language, Show.format)
            .where(Show.movie_id == movie.id, *UPCOMING)
            .distinct()
        )
    ).all()
    if shows and body.duration_min != movie.duration_min:
        raise AppError(
            409, "HAS_SHOWS", "The running time can't change while upcoming shows use this movie."
        )
    lost = {show.language for show in shows} - set(body.languages)
    lost |= {show.format for show in shows} - set(body.formats)
    if lost:
        raise AppError(409, "HAS_SHOWS", f"Upcoming shows still use {', '.join(sorted(lost))}.")
    await db.execute(delete(MovieCredit).where(MovieCredit.movie_id == movie.id))
    fill(db, movie, body)
