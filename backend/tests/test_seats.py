"""Seat map, holds, suggestions and live updates."""

import asyncio
import json
import os
import uuid

import pytest
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisDown
from sqlalchemy import update

from app.api.v1 import seats as seat_api
from app.core import rate_limit
from app.core.errors import AppError
from app.main import app
from app.models import VendorProfile
from app.services import holds as holds_module
from app.services.holds import MemoryHolds, RedisHolds, get_holds
from app.services.live import MAX_WAITING, Hub, Viewer, hub
from tests.conftest import PRICES, Person, book

SHOW, ANN, BEN = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


@pytest.fixture
async def second():
    person = Person("second@test.example")
    assert (await person.call("GET", "/me")).status_code == 200
    return person


async def read_map(person, show_id) -> dict:
    reply = await person.call("GET", f"/shows/{show_id}/seats")
    assert reply.status_code == 200, reply.text
    return reply.json()


async def seat_ids(person, show_id) -> dict[str, str]:
    data = await read_map(person, show_id)
    return {f"{seat['row_label']}{seat['number']}": seat["id"] for seat in data["seats"]}


async def states(person, show_id) -> dict[str, str]:
    data = await read_map(person, show_id)
    return {f"{seat['row_label']}{seat['number']}": seat["state"] for seat in data["seats"]}


async def hold(person, show_id, *seats):
    return await person.call("POST", f"/shows/{show_id}/holds", json={"seat_ids": list(seats)})


def problem(reply) -> tuple[int, str]:
    return reply.status_code, reply.json()["error"]["code"]


# ---------- the store: the same rules in memory and in Redis ----------


@pytest.fixture(params=["memory", "redis"])
async def store(request, monkeypatch):
    clock = {"now": 1_000_000}
    monkeypatch.setattr(holds_module, "now_ms", lambda: clock["now"])
    if request.param == "memory":
        made = MemoryHolds()
        made.clock = clock
        yield made
        return
    url = os.environ.get("TEST_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_REDIS_URL to check the Redis version too")
    redis = Redis.from_url(url)
    made = RedisHolds(redis)
    made.clock = clock
    await redis.delete(made.key(SHOW))
    yield made
    await redis.delete(made.key(SHOW))
    await redis.aclose()


async def test_store_is_all_or_nothing(store):
    assert await store.take(SHOW, ANN, ["a", "b"], 300) == set()
    assert await store.take(SHOW, BEN, ["b", "c"], 300) == {"b"}
    assert set(await store.current(SHOW)) == {"a", "b"}


async def test_store_replaces_only_your_own_hold(store):
    await store.take(SHOW, ANN, ["a", "b"], 300)
    await store.take(SHOW, BEN, ["c"], 300)
    assert await store.take(SHOW, ANN, ["b", "d"], 300) == set()
    held = await store.current(SHOW)
    assert {k: v.user_id for k, v in held.items()} == {
        "b": str(ANN), "d": str(ANN), "c": str(BEN)
    }  # fmt: skip
    # A refused change leaves the old hold alone.
    assert await store.take(SHOW, ANN, ["c"], 300) == {"c"}
    assert set(await store.current(SHOW)) == {"b", "c", "d"}


async def test_store_expires_on_time(store):
    await store.take(SHOW, ANN, ["a"], 300)
    store.clock["now"] += 299_999
    assert await store.take(SHOW, BEN, ["a"], 300) == {"a"}
    store.clock["now"] += 1
    assert await store.current(SHOW) == {}
    assert await store.take(SHOW, BEN, ["a"], 300) == set()


async def test_changing_a_hold_never_adds_time(store):
    await store.take(SHOW, ANN, ["a"], 300)
    store.clock["now"] += 200_000
    await store.take(SHOW, BEN, ["z"], 300)
    await store.take(SHOW, ANN, ["a", "b"], 300)
    store.clock["now"] += 100_000
    assert set(await store.current(SHOW)) == {"z"}


async def test_store_releases_only_your_own(store):
    await store.take(SHOW, ANN, ["a"], 300)
    assert not await store.release(SHOW, BEN)
    assert await store.release(SHOW, ANN)
    assert not await store.release(SHOW, ANN)
    assert await store.current(SHOW) == {}


async def test_a_rush_for_one_seat_has_one_winner(store):
    people = [uuid.uuid4() for _ in range(50)]
    results = await asyncio.gather(*(store.take(SHOW, who, ["a", "b"], 300) for who in people))
    assert results.count(set()) == 1


