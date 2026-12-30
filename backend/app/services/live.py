"""Tells everyone looking at a show when its seats change.

Each show being viewed has one Room. When something happens, the room reads the real
state again and sends only the differences. Because it always compares with the truth,
a lost or late message can't leave the wrong picture on anyone's screen for long.
"""

import asyncio
import logging
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.rate_limit import get_redis
from app.services.holds import now_ms
from app.services.seats import hall_version, seat_states

logger = logging.getLogger("cineverse")
CHANNEL = "cineverse:shows"
# Only a backstop, kept rare because Upstash's free plan counts every command.
CHECK_AGAIN_SECONDS = 120
RETRY_SECONDS = 5
MAX_VIEWERS = 2000
# A viewer this far behind is disconnected. The website then reconnects and starts fresh.
MAX_WAITING = 100


class Viewer:
    def __init__(self) -> None:
        self.messages: asyncio.Queue[dict | None] = asyncio.Queue(MAX_WAITING)

    def send(self, message: dict) -> None:
        try:
            self.messages.put_nowait(message)
        except asyncio.QueueFull:
            while not self.messages.empty():
                self.messages.get_nowait()
            self.messages.put_nowait(None)


class Room:
    def __init__(self, show_id: uuid.UUID) -> None:
        self.show_id = show_id
        self.viewers: set[Viewer] = set()
        self.wake = asyncio.Event()
        self.states: dict[str, str] | None = None
        self.version: tuple | None = None
        self.task: asyncio.Task | None = None

    def tell(self, message: dict) -> None:
        for viewer in self.viewers:
            viewer.send(message)

    async def refresh(self) -> float:
        """Sends what changed, and returns how many seconds to sleep."""
        async with get_session_factory()() as db:
            states, next_end = await seat_states(db, self.show_id)
            version = await hall_version(db, self.show_id)
        if self.states is None:
            self.tell({"type": "state", "seats": states})
        else:
            if version != self.version:
                self.tell({"type": "reload"})
            before = self.states
            changes = {
                seat: states.get(seat, "AVAILABLE")
                for seat in before.keys() | states.keys()
                if before.get(seat) != states.get(seat)
            }
            if changes:
                self.tell({"type": "changes", "seats": changes})
        self.states, self.version = states, version
        if next_end is None:
            return CHECK_AGAIN_SECONDS
        return min(CHECK_AGAIN_SECONDS, max(0.0, (next_end - now_ms()) / 1000) + 0.02)

    async def run(self) -> None:
        while True:
            self.wake.clear()
            try:
                pause = await self.refresh()
            except Exception:
                logger.exception("Could not read the seats of show %s", self.show_id)
                pause = RETRY_SECONDS
            try:
                await asyncio.wait_for(self.wake.wait(), pause)
            except TimeoutError:
                pass


class Hub:
    def __init__(self) -> None:
        self.rooms: dict[uuid.UUID, Room] = {}
        self.listener: asyncio.Task | None = None

    @property
    def full(self) -> bool:
        return sum(len(room.viewers) for room in self.rooms.values()) >= MAX_VIEWERS

    def join(self, show_id: uuid.UUID) -> Viewer:
        viewer = Viewer()
        room = self.rooms.get(show_id)
        if room is None:
            room = self.rooms[show_id] = Room(show_id)
            room.task = asyncio.create_task(room.run())
        elif room.states is not None:
            viewer.send({"type": "state", "seats": room.states})
        room.viewers.add(viewer)
        return viewer

    def leave(self, show_id: uuid.UUID, viewer: Viewer) -> None:
        room = self.rooms.get(show_id)
        if room is None:
            return
        room.viewers.discard(viewer)
        if not room.viewers:
            del self.rooms[show_id]
            if room.task:
                room.task.cancel()

    def poke(self, show_id: uuid.UUID) -> None:
        if room := self.rooms.get(show_id):
            room.wake.set()

    async def announce(self, show_id: uuid.UUID) -> None:
        """Call this after any change to a show's seats, prices or sales."""
        self.poke(show_id)
        if redis := get_redis():
            try:
                await redis.publish(CHANNEL, str(show_id))
            except RedisError as exc:
                logger.warning("Other backends will notice a change late: %s", exc)

    async def listen(self) -> None:
        """Hears about changes made through other running backends."""
        while True:
            redis = Redis.from_url(get_settings().redis_url, health_check_interval=60)
            try:
                async with redis.pubsub() as channel:
                    await channel.subscribe(CHANNEL)
                    async for message in channel.listen():
                        if message["type"] == "message":
                            self.poke(uuid.UUID(message["data"].decode()))
            except (RedisError, OSError, ValueError) as exc:
                logger.warning("Lost the live update channel, reconnecting: %s", exc)
            finally:
                await redis.aclose()
            await asyncio.sleep(RETRY_SECONDS)

    def start(self) -> None:
        if get_settings().redis_url:
            self.listener = asyncio.create_task(self.listen())

    async def stop(self) -> None:
        tasks = [room.task for room in self.rooms.values() if room.task]
        tasks += [self.listener] if self.listener else []
        self.rooms.clear()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


hub = Hub()
