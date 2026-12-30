"""Remembers each chat for half an hour, so follow-up questions make sense.

Chats are never written to PostgreSQL. The key contains the customer's id, so nobody can
continue someone else's chat. Without Redis they live in this process's memory.
"""

import json
import logging
import time
import uuid

from redis.exceptions import RedisError

from app.core.rate_limit import get_redis

logger = logging.getLogger("cineverse")
KEEP_SECONDS = 30 * 60
MOST_KEPT = 500
_memory: dict[str, tuple[float, str]] = {}


def key_for(user_id: uuid.UUID, conversation_id: uuid.UUID, version: str) -> str:
    return f"chat:{version}:{user_id}:{conversation_id}"


async def load(key: str) -> list[dict]:
    saved: str | bytes | None = None
    if redis := get_redis():
        try:
            saved = await redis.get(key)
        except RedisError as exc:
            logger.warning("Redis unavailable, so this chat starts again: %s", exc)
    else:
        ends, saved = _memory.get(key, (0.0, None))
        if ends <= time.monotonic():
            saved = None
    return json.loads(saved) if saved else []


async def save(key: str, messages: list[dict]) -> None:
    value = json.dumps(messages, ensure_ascii=False)
    if redis := get_redis():
        try:
            await redis.set(key, value, ex=KEEP_SECONDS)
        except RedisError as exc:
            logger.warning("Redis unavailable, so this chat won't be remembered: %s", exc)
        return
    now = time.monotonic()
    for old in [name for name, (ends, _) in _memory.items() if ends <= now]:
        del _memory[old]
    _memory.pop(key, None)
    while len(_memory) >= MOST_KEPT:
        del _memory[next(iter(_memory))]
    _memory[key] = (now + KEEP_SECONDS, value)


def forget_all() -> None:
    _memory.clear()
