"""Kept answers, safe headers, size limits, and a list of everything open to strangers."""

import os
import re
import uuid

import pytest
from redis.asyncio import Redis
from sqlalchemy import update

from app.main import app
from app.models import Movie
from app.services import cache
from tests.conftest import Cinema, movie_body

OPEN = {
    "GET /health", "GET /cities", "GET /options", "GET /chat",
    "GET /movies", "GET /movies/{movie_id}", "GET /movies/{movie_id}/shows",
    "GET /movies/{movie_id}/reviews", "GET /theatres", "GET /theatres/recommended",
    "GET /theatres/{theatre_id}", "GET /theatres/{theatre_id}/shows",
    "GET /theatres/{theatre_id}/reviews", "GET /shows/{show_id}", "GET /shows/{show_id}/seats",
    "GET /shows/{show_id}/best-seats",
}  # fmt: skip


async def test_only_these_addresses_are_open_to_strangers(visitor):
    """A new endpoint without a login check fails here until someone adds it to OPEN."""
    unprotected = set()
    for path, methods in app.openapi()["paths"].items():
        short = path.removeprefix("/api/v1")
        for method in methods:
            url = re.sub(r"\{\w+\}", str(uuid.uuid4()), short)
            if (await visitor.request(method, url)).status_code != 401:
                unprotected.add(f"{method.upper()} {short}")
    assert unprotected == OPEN


async def test_every_reply_has_safe_headers(visitor):
    for path in ("/cities", "/me", "/nothing-here"):
        headers = (await visitor.get(path)).headers
        assert headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["cache-control"] == "no-store"


async def test_large_requests_are_refused_before_reading(visitor, customer):
    big = b'{"full_name": "' + b"a" * 300_000 + b'"}'
    reply = await customer.call("PATCH", "/me", content=big)
    assert (reply.status_code, reply.json()["error"]["code"]) == (413, "TOO_LARGE")

    async def pieces():
        yield b"{}"

    reply = await customer.call("PATCH", "/me", content=pieces())
    assert reply.status_code == 411
    claim = {"content-length": str(30 * 1024 * 1024)}
    assert (await visitor.post("/vendor/application", headers=claim)).status_code == 413


@pytest.fixture(params=["memory", "redis"])
async def store(request, monkeypatch):
    if request.param == "memory":
        yield
        return
    url = os.environ.get("TEST_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_REDIS_URL to check the Redis version too")
    redis = Redis.from_url(url)
    monkeypatch.setattr(cache, "get_redis", lambda: redis)
    await redis.incr(cache.VERSION_KEY)
    yield
    await redis.aclose()


async def test_public_answers_are_kept_until_something_changes(store, visitor, cinema, city, db):
    await cinema.show()
    path = f"/movies/{cinema.movie}"
    where = {"city_id": str(city.id)}

    async def title() -> str:
        return (await visitor.get(path, params=where)).json()["title"]

    assert await title() == "Paper Lanterns"
    # A change behind the backend's back isn't seen, which proves the answer was kept.
    await db.execute(update(Movie).values(title="Changed quietly"))
    await db.commit()
    assert await title() == "Paper Lanterns"
    body = movie_body(title="Changed properly")
    assert (await cinema.owner.call("PUT", f"/vendor{path}", json=body)).status_code < 300
    assert await title() == "Changed properly"
    listed = (await visitor.get("/movies", params=where)).json()
    assert listed["items"][0]["title"] == "Changed properly"


async def test_kept_lists_are_separate(visitor, cinema: Cinema, city):
    await cinema.show()
    for params, count in (
        ({"language": "Tamil"}, 1), ({"language": "Hindi"}, 0), ({"search": "lantern"}, 1),
        ({"search": "lantern", "page": 2}, 0), ({"genre": "Drama"}, 1), ({"format": "3D"}, 0),
    ):  # fmt: skip
        for _ in range(2):
            reply = await visitor.get("/movies", params=params)
            assert len(reply.json()["items"]) == count, params


async def test_positions_are_never_kept(visitor, cinema, city):
    await cinema.show()
    here = {"city_id": str(city.id), "latitude": 13.0501, "longitude": 80.2801}
    near = (await visitor.get("/theatres/recommended", params=here)).json()
    assert near["measured_from"] == "you"
    assert cache.memory.kept == {}
    plain = (await visitor.get("/theatres/recommended", params={"city_id": str(city.id)})).json()
    assert (plain["measured_from"], len(cache.memory.kept)) == ("city", 1)


async def test_a_missing_movie_is_not_kept(visitor, cinema):
    for _ in range(2):
        assert (await visitor.get(f"/movies/{uuid.uuid4()}")).status_code == 404
