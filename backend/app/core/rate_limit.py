"""Limits how many requests one visitor can send. Too many gives HTTP 429.

Uses Redis when REDIS_URL is set, so limits survive restarts. Otherwise, or if Redis
is down, it counts in memory, which is enough for one running backend.
"""

import logging
import time
from functools import lru_cache

from fastapi.requests import HTTPConnection
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger("cineverse")

COUNT_SCRIPT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return n
"""


@lru_cache
def get_redis() -> Redis | None:
    url = get_settings().redis_url
    if not url:
        return None
    return Redis.from_url(url, socket_timeout=2, socket_connect_timeout=2)


class MemoryCounter:
    def __init__(self) -> None:
        self.counts: dict[str, tuple[int, float]] = {}

    def hit(self, key: str, seconds: int) -> int:
        now = time.monotonic()
        if len(self.counts) > 10_000:
            self.counts = {k: v for k, v in self.counts.items() if v[1] > now}
        count, ends = self.counts.get(key, (0, 0.0))
        if ends <= now:
            count, ends = 0, now + seconds
        self.counts[key] = (count + 1, ends)
        return count + 1


memory_counter = MemoryCounter()


def client_address(request: HTTPConnection) -> str:
    if get_settings().trust_proxy:
        # Render's network sets this one itself, so a visitor can't make it up.
        if direct := request.headers.get("cf-connecting-ip"):
            return direct.strip()
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def enforce_limit(
    name: str,
    who: str,
    limit: int,
    seconds: int,
    message: str = "Too many requests. Please wait a moment and try again.",
) -> None:
    window = int(time.time()) // seconds
    key = f"limit:{name}:{who}:{window}"
    redis = get_redis()
    count: int | None = None
    if redis is not None:
        try:
            count = int(await redis.eval(COUNT_SCRIPT, 1, key, seconds))
        except RedisError as exc:
            logger.warning("Redis unavailable, counting requests in memory: %s", exc)
    if count is None:
        count = memory_counter.hit(key, seconds)
    if count > limit:
        wait = seconds - int(time.time()) % seconds
        raise AppError(
            429,
            "TOO_MANY_REQUESTS",
            message,
            headers={"Retry-After": str(wait)},
        )
