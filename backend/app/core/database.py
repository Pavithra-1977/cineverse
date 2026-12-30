"""Database engine (a pool of reusable connections) and the per-request session."""

from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


def async_database_url(raw: str) -> tuple[URL, dict[str, Any]]:
    """Turn the address Supabase shows into the form the async driver needs."""
    url = make_url(raw).set(drivername="postgresql+asyncpg")
    connect_args: dict[str, Any] = {}
    if "sslmode" in url.query:
        connect_args["ssl"] = url.query["sslmode"]
        url = url.difference_update_query(["sslmode"])
    if url.port == 6543:
        # Supabase's transaction pooler does not support prepared statements.
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_name_func"] = lambda: ""
    return url, connect_args


@lru_cache
def get_engine() -> AsyncEngine:
    url, connect_args = async_database_url(get_settings().database_url)
    return create_async_engine(
        url,
        connect_args=connect_args,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session
