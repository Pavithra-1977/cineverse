"""Keeps ready-made answers for the pages everyone opens, so PostgreSQL does less work.

Only public pages are kept, never anything about one person, a position or a seat map. Every key
holds a version number. Any change by a vendor or an administrator, any review and any
booking raises it, so old answers are no longer found. No answer lives longer than one minute.
"""

import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import Response
from pydantic import TypeAdapter
from redis.exceptions import RedisError

from app.core.rate_limit import get_redis

logger = logging.getLogger("cineverse")
KEEP_SECONDS = 60
MOST_KEPT = 500
VERSION_KEY = "cache:version"


class MemoryCache:
    def __init__(self) -> None:
        self.version = 0
        self.kept: dict[str, tuple[float, bytes]] = {}

    def get(self, key: str) -> bytes | None:
        ends, body = self.kept.get(key, (0.0, None))
        return body if ends > time.monotonic() else None

    def set(self, key: str, body: bytes) -> None:
        if len(self.kept) >= MOST_KEPT:
            self.kept.clear()
        self.kept[key] = (time.monotonic() + KEEP_SECONDS, body)

    def clear(self) -> None:
        self.version += 1
        self.kept.clear()


memory = MemoryCache()


async def cached[T](shape: type[T], key: str, make: Callable[[], Awaitable[T]]) -> Response:
    """The kept answer for this key, or a new one from make()."""
    redis = get_redis()
    full = ""
    body: bytes | None = None
    # The version is read before the database. An answer made while something changes is
    # then stored under the old version, where nobody looks any more.
    if redis is None:
        full = f"cache:{memory.version}:{key}"
        body = memory.get(full)
    else:
        try:
            version = await redis.get(VERSION_KEY)
            full = f"cache:{int(version or 0)}:{key}"
            body = await redis.get(full)
        except RedisError as exc:
            logger.warning("Redis unavailable, so nothing is kept: %s", exc)
            redis, full = None, ""
    if body is None:
        adapter = TypeAdapter(shape)
        body = adapter.dump_json(adapter.validate_python(await make(), from_attributes=True))
        if redis is not None:
            try:
                await redis.set(full, body, ex=KEEP_SECONDS)
            except RedisError as exc:
                logger.warning("Redis unavailable, so nothing is kept: %s", exc)
        elif full:
            memory.set(full, body)
    return Response(body, media_type="application/json")


async def forget() -> None:
    """Call this after a change that public pages show."""
    memory.clear()
    if redis := get_redis():
        try:
            await redis.incr(VERSION_KEY)
        except RedisError as exc:
            logger.warning("Public pages may be out of date for a minute: %s", exc)
