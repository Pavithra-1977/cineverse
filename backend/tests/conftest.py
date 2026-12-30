"""Tests run against a real PostgreSQL database, set by TEST_DATABASE_URL.

That database is wiped between tests, so its name must contain "test".
Login tokens are signed with a throwaway key, and file storage is replaced by a
dictionary, so no Supabase account is needed.
"""

import os
import time
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5433/cineverse_test"
)
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL,
    SUPABASE_URL="https://test.supabase.example",
    SUPABASE_SECRET_KEY="test-only",
    REDIS_URL="",
    HOLD_SECONDS="300",
    CORS_ORIGINS="http://localhost:5173",
    REQUESTS_PER_MINUTE="100000",
    TRUST_PROXY="false",
    ENVIRONMENT="development",
    ANTHROPIC_API_KEY="",
    CHAT_MODEL="claude-opus-5-6",
)

import httpx
import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select, text, update
from sqlalchemy.engine import make_url

from app.core import rate_limit, security
from app.core.config import BACKEND_DIR, get_settings
from app.core.database import get_engine, get_session_factory
from app.core.errors import AppError
from app.main import app
from app.models import Base, Booking, BookingSeat, City, Seat, Show, UserRole
from app.services import cache, chat_memory
from app.services.holds import get_holds
from app.services.storage import get_storage

KEY = ec.generate_private_key(ec.SECP256R1())
PDF = b"%PDF-1.4 sample"
PNG = b"\x89PNG\r\n\x1a\n sample"


class FakeStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.fail_after: int | None = None

    async def save(self, bucket: str, path: str, content: bytes, content_type: str) -> None:
        if self.fail_after is not None and len(self.files) >= self.fail_after:
            raise AppError(503, "STORAGE_UNAVAILABLE", "File storage is unavailable.")
        self.files[path] = content

    async def remove(self, bucket: str, paths: list[str]) -> None:
        for path in paths:
            self.files.pop(path, None)

    async def temporary_link(self, bucket: str, path: str, seconds: int) -> str:
        return f"https://files.example/{path}?expires={seconds}"


def make_token(user_id: uuid.UUID, email: str, key=KEY, algorithm="ES256", **changes) -> str:
    claims = {
        "sub": str(user_id),
        "email": email,
        "aud": "authenticated",
        "iss": get_settings().jwt_issuer,
        "exp": int(time.time()) + 600,
        "user_metadata": {"full_name": "Test Person"},
    }
    claims.update(changes)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "test"})


@pytest.fixture(scope="session", autouse=True)
def database():
    if "test" not in (make_url(TEST_DATABASE_URL).database or ""):
        pytest.exit("TEST_DATABASE_URL must name a database with 'test' in it, as it is wiped.")
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


@pytest.fixture(autouse=True)
async def clean(monkeypatch):
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with get_engine().begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables} CASCADE"))
    signing_key = SimpleNamespace(key=KEY.public_key())
    monkeypatch.setattr(
        security,
        "get_jwks_client",
        lambda: SimpleNamespace(get_signing_key_from_jwt=lambda _: signing_key),
    )
    rate_limit.memory_counter.counts.clear()
    get_holds().shows.clear()
    chat_memory.forget_all()
    cache.memory.clear()


@pytest.fixture
def storage():
    fake = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
async def db():
    async with get_session_factory()() as session:
        yield session


class Person:
    """Someone using the API with their own login."""

    def __init__(self, email: str, **claims) -> None:
        self.id = uuid.uuid4()
        self.email = email
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://test/api/v1",
            headers={"Authorization": f"Bearer {make_token(self.id, email, **claims)}"},
        )

    async def call(self, method: str, path: str, **kwargs) -> httpx.Response:
        return await self.client.request(method, path, **kwargs)

    async def apply(self, method: str = "POST", files=None, **changes) -> httpx.Response:
        form = {
            "full_name": "Asha Rao",
            "phone": "+91 98765 43210",
            "business_name": "Coral Screens",
            "business_address": "27 Beach Road, Chennai 600004",
            **changes,
        }
        files = files or [("documents", ("licence.pdf", PDF, "application/pdf"))]
        return await self.call(method, "/vendor/application", data=form, files=files)


@pytest.fixture
def visitor():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test/api/v1")


@pytest.fixture
async def customer():
    person = Person("customer@test.example")
    assert (await person.call("GET", "/me")).status_code == 200
    return person


@pytest.fixture
async def admin(db):
    person = Person("admin@test.example")
    await person.call("GET", "/me")
    await db.execute(update(UserRole).where(UserRole.user_id == person.id).values(role="ADMIN"))
    await db.commit()
    return person


async def vendor_id_of(admin: Person, email: str) -> str:
    reply = await admin.call("GET", "/admin/vendors", params={"search": email})
    return reply.json()["items"][0]["id"]