async def test_a_broken_redis_refuses_instead_of_guessing():
    class Broken:
        async def eval(self, *_):
            raise RedisDown("down")

        hgetall = eval

    broken = RedisHolds(Broken())
    for job in (broken.current(SHOW), broken.take(SHOW, ANN, ["a"], 9), broken.release(SHOW, ANN)):
        with pytest.raises(AppError) as caught:
            await job
        assert (caught.value.status, caught.value.code) == (503, "HOLDS_UNAVAILABLE")


# ---------- the API ----------


async def test_anyone_can_see_the_map(cinema, visitor):
    show_id = await cinema.show()
    reply = await visitor.get(f"/shows/{show_id}/seats")
    data = reply.json()
    assert reply.status_code == 200
    assert data["prices"] == PRICES and list(data["prices"]) == ["SILVER", "GOLD"]
    assert (data["rows"], data["columns"], data["max_seats"], data["hold_seconds"]) == (
        2,
        4,
        10,
        300,
    )
    assert [(s["row_label"], s["number"], s["column"], s["category"]) for s in data["seats"]] == [
        ("A", 1, 0, "SILVER"), ("A", 2, 1, "SILVER"), ("A", 3, 3, "SILVER"),
        ("B", 1, 0, "GOLD"), ("B", 2, 3, "GOLD"),
    ]  # fmt: skip
    assert {s["state"] for s in data["seats"]} == {"AVAILABLE"}


async def test_holding_shows_price_time_and_processing_to_others(cinema, customer, second):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    assert (await customer.call("GET", f"/shows/{show_id}/holds/mine")).json() is None
    reply = await hold(customer, show_id, ids["A1"], ids["B2"], ids["A1"])
    held = reply.json()
    assert reply.status_code == 200
    assert [seat["label"] for seat in held["seats"]] == ["A1", "B2"]
    assert held["total_paise"] == 15000 + 22000
    assert 298 <= held["seconds_left"] <= 300
    assert (await customer.call("GET", f"/shows/{show_id}/holds/mine")).json()["seats"] == (
        held["seats"]
    )
    # Others see that the seat is busy, but not whose it is.
    public = await second.call("GET", f"/shows/{show_id}/seats")
    assert str(customer.id) not in public.text
    assert (await states(second, show_id))["A1"] == "PROCESSING"
    assert (await second.call("GET", f"/shows/{show_id}/holds/mine")).json() is None

    refused = await hold(second, show_id, ids["A1"], ids["A2"])
    assert problem(refused) == (409, "SEATS_TAKEN")
    assert "A1 was just taken" in refused.json()["error"]["message"]
    assert (await states(second, show_id))["A2"] == "AVAILABLE"


async def test_only_the_holder_can_release(cinema, customer, second):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    await hold(customer, show_id, ids["A1"])
    assert (await second.call("DELETE", f"/shows/{show_id}/holds/mine")).status_code == 204
    assert (await states(second, show_id))["A1"] == "PROCESSING"
    assert (await customer.call("DELETE", f"/shows/{show_id}/holds/mine")).status_code == 204
    assert (await states(second, show_id))["A1"] == "AVAILABLE"


async def test_two_people_press_hold_at_the_same_moment(cinema, customer, second):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    replies = await asyncio.gather(
        *(hold(person, show_id, ids["A1"], ids["A2"]) for person in [customer, second] * 3)
    )
    winners = {r.request.headers["authorization"] for r in replies if r.status_code == 200}
    assert len(winners) == 1
    assert {r.status_code for r in replies} == {200, 409}


async def test_booked_seats_cannot_be_held(cinema, customer, second, db):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    await book(db, show_id, second, ids["A1"])
    assert (await states(customer, show_id))["A1"] == "BOOKED"
    assert problem(await hold(customer, show_id, ids["A1"])) == (409, "SEATS_TAKEN")


async def test_a_booking_finished_mid_hold_still_wins(cinema, customer, second, db, monkeypatch):
    """The booking lands after the first check, so only the second check can see it."""
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    real, calls = seat_api.booked_seats, []

    async def late(session, show):
        found = await real(session, show)
        calls.append(found)
        if len(calls) == 1:
            await book(db, show_id, second, ids["A1"])
        return found

    monkeypatch.setattr(seat_api, "booked_seats", late)
    assert problem(await hold(customer, show_id, ids["A1"], ids["A2"])) == (409, "SEATS_TAKEN")
    assert len(calls) == 2
    assert (await states(customer, show_id))["A2"] == "AVAILABLE"


