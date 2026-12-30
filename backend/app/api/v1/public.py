import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import options
from app.core.database import get_db
from app.core.errors import AppError
from app.models import City
from app.schemas.api import CityOut, OptionsOut

router = APIRouter(tags=["Public"])
logger = logging.getLogger("cineverse")
Db = Annotated[AsyncSession, Depends(get_db)]


@router.get("/health")
async def health(db: Db) -> dict[str, str]:
    try:
        await db.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as exc:
        logger.error("Database check failed: %s", type(exc).__name__)
        raise AppError(503, "DATABASE_UNAVAILABLE", "The database is unavailable.") from exc
    return {"status": "ok"}


@router.get("/cities")
async def cities(db: Db) -> list[CityOut]:
    rows = await db.scalars(select(City).order_by(City.name))
    return [CityOut.model_validate(row) for row in rows]


@router.get("/options")
async def choices() -> OptionsOut:
    """The fixed lists used in forms and filters."""
    return OptionsOut(
        genres=options.GENRES,
        languages=options.LANGUAGES,
        formats=options.FORMATS,
        age_ratings=options.AGE_RATINGS,
        screen_types=options.SCREEN_TYPES,
        facilities=options.FACILITIES,
    )