@pytest.fixture
async def applicant(storage):
    person = Person("vendor@test.example")
    assert (await person.apply()).status_code == 201
    return person


@pytest.fixture
async def vendor(applicant, admin):
    vendor_id = await vendor_id_of(admin, applicant.email)
    assert (await admin.call("POST", f"/admin/vendors/{vendor_id}/approve")).status_code == 204
    return applicant


@pytest.fixture
async def other_vendor(storage, admin):
    person = Person("rival@test.example")
    assert (await person.apply(business_name="Rival Screens")).status_code == 201
    vendor_id = await vendor_id_of(admin, person.email)
    assert (await admin.call("POST", f"/admin/vendors/{vendor_id}/approve")).status_code == 204
    return person


@pytest.fixture
async def city(db):
    row = City(name="Chennai", state="Tamil Nadu", latitude=13.0827, longitude=80.2707)
    db.add(row)
    await db.commit()
    return row


def movie_body(**changes) -> dict:
    return {
        "title": "Paper Lanterns",
        "description": "Two sisters reopen their family's lantern shop.",
        "duration_min": 105,
        "release_date": "2026-01-01",
        "age_rating": "U",
        "genres": ["Drama"],
        "languages": ["Tamil", "English"],
        "formats": ["2D"],
        **changes,
    }


ROWS = [
    {"label": "A", "category": "SILVER", "cells": [True, True, False, True]},
    {"label": "B", "category": "GOLD", "cells": [True, False, False, True]},
]
PRICES = {"SILVER": 15000, "GOLD": 22000}


class Cinema:
    """One vendor's theatre, screen and movie, ready for shows."""

    def __init__(self, owner: Person) -> None:
        self.owner = owner

    async def make(self, path: str, body: dict) -> str:
        reply = await self.owner.call("POST", path, json=body)
        assert reply.status_code == 201, reply.text
        return reply.json()["id"]

    async def build(self, city: City, title: str) -> "Cinema":
        self.theatre = await self.make(
            "/vendor/theatres",
            {
                "name": "Coral Marina",
                "city_id": str(city.id),
                "address": "27 Beach Road, Chennai",
                "latitude": 13.05,
                "longitude": 80.28,
                "facilities": ["Parking"],
            },
        )
        body = {"name": "Screen 1", "screen_type": "Standard"}
        self.screen = await self.make(f"/vendor/theatres/{self.theatre}/screens", body)
        layout = {"rows": ROWS}
        reply = await self.owner.call("PUT", f"/vendor/screens/{self.screen}/layout", json=layout)
        assert reply.status_code == 204, reply.text
        self.movie = await self.make("/vendor/movies", movie_body(title=title))
        path = f"/vendor/theatres/{self.theatre}/movies/{self.movie}"
        assert (await self.owner.call("PUT", path)).status_code == 204
        return self

    def show_body(self, hours: float = 48, **changes) -> dict:
        starts = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=hours)
        return {
            "movie_id": self.movie,
            "screen_id": self.screen,
            "language": "Tamil",
            "format": "2D",
            "starts_at": starts.isoformat(),
            "prices": PRICES,
            **changes,
        }

    async def schedule(self, hours: float = 48, **changes) -> httpx.Response:
        body = self.show_body(hours, **changes)
        return await self.owner.call("POST", "/vendor/shows", json=body)

    async def show(self, hours: float = 48) -> str:
        reply = await self.schedule(hours)
        assert reply.status_code == 201, reply.text
        return reply.json()["ids"][0]


@pytest.fixture
async def cinema(vendor, city):
    return await Cinema(vendor).build(city, "Paper Lanterns")


@pytest.fixture
async def rival(other_vendor, city):
    return await Cinema(other_vendor).build(city, "Rival Movie")


async def book(db, show_id: str, person: Person, seat_id: str | None = None) -> Booking:
    """A confirmed booking of one seat, written directly until Phase 6 adds the real way."""
    show = await db.get_one(Show, uuid.UUID(show_id))
    seats = select(Seat).where(Seat.screen_id == show.screen_id)
    if seat_id:
        seats = seats.where(Seat.id == uuid.UUID(seat_id))
    seat = await db.scalar(seats.limit(1))
    booking = Booking(
        id=uuid.uuid4(), booking_code=uuid.uuid4().hex[:12], user_id=person.id, show_id=show.id,
        status="CONFIRMED", ticket_paise=15000, fee_paise=500, tax_paise=90, total_paise=15590,
        ticket_token=uuid.uuid4().hex,
    )  # fmt: skip
    db.add(booking)
    await db.flush()
    db.add(
        BookingSeat(
            booking_id=booking.id, show_id=show.id, screen_id=show.screen_id, seat_id=seat.id,
            category=seat.category, price_paise=15000,
        )
    )  # fmt: skip
    await db.commit()
    return booking