async def test_what_cannot_be_held(cinema, rival, customer):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    other = await seat_ids(customer, await rival.show())
    assert problem(await hold(customer, show_id, other["A1"])) == (409, "SEATS_CHANGED")
    assert problem(await hold(customer, show_id)) == (422, "INVALID_INPUT")
    many = [str(uuid.uuid4()) for _ in range(11)]
    assert problem(await hold(customer, show_id, *many)) == (422, "TOO_MANY_SEATS")
    assert problem(await hold(customer, uuid.uuid4(), ids["A1"])) == (404, "NOT_FOUND")
    path = f"/vendor/shows/{show_id}"
    await cinema.owner.call("PATCH", f"{path}/availability", json={"open": False})
    assert problem(await hold(customer, show_id, ids["A1"])) == (409, "SALES_CLOSED")
    assert (await read_map(customer, show_id))["open"] is False
    await cinema.owner.call("POST", f"{path}/cancel")
    assert problem(await hold(customer, show_id, ids["A1"])) == (404, "NOT_FOUND")


async def test_a_suspended_vendors_show_cannot_be_held(cinema, customer, db):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    await db.execute(update(VendorProfile).values(status="SUSPENDED"))
    await db.commit()
    assert problem(await hold(customer, show_id, ids["A1"])) == (404, "NOT_FOUND")


async def test_only_logged_in_customers_can_hold(cinema, visitor, admin):
    show_id = await cinema.show()
    path = f"/shows/{show_id}/holds"
    for method, url in [("POST", path), ("GET", f"{path}/mine"), ("DELETE", f"{path}/mine")]:
        body = {"seat_ids": [str(uuid.uuid4())]}
        assert (await visitor.request(method, url, json=body)).status_code == 401
        for person in (cinema.owner, admin):
            assert problem(await person.call(method, url, json=body)) == (403, "NOT_ALLOWED")


async def test_holding_over_and_over_is_limited(cinema, customer):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    replies = [await hold(customer, show_id, ids["A1"]) for _ in range(31)]
    assert [r.status_code for r in replies[:30]] == [200] * 30
    assert replies[30].status_code == 429


async def test_suggestions_skip_busy_seats(cinema, customer, visitor):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    path = f"/shows/{show_id}/best-seats"
    data = (await visitor.get(path, params={"count": 2})).json()
    assert (data["labels"], data["together"], data["total_paise"]) == (["A1", "A2"], True, 30000)
    assert data["seat_ids"] == [ids["A1"], ids["A2"]]
    assert "row A" in data["reason"]
    gold = (await visitor.get(path, params={"count": 2, "category": "GOLD"})).json()
    assert (gold["labels"], gold["together"], gold["total_paise"]) == (["B1", "B2"], False, 44000)

    await hold(customer, show_id, ids["A1"], ids["B1"])
    data = (await visitor.get(path, params={"count": 1})).json()
    assert data["labels"][0] not in ("A1", "B1")
    refused = await visitor.get(path, params={"count": 2, "category": "GOLD"})
    assert problem(refused) == (409, "NOT_ENOUGH_SEATS")
    assert "only 1 Gold seat free" in refused.json()["error"]["message"]
    for count in (0, 11):
        assert (await visitor.get(path, params={"count": count})).status_code == 422


# ---------- live updates ----------


