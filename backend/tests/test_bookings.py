"""From a held seat to a paid ticket, and back again by cancelling."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select, update

from app.core.config import Settings
from app.core.database import get_session_factory
from app.core.errors import AppError
from app.models import (
    Booking,
    BookingSeat,
    Payment,
    Seat,
    Show,
    User,
    VendorProfile,
)
from app.services import bookings as service
from app.services.holds import get_holds
from tests.conftest import PRICES, ROWS, Person, book
from tests.test_seats import hold, problem, seat_ids, states


@pytest.fixture
async def second():
    person = Person("second@test.example")
    assert (await person.call("GET", "/me")).status_code == 200
    return person


async def start(person, show_id):
    return await person.call("POST", "/bookings", json={"show_id": str(show_id)})


async def pay(person, booking_id, outcome="success", key=None):
    body = {"request_key": key or str(uuid.uuid4()), "outcome": outcome}
    return await person.call("POST", f"/bookings/{booking_id}/pay", json=body)


async def reserve(person, show_id, *names) -> dict:
    """Holds seats and starts a booking for them."""
    ids = await seat_ids(person, show_id)
    held = await hold(person, show_id, *(ids[name] for name in names))
    assert held.status_code == 200, held.text
    reply = await start(person, show_id)
    assert reply.status_code == 201, reply.text
    return reply.json()


async def buy(person, show_id, *names) -> dict:
    booking = await reserve(person, show_id, *names)
    reply = await pay(person, booking["id"])
    assert reply.status_code == 200, reply.text
    return reply.json()["booking"]


async def payments(db, booking_id) -> list[tuple[str, int]]:
    rows = await db.execute(
        select(Payment.status, Payment.amount_paise)
        .where(Payment.booking_id == uuid.UUID(booking_id))
        .order_by(Payment.created_at)
    )
    return [tuple(row) for row in rows]


def test_percentages_round_to_whole_paise():
    assert service.percent_of(37000, 5) == 1850
    assert service.percent_of(1850, 18) == 333
    assert service.percent_of(10, 5) == 1
    assert service.percent_of(9, 5) == 0


async def test_the_whole_journey(cinema, customer, second, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1", "B2")
    assert booking["status"] == "PENDING"
    assert [seat["label"] for seat in booking["seats"]] == ["A1", "B2"]
    amounts = [booking[f"{name}_paise"] for name in ("ticket", "fee", "tax", "total")]
    assert amounts == [37000, 1850, 333, 39183]
    assert 295 <= booking["seconds_left"] <= 300
    assert booking["booking_code"].startswith("CV") and len(booking["booking_code"]) == 10
    path = f"/bookings/{booking['id']}"
    assert problem(await customer.call("GET", f"{path}/ticket")) == (409, "NO_TICKET")
    assert (await states(second, show_id))["A1"] == "PROCESSING"

    reply = (await pay(customer, booking["id"])).json()
    assert reply["paid"] and reply["booking"]["status"] == "CONFIRMED"
    assert reply["booking"]["seconds_left"] is None and reply["booking"]["can_cancel"]
    assert (await states(second, show_id))["A1"] == "BOOKED"
    assert await get_holds().current(uuid.UUID(show_id)) == {}
    assert await payments(db, booking["id"]) == [("SUCCEEDED", 39183)]
    ticket = (await customer.call("GET", f"{path}/ticket")).json()
    assert ticket["booking_code"] == booking["booking_code"]
    assert len(ticket["qr_text"]) > 50
    assert customer.email not in ticket["qr_text"] and str(customer.id) not in ticket["qr_text"]
    ids = await seat_ids(second, show_id)
    assert problem(await hold(second, show_id, ids["A1"])) == (409, "SEATS_TAKEN")


async def test_a_failed_payment_can_be_tried_again(cinema, customer, second, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    reply = (await pay(customer, booking["id"], "failure")).json()
    assert not reply["paid"] and reply["booking"]["status"] == "PENDING"
    assert (await states(second, show_id))["A1"] == "PROCESSING"
    assert (await pay(customer, booking["id"])).json()["paid"]
    assert [status for status, _ in await payments(db, booking["id"])] == ["FAILED", "SUCCEEDED"]


async def test_the_same_request_twice_pays_once(cinema, customer, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    failed = str(uuid.uuid4())
    for _ in range(2):
        assert not (await pay(customer, booking["id"], "failure", failed)).json()["paid"]
    key = str(uuid.uuid4())
    replies = await asyncio.gather(*(pay(customer, booking["id"], key=key) for _ in range(5)))
    assert {reply.status_code for reply in replies} == {200}
    assert (await pay(customer, booking["id"])).json()["paid"]
    assert [status for status, _ in await payments(db, booking["id"])] == ["FAILED", "SUCCEEDED"]


async def test_starting_twice_gives_one_booking(cinema, customer, db):
    show_id = await cinema.show()
    first = await reserve(customer, show_id, "A1")
    again = await asyncio.gather(*(start(customer, show_id) for _ in range(4)))
    assert {reply.json()["id"] for reply in again} == {first["id"]}
    # Different seats make a new booking and the old one stops working.
    other = await reserve(customer, show_id, "A2")
    assert other["id"] != first["id"]
    assert problem(await pay(customer, first["id"])) == (410, "HOLD_EXPIRED")
    assert (await pay(customer, other["id"])).json()["paid"]


async def test_paying_after_the_hold_has_ended(cinema, customer, second, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    get_holds().shows.clear()
    assert problem(await pay(customer, booking["id"])) == (410, "HOLD_EXPIRED")
    assert await payments(db, booking["id"]) == []
    reply = await customer.call("GET", f"/bookings/{booking['id']}")
    assert reply.json()["status"] == "EXPIRED"
    assert (await buy(second, show_id, "A1"))["status"] == "CONFIRMED"
    assert problem(await start(customer, show_id)) == (410, "HOLD_EXPIRED")


async def test_an_old_booking_cannot_use_a_newer_hold(cinema, customer, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    past = datetime.now(UTC) - timedelta(seconds=1)
    await db.execute(update(Booking).values(expires_at=past))
    await db.commit()
    reply = await customer.call("GET", f"/bookings/{booking['id']}")
    assert (reply.json()["status"], reply.json()["seconds_left"]) == ("EXPIRED", None)
    assert problem(await pay(customer, booking["id"])) == (410, "HOLD_EXPIRED")


async def test_fifty_people_pay_for_one_seat(cinema, customer, db, monkeypatch):
    """Even if every hold check were wrong, the database allows one booking."""
    show_id = uuid.UUID(await cinema.show())
    show = await db.get_one(Show, show_id)
    seat = await db.scalar(select(Seat).where(Seat.screen_id == show.screen_id).limit(1))
    people = [User(id=uuid.uuid4(), email=f"p{n}@test.example") for n in range(50)]
    db.add_all(people)
    await db.flush()
    made = []
    for person in people:
        booking = Booking(
            id=uuid.uuid4(), booking_code=uuid.uuid4().hex[:12], user_id=person.id,
            show_id=show_id, ticket_token=uuid.uuid4().hex,
            expires_at=datetime.now(UTC) + timedelta(minutes=5), **service.price(15000),
        )  # fmt: skip
        db.add(booking)
        await db.flush()
        db.add(
            BookingSeat(
                booking_id=booking.id, show_id=show_id, screen_id=show.screen_id,
                seat_id=seat.id, category=seat.category, price_paise=15000, status="PENDING",
            )
        )  # fmt: skip
        made.append((person, booking.id))
    await db.commit()

    async def everyone_holds_it(*_):
        return {str(seat.id)}, 0

    monkeypatch.setattr(service, "held_by", everyone_holds_it)

    async def attempt(person, booking_id):
        async with get_session_factory()() as session:
            try:
                return (await service.pay(session, person, booking_id, "key-12345", True))[1]
            except AppError as exc:
                return exc.code

    results = await asyncio.gather(*(attempt(*item) for item in made))
    assert results.count(True) == 1 and results.count("SEATS_TAKEN") == 49
    assert await db.scalar(select(func.count(Payment.id))) == 1
    confirmed = select(func.count(BookingSeat.id)).where(BookingSeat.status == "CONFIRMED")
    assert await db.scalar(confirmed) == 1


async def test_a_seat_sold_during_payment_costs_nothing(cinema, customer, second, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1", "A2")
    ids = await seat_ids(customer, show_id)
    await book(db, show_id, second, ids["A1"])
    assert problem(await pay(customer, booking["id"])) == (409, "SEATS_TAKEN")
    assert await payments(db, booking["id"]) == []
    reply = await customer.call("GET", f"/bookings/{booking['id']}")
    assert reply.json()["status"] == "EXPIRED"
    assert (await states(customer, show_id))["A2"] == "AVAILABLE"


async def test_nobody_reaches_another_persons_booking(cinema, customer, second, visitor, admin):
    show_id = await cinema.show()
    booking = await buy(customer, show_id, "A1")
    path = f"/bookings/{booking['id']}"
    body = {"request_key": str(uuid.uuid4()), "outcome": "success"}
    calls = [("GET", path), ("POST", f"{path}/pay"), ("GET", f"{path}/ticket"),
             ("POST", f"{path}/cancel")]  # fmt: skip
    for method, url in calls:
        assert problem(await second.call(method, url, json=body)) == (404, "NOT_FOUND")
        assert (await visitor.request(method, url, json=body)).status_code == 401
        for person in (cinema.owner, admin):
            assert (await person.call(method, url, json=body)).status_code == 403
    assert (await second.call("GET", "/me/bookings")).json()["total"] == 0
    assert (await customer.call("GET", path)).json()["status"] == "CONFIRMED"


async def test_prices_sent_by_the_browser_are_ignored(cinema, customer):
    show_id = await cinema.show()
    ids = await seat_ids(customer, show_id)
    await hold(customer, show_id, ids["A1"])
    body = {"show_id": show_id, "total_paise": 1, "ticket_paise": 1, "status": "CONFIRMED"}
    booking = (await customer.call("POST", "/bookings", json=body)).json()
    assert (booking["ticket_paise"], booking["status"]) == (PRICES["SILVER"], "PENDING")


async def test_a_booking_keeps_the_price_it_started_with(cinema, customer):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    body = {"prices": {**PRICES, "SILVER": 99900}}
    await cinema.owner.call("PUT", f"/vendor/shows/{show_id}/prices", json=body)
    paid = (await pay(customer, booking["id"])).json()["booking"]
    assert (paid["ticket_paise"], paid["seats"][0]["price_paise"]) == (15000, 15000)


async def test_payment_stops_if_the_show_stops(cinema, customer, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    path = f"/vendor/shows/{show_id}"
    await cinema.owner.call("PATCH", f"{path}/availability", json={"open": False})
    assert problem(await pay(customer, booking["id"])) == (409, "SALES_CLOSED")
    await cinema.owner.call("PATCH", f"{path}/availability", json={"open": True})
    await db.execute(update(VendorProfile).values(status="SUSPENDED"))
    await db.commit()
    assert problem(await pay(customer, booking["id"])) == (404, "NOT_FOUND")
    await db.execute(update(VendorProfile).values(status="APPROVED"))
    await db.commit()
    assert (await cinema.owner.call("POST", f"{path}/cancel")).status_code == 204
    assert problem(await pay(customer, booking["id"])) == (409, "BOOKING_CANCELLED")
    assert await payments(db, booking["id"]) == []


async def test_cancelling_refunds_the_ticket_and_frees_the_seat(cinema, customer, second, db):
    show_id = await cinema.show()
    booking = await buy(customer, show_id, "A1")
    path = f"/bookings/{booking['id']}"
    replies = await asyncio.gather(*(customer.call("POST", f"{path}/cancel") for _ in range(3)))
    for reply in replies:
        data = reply.json()
        assert (data["status"], data["refund_paise"], data["can_cancel"]) == (
            "CANCELLED", 15000, False
        )  # fmt: skip
    refunds = [
        amount for status, amount in await payments(db, booking["id"]) if status != "SUCCEEDED"
    ]
    assert refunds == [15000]
    assert problem(await customer.call("GET", f"{path}/ticket")) == (409, "NO_TICKET")
    assert problem(await pay(customer, booking["id"])) == (409, "BOOKING_CANCELLED")
    assert (await buy(second, show_id, "A1"))["status"] == "CONFIRMED"


async def test_cancelling_closes_two_hours_before(cinema, customer):
    late = await buy(customer, await cinema.show(1.9), "A1")
    assert late["can_cancel"] is False
    refused = await customer.call("POST", f"/bookings/{late['id']}/cancel")
    assert problem(refused) == (409, "TOO_LATE")
    early = await buy(customer, await cinema.show(6), "A1")
    assert early["can_cancel"] is True


async def test_giving_up_an_unpaid_booking_frees_the_seats(cinema, customer, second, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    reply = await customer.call("POST", f"/bookings/{booking['id']}/cancel")
    assert reply.json()["status"] == "EXPIRED"
    assert (await states(second, show_id))["A1"] == "AVAILABLE"
    assert await payments(db, booking["id"]) == []


async def test_releasing_the_hold_also_ends_the_unpaid_booking(cinema, customer):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    await customer.call("DELETE", f"/shows/{show_id}/holds/mine")
    reply = await customer.call("GET", f"/bookings/{booking['id']}")
    assert reply.json()["status"] == "EXPIRED"


async def test_history_is_split_into_upcoming_and_past(cinema, customer, db):
    first = await buy(customer, await cinema.show(48), "A1")
    second = await buy(customer, await cinema.show(72), "A1")
    dropped = await buy(customer, await cinema.show(96), "A1")
    await customer.call("POST", f"/bookings/{dropped['id']}/cancel")
    waiting = await reserve(customer, await cinema.show(120), "A1")
    given_up = await reserve(customer, await cinema.show(144), "A1")
    await customer.call("POST", f"/bookings/{given_up['id']}/cancel")

    async def ids(when):
        reply = await customer.call("GET", "/me/bookings", params={"when": when})
        return [item["id"] for item in reply.json()["items"]]

    assert await ids("upcoming") == [first["id"], second["id"], waiting["id"]]
    assert await ids("past") == [dropped["id"]]
    old = datetime.now(UTC) - timedelta(days=2)
    await db.execute(
        update(Show)
        .where(Show.id == uuid.UUID(first["show_id"]))
        .values(starts_at=old, ends_at=old + timedelta(hours=2))
    )
    await db.commit()
    assert await ids("past") == [dropped["id"], first["id"]]
    # A past ticket can still be opened, even after the theatre closes.
    assert (await customer.call("GET", f"/bookings/{first['id']}")).status_code == 200


async def test_the_customer_sees_when_a_theatre_cancels(cinema, customer):
    show_id = await cinema.show()
    booking = await buy(customer, show_id, "A1")
    await cinema.owner.call("POST", f"/vendor/shows/{show_id}/cancel")
    data = (await customer.call("GET", f"/bookings/{booking['id']}")).json()
    assert (data["status"], data["show_status"]) == ("CANCELLED", "CANCELLED")
    assert data["refund_paise"] == booking["total_paise"]


async def test_an_abandoned_booking_does_not_lock_the_vendor(cinema, customer, db):
    show_id = await cinema.show()
    booking = await reserve(customer, show_id, "A1")
    layout = f"/vendor/screens/{cinema.screen}/layout"
    refused = await cinema.owner.call("PUT", layout, json={"rows": ROWS})
    assert problem(refused) == (409, "LAYOUT_LOCKED")
    await db.execute(update(Booking).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    await db.commit()
    detail = (await cinema.owner.call("GET", f"/vendor/shows/{show_id}")).json()
    assert detail["has_bookings"] is False
    changed = await cinema.owner.call("PUT", layout, json={"rows": ROWS})
    assert changed.status_code == 204, changed.text
    assert await db.scalar(select(func.count(BookingSeat.id))) == 0
    reply = await customer.call("GET", f"/bookings/{booking['id']}")
    assert reply.json()["status"] == "EXPIRED"


async def test_sales_count_only_paid_bookings(cinema, customer, second):
    show_id = await cinema.show()
    await buy(customer, show_id, "A1", "B1")
    await reserve(second, show_id, "A2")
    totals = (await cinema.owner.call("GET", "/vendor/dashboard")).json()
    assert (totals["bookings"], totals["tickets_sold"], totals["revenue_paise"]) == (1, 2, 37000)
    page = (await customer.call("GET", f"/shows/{show_id}")).json()
    assert page["available"] == page["seats"] - 2


async def test_bad_payment_requests(cinema, customer):
    booking = await reserve(customer, await cinema.show(), "A1")
    for body in ({}, {"outcome": "success"}, {"request_key": "short", "outcome": "success"},
                 {"request_key": "k" * 20, "outcome": "free"}):  # fmt: skip
        reply = await customer.call("POST", f"/bookings/{booking['id']}/pay", json=body)
        assert problem(reply) == (422, "INVALID_INPUT")


def test_production_needs_its_own_settings(monkeypatch):
    good = {"environment": "production", "database_url": "x", "supabase_url": "https://x.example",
            "supabase_secret_key": "x", "redis_url": "rediss://x",
            "cors_origins": "https://cineverse.example"}  # fmt: skip
    assert Settings(**good)
    for change in ({"redis_url": ""}, {"cors_origins": "http://localhost:5173"},
                   {"cors_origins": "*"}):  # fmt: skip
        with pytest.raises(ValidationError):
            Settings(**{**good, **change})


async def test_a_booking_refreshes_the_public_pages(cinema, customer, visitor, city):
    """Buying the last seats must take the theatre off the kept list of best theatres."""
    show = await cinema.show()
    where = {"city_id": str(city.id)}

    async def listed() -> int:
        reply = await visitor.get("/theatres/recommended", params=where)
        return len(reply.json()["items"])

    assert await listed() == 1
    await buy(customer, show, "A1", "A2", "A3", "B1", "B2")
    assert await listed() == 0
