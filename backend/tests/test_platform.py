"""Database rules, limits, errors and settings."""

import asyncio
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import async_database_url, get_engine
from app.models import (
    Booking,
    BookingSeat,
    City,
    Movie,
    Screen,
    Seat,
    Show,
    Theatre,
    User,
    VendorProfile,
)

NOON = datetime(2030, 1, 1, 12, tzinfo=UTC)


async def make_show(db):
    """Two screens with one seat each, and a show on the first."""
    ids = {name: uuid.uuid4() for name in ("user", "vendor", "city", "theatre", "movie", "show")}
    screens, seats = [uuid.uuid4(), uuid.uuid4()], [uuid.uuid4(), uuid.uuid4()]
    db.add_all([
        User(id=ids["user"], email="a@test.example"),
        City(id=ids["city"], name="Testville", state="T", latitude=1, longitude=1),
        Movie(id=ids["movie"], title="M", description="d", duration_min=90, age_rating="U",
              release_date=date(2030, 1, 1), genres=[], languages=[], formats=[]),
    ])  # fmt: skip
    await db.flush()
    db.add(VendorProfile(id=ids["vendor"], user_id=ids["user"], business_name="B",
                         business_address="A"))  # fmt: skip
    await db.flush()
    db.add(Theatre(id=ids["theatre"], vendor_id=ids["vendor"], city_id=ids["city"], name="T",
                   address="A", latitude=1, longitude=1))  # fmt: skip
    await db.flush()
    for number, (screen, seat) in enumerate(zip(screens, seats, strict=True)):
        db.add(Screen(id=screen, theatre_id=ids["theatre"], name=str(number),
                      screen_type="Standard", row_count=1, column_count=1))  # fmt: skip
        await db.flush()
        db.add(Seat(id=seat, screen_id=screen, row_label="A", seat_number=1, grid_row=0,
                    grid_col=0, category="GOLD"))  # fmt: skip
    db.add(new_show(ids["movie"], screens[0], NOON, id=ids["show"]))
    await db.commit()
    return ids, screens, seats


def new_show(movie, screen, starts, **extra):
    return Show(movie_id=movie, screen_id=screen, language="Tamil", format="2D",
                starts_at=starts, ends_at=starts + timedelta(hours=2), **extra)  # fmt: skip


async def book(db, ids, screen, seat):
    booking = Booking(
        id=uuid.uuid4(), booking_code=uuid.uuid4().hex[:12], user_id=ids["user"],
        show_id=ids["show"], ticket_paise=100, fee_paise=0, tax_paise=0, total_paise=100,
        ticket_token=uuid.uuid4().hex,
    )  # fmt: skip
    db.add(booking)
    await db.flush()
    sold = BookingSeat(booking_id=booking.id, show_id=ids["show"], screen_id=screen,
                       seat_id=seat, category="GOLD", price_paise=100)  # fmt: skip
    db.add(sold)
    await db.commit()
    return sold


async def test_database_refuses_a_double_booking_until_it_is_cancelled(db):
    ids, screens, seats = await make_show(db)
    sold = await book(db, ids, screens[0], seats[0])
    sold_id = sold.id
    with pytest.raises(IntegrityError, match="uq_active_show_seat"):
        await book(db, ids, screens[0], seats[0])
    await db.rollback()
    (await db.get(BookingSeat, sold_id)).status = "CANCELLED"
    await db.commit()
    await book(db, ids, screens[0], seats[0])


async def test_database_refuses_a_seat_from_another_screen(db):
    ids, screens, seats = await make_show(db)
    with pytest.raises(IntegrityError, match="fk_booking_seats_seat_id"):
        await book(db, ids, screens[0], seats[1])


async def test_database_refuses_overlapping_shows(db):
    ids, screens, _ = await make_show(db)
    db.add(new_show(ids["movie"], screens[0], NOON + timedelta(hours=2)))
    await db.commit()
    db.add(new_show(ids["movie"], screens[0], NOON + timedelta(hours=1)))
    with pytest.raises(IntegrityError, match="ex_shows_no_screen_overlap"):
        await db.commit()


async def test_every_table_is_closed_to_browsers():
    async with get_engine().connect() as connection:
        open_tables = await connection.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND NOT rowsecurity")
        )
        assert list(open_tables) == []


async def test_too_many_requests_gives_429(visitor, monkeypatch):
    monkeypatch.setattr(get_settings(), "requests_per_minute", 5)
    replies = [await visitor.get("/cities") for _ in range(12)]
    refused = [reply for reply in replies if reply.status_code == 429]
    assert [reply.status_code for reply in replies[:5]] == [200] * 5
    assert refused
    assert refused[0].json()["error"]["code"] == "TOO_MANY_REQUESTS"
    assert int(refused[0].headers["Retry-After"]) >= 1


async def test_errors_share_one_shape_and_browsers_can_read_them(visitor):
    reply = await visitor.get("/nothing-here", headers={"Origin": "http://localhost:5173"})
    assert reply.status_code == 404
    assert reply.json()["error"]["code"] == "NOT_FOUND"
    assert reply.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = await visitor.get("/cities", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


async def test_first_visit_many_requests_at_once(visitor):
    from tests.conftest import Person

    person = Person("new@test.example")
    replies = await asyncio.gather(*(person.call("GET", "/me") for _ in range(5)))
    assert {reply.status_code for reply in replies} == {200}


async def test_search_treats_symbols_as_plain_text(admin):
    reply = await admin.call("GET", "/admin/users", params={"search": "%' OR 1=1 --"})
    assert reply.json()["total"] == 0


def test_supabase_addresses_are_understood():
    url, options = async_database_url("postgresql://u:p@host:6543/db?sslmode=require")
    assert url.drivername == "postgresql+asyncpg"
    assert options["ssl"] == "require"
    assert options["statement_cache_size"] == 0
    assert "sslmode" not in url.query
