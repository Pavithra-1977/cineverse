"""Five-minute seat holds.

A hold is temporary, so it never touches PostgreSQL. With REDIS_URL set, holds live in
Redis and are shared by every running backend. Without it they live in this process's
memory, which is right for one backend on your own computer.

Each customer has at most one hold per show, and taking seats is all or nothing. Changing
a hold keeps the time it was going to end, so nobody can stretch it.
"""

import logging
import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.errors import AppError
from app.core.rate_limit import get_redis

logger = logging.getLogger("cineverse")

# Redis runs a script without letting any other command in between, so two people can
# never both be told they got the same seat. One hash per show: seat -> "customer|ends".
TAKE_SCRIPT = """
local who, now, ends = ARGV[1], tonumber(ARGV[2]), ARGV[3]
local wanted, taken, old = {}, {}, {}
for i = 4, #ARGV do wanted[ARGV[i]] = true end
local all = redis.call('HGETALL', KEYS[1])
for i = 1, #all, 2 do
  local holder, until_ms = string.match(all[i + 1], '^(.+)|(%d+)$')
  if tonumber(until_ms) <= now then
    old[#old + 1] = all[i]
  elseif holder == who then
    old[#old + 1] = all[i]
    if tonumber(until_ms) < tonumber(ends) then ends = until_ms end
  elseif wanted[all[i]] then
    taken[#taken + 1] = all[i]
  end
end
if #taken > 0 then return taken end
for _, seat in ipairs(old) do redis.call('HDEL', KEYS[1], seat) end
for i = 4, #ARGV do redis.call('HSET', KEYS[1], ARGV[i], who .. '|' .. ends) end
-- Long enough for every hold here, because this one started last.
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[3]) - now)
return taken
"""

RELEASE_SCRIPT = """
local all = redis.call('HGETALL', KEYS[1])
local count = 0
for i = 1, #all, 2 do
  if string.match(all[i + 1], '^(.+)|%d+$') == ARGV[1] then
    redis.call('HDEL', KEYS[1], all[i])
    count = count + 1
  end
end
return count
"""


@dataclass(frozen=True)
class Held:
    user_id: str
    ends_ms: int


def now_ms() -> int:
    return int(time.time() * 1000)


class MemoryHolds:
    """There is no await inside these methods, so nothing can run in between."""

    def __init__(self) -> None:
        self.shows: dict[uuid.UUID, dict[str, Held]] = {}

    async def current(self, show_id: uuid.UUID) -> dict[str, Held]:
        now = now_ms()
        live = {k: v for k, v in self.shows.get(show_id, {}).items() if v.ends_ms > now}
        if live:
            self.shows[show_id] = live
        else:
            self.shows.pop(show_id, None)
        return dict(live)

    async def take(
        self, show_id: uuid.UUID, user_id: uuid.UUID, seats: Iterable[str], seconds: int
    ) -> set[str]:
        """Holds the seats, or changes nothing and returns the ones someone else has."""
        now, who, seats = now_ms(), str(user_id), list(seats)
        others = {
            seat: held
            for seat, held in self.shows.get(show_id, {}).items()
            if held.ends_ms > now and held.user_id != who
        }
        taken = others.keys() & set(seats)
        if not taken:
            earlier = [
                held.ends_ms
                for held in self.shows.get(show_id, {}).values()
                if held.ends_ms > now and held.user_id == who
            ]
            mine = Held(who, min([now + seconds * 1000, *earlier]))
            self.shows[show_id] = others | dict.fromkeys(seats, mine)
        return taken

    async def release(self, show_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        holds = self.shows.get(show_id, {})
        self.shows[show_id] = {k: v for k, v in holds.items() if v.user_id != str(user_id)}
        return len(self.shows[show_id]) < len(holds)


def unavailable(exc: RedisError) -> AppError:
    # Guessing would risk giving two people one seat, so holds stop until Redis is back.
    logger.error("Redis is unavailable, so seats cannot be held: %s", exc)
    return AppError(
        503, "HOLDS_UNAVAILABLE", "Choosing seats is unavailable. Please try again in a minute."
    )


class RedisHolds:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    @staticmethod
    def key(show_id: uuid.UUID) -> str:
        return f"holds:{show_id}"

    async def current(self, show_id: uuid.UUID) -> dict[str, Held]:
        try:
            rows = await self.redis.hgetall(self.key(show_id))
        except RedisError as exc:
            raise unavailable(exc) from exc
        now, live = now_ms(), {}
        for seat, value in rows.items():
            who, _, ends = value.decode().partition("|")
            if int(ends) > now:
                live[seat.decode()] = Held(who, int(ends))
        return live

    async def take(
        self, show_id: uuid.UUID, user_id: uuid.UUID, seats: Iterable[str], seconds: int
    ) -> set[str]:
        now = now_ms()
        details = [str(user_id), now, now + seconds * 1000, *seats]
        try:
            taken = await self.redis.eval(TAKE_SCRIPT, 1, self.key(show_id), *details)
        except RedisError as exc:
            raise unavailable(exc) from exc
        return {seat.decode() for seat in taken}

    async def release(self, show_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        try:
            count = await self.redis.eval(RELEASE_SCRIPT, 1, self.key(show_id), str(user_id))
        except RedisError as exc:
            raise unavailable(exc) from exc
        return int(count) > 0


@lru_cache
def get_holds() -> MemoryHolds | RedisHolds:
    redis = get_redis()
    return RedisHolds(redis) if redis else MemoryHolds()