class LivePage:
    """Opens the WebSocket by speaking to the app directly."""

    def __init__(self, show_id, origin: str | None = "http://localhost:5173") -> None:
        path = f"/api/v1/ws/shows/{show_id}"
        headers = [(b"host", b"test")] + ([(b"origin", origin.encode())] if origin else [])
        self.scope = {
            "type": "websocket", "path": path, "raw_path": path.encode(), "root_path": "",
            "query_string": b"", "headers": headers, "subprotocols": [], "scheme": "ws",
            "client": ("127.0.0.1", 1), "server": ("test", 80), "asgi": {"version": "3.0"},
        }  # fmt: skip
        self.inbox, self.outbox = asyncio.Queue(), asyncio.Queue()

    async def __aenter__(self):
        self.inbox.put_nowait({"type": "websocket.connect"})
        self.task = asyncio.create_task(app(self.scope, self.inbox.get, self.outbox.put))
        self.first = await asyncio.wait_for(self.outbox.get(), 5)
        return self

    async def __aexit__(self, *_):
        self.inbox.put_nowait({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(self.task, 5)

    async def next(self, seconds: float = 5) -> dict:
        message = await asyncio.wait_for(self.outbox.get(), seconds)
        assert message["type"] == "websocket.send", message
        return json.loads(message["text"])


async def test_viewers_see_holds_releases_and_bookings_live(cinema, customer, second, db):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    async with LivePage(show_id) as page:
        assert page.first["type"] == "websocket.accept"
        assert await page.next() == {"type": "state", "seats": {}}
        await hold(customer, show_id, ids["A1"], ids["A2"])
        busy = {ids["A1"]: "PROCESSING", ids["A2"]: "PROCESSING"}
        assert await page.next() == {"type": "changes", "seats": busy}
        # Someone arriving now starts with the full picture.
        async with LivePage(show_id) as late:
            assert await late.next() == {"type": "state", "seats": busy}
        await customer.call("DELETE", f"/shows/{show_id}/holds/mine")
        assert (await page.next())["seats"] == dict.fromkeys(busy, "AVAILABLE")
        await book(db, show_id, second, ids["B1"])
        await hub.announce(uuid.UUID(show_id))
        assert (await page.next())["seats"] == {ids["B1"]: "BOOKED"}
    assert hub.rooms == {}


async def test_viewers_see_a_hold_run_out_by_itself(cinema, customer):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    async with LivePage(show_id) as page:
        await page.next()
        await get_holds().take(uuid.UUID(show_id), customer.id, [ids["A1"]], 1)
        await hub.announce(uuid.UUID(show_id))
        assert (await page.next())["seats"] == {ids["A1"]: "PROCESSING"}
        # Nobody announces the end. The room wakes up for it.
        assert (await page.next(3))["seats"] == {ids["A1"]: "AVAILABLE"}
    assert (await hold(customer, show_id, ids["A1"])).status_code == 200


async def test_viewers_reload_when_the_vendor_changes_the_show(cinema):
    show_id = await cinema.show()
    path = f"/vendor/shows/{show_id}"
    async with LivePage(show_id) as page:
        await page.next()
        body = {"prices": {**PRICES, "GOLD": 25000}}
        assert (await cinema.owner.call("PUT", f"{path}/prices", json=body)).status_code == 204
        assert await page.next() == {"type": "reload"}
        await cinema.owner.call("PATCH", f"{path}/availability", json={"open": False})
        assert await page.next() == {"type": "reload"}
        await cinema.owner.call("POST", f"{path}/cancel")
        assert await page.next() == {"type": "reload"}


async def test_live_updates_refuse_strangers(cinema):
    show_id = await cinema.show()
    for page in (LivePage(show_id, "https://evil.example"), LivePage(uuid.uuid4())):
        async with page:
            assert page.first["type"] == "websocket.close"
    assert hub.rooms == {}


def test_a_viewer_who_stops_reading_is_dropped():
    viewer = Viewer()
    for number in range(MAX_WAITING + 1):
        viewer.send({"number": number})
    assert viewer.messages.get_nowait() is None


@pytest.mark.skipif("TEST_REDIS_URL" not in os.environ, reason="Set TEST_REDIS_URL to run this")
async def test_two_backends_tell_each_other(cinema, monkeypatch):
    """Two hubs stand in for two running backends that share one Redis."""
    url = os.environ["TEST_REDIS_URL"]
    show_id = uuid.UUID(await cinema.show())
    monkeypatch.setattr(rate_limit.get_settings(), "redis_url", url)
    redis = Redis.from_url(url)
    monkeypatch.setattr("app.services.live.get_redis", lambda: redis)
    here, there = Hub(), Hub()
    there.start()
    viewer = there.join(show_id)
    try:
        await asyncio.wait_for(viewer.messages.get(), 5)
        while not (await redis.pubsub_numsub("cineverse:shows"))[0][1]:
            await asyncio.sleep(0.05)
        await get_holds().take(show_id, ANN, ["seat"], 300)
        await here.announce(show_id)
        message = await asyncio.wait_for(viewer.messages.get(), 5)
        assert message == {"type": "changes", "seats": {"seat": "PROCESSING"}}
    finally:
        await there.stop()
        await redis.aclose()
