"""The shared movie list. Vendors can use any movie, and edit the ones they added."""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import ApprovedVendor
from app.models import Movie, VendorProfile
from app.schemas.api import Page
from app.schemas.vendor import Created, MovieIn, MovieOut, MovieSummary
from app.services import movies
from app.services.owned import missing
from app.services.storage import SupabaseStorage, get_storage

router = APIRouter(prefix="/vendor/movies", tags=["Vendor movies"])
logger = logging.getLogger("cineverse")
Db = Annotated[AsyncSession, Depends(get_db)]
PAGE_SIZE = 20


def image_kind(content: bytes) -> tuple[str, str] | None:
    """What the file really is, from its first bytes."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


async def own_movie(db: AsyncSession, vendor: VendorProfile, movie_id: uuid.UUID) -> Movie:
    movie = await db.scalar(select(Movie).where(Movie.id == movie_id).with_for_update())
    if movie is None:
        raise missing("Movie")
    if movie.created_by_vendor_id != vendor.id:
        raise AppError(403, "NOT_ALLOWED", "Only the vendor who added this movie can edit it.")
    return movie


@router.get("")
async def list_movies(
    vendor: ApprovedVendor,
    db: Db,
    search: Annotated[str, Query(max_length=100)] = "",
    mine: bool = False,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> Page[MovieSummary]:
    query = select(Movie)
    if search.strip():
        query = query.where(Movie.title.icontains(search.strip(), autoescape=True))
    if mine:
        query = query.where(Movie.created_by_vendor_id == vendor.id)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.scalars(
        query.order_by(Movie.title, Movie.id).limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)
    )
    items = [
        MovieSummary(**movies.summary(movie, movie.created_by_vendor_id == vendor.id))
        for movie in rows
    ]
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.post("", status_code=201)
async def add_movie(body: MovieIn, vendor: ApprovedVendor, db: Db) -> Created:
    await movies.refuse_duplicate(db, body)
    movie = Movie(id=uuid.uuid4(), created_by_vendor_id=vendor.id)
    db.add(movie)
    with db.no_autoflush:
        movies.fill(db, movie, body)
    await db.commit()
    return Created(id=movie.id)


@router.get("/{movie_id}")
async def read_movie(movie_id: uuid.UUID, vendor: ApprovedVendor, db: Db) -> MovieOut:
    movie = await db.get(Movie, movie_id)
    if movie is None:
        raise missing("Movie")
    return await movies.details(db, movie, movie.created_by_vendor_id == vendor.id)


@router.put("/{movie_id}", status_code=204)
async def edit_movie(movie_id: uuid.UUID, body: MovieIn, vendor: ApprovedVendor, db: Db) -> None:
    movie = await own_movie(db, vendor, movie_id)
    await movies.change(db, movie, body)
    await db.commit()


@router.post("/{movie_id}/poster", status_code=204)
async def upload_poster(
    movie_id: uuid.UUID,
    vendor: ApprovedVendor,
    db: Db,
    storage: Annotated[SupabaseStorage, Depends(get_storage)],
    poster: Annotated[UploadFile, File()],
) -> None:
    movie = await own_movie(db, vendor, movie_id)
    settings = get_settings()
    content = await poster.read(settings.max_poster_bytes + 1)
    if len(content) > settings.max_poster_bytes:
        raise AppError(422, "INVALID_POSTER", "The poster must be 2 MB or smaller.")
    kind = image_kind(content)
    if kind is None:
        raise AppError(422, "INVALID_POSTER", "The poster must be a JPG, PNG or WebP image.")
    old = movie.poster_path
    # A new name each time, so browsers never show a saved copy of the old poster.
    path = f"{movie.id}/{uuid.uuid4()}.{kind[1]}"
    await storage.save(settings.posters_bucket, path, content, kind[0])
    movie.poster_path = path
    await db.commit()
    if old:
        try:
            await storage.remove(settings.posters_bucket, [old])
        except AppError:
            logger.warning("An old poster could not be removed")
