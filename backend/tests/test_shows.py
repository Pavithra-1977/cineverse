"""Scheduling, prices, cancelling, and keeping vendors apart."""

import asyncio
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.models import Booking, BookingSeat, Payment, Show
from tests.conftest import PRICES, ROWS, book, movie_body


async def read(cinema, show_id: str) -> dict:
    return (await cinema.owner.call("GET", f"/vendor/shows/{show_id}")).json()


async def test_vendor_publishes_a_priced_show(cinema):
    seen = await read(cinema, await cinema.show())
    assert (seen["movie_title"], seen["screen_name"]) == ("Paper Lanterns", "Screen 1")
    assert (seen["status"], seen["seats"], seen["sold"]) == ("SCHEDULED", 5, 0)
    assert seen["prices"] == PRICES
    length = datetime.fromisoformat(seen["ends_at"]) - datetime.fromisoformat(seen["starts_at"])
    assert length == timedelta(minutes=105 + 15)
    listed = (await cinema.owner.call("GET", "/vendor/shows")).json()
    assert [item["id"] for item in listed["items"]] == [seen["id"]]


async def test_a_vendor_cannot_touch_another_vendors_records(cinema, rival):
    """Every endpoint that names a record, tried by the wrong vendor."""
    show = await rival.show()
    thief = cinema.owner
    theatre, screen = f"/vendor/theatres/{rival.theatre}", f"/vendor/screens/{rival.screen}"
    attempts = [
        ("GET", theatre, None),
        ("PATCH", theatre, {"name": "Stolen"}),
        ("POST", f"{theatre}/screens", {"name": "Extra", "screen_type": "Standard"}),
        ("PUT", f"{theatre}/movies/{cinema.movie}", None),
        ("DELETE", f"{theatre}/movies/{rival.movie}", None),
        ("GET", screen, None),
        ("PATCH", screen, {"name": "Stolen"}),
        ("PUT", f"{screen}/layout", {"rows": ROWS}),
        ("POST", "/vendor/shows", rival.show_body(100)),
        ("GET", f"/vendor/shows/{show}", None),
        ("PATCH", f"/vendor/shows/{show}", {"language": "English"}),
        ("PUT", f"/vendor/shows/{show}/prices", {"prices": {"SILVER": 100, "GOLD": 100}}),
        ("PATCH", f"/vendor/shows/{show}/availability", {"open": False}),
        ("POST", f"/vendor/shows/{show}/cancel", None),
    ]
    for method, path, body in attempts:
        reply = await thief.call(method, path, json=body)
        assert reply.status_code == 404, (method, path, reply.text)
    movie = f"/vendor/movies/{rival.movie}"
    assert (await thief.call("PUT", movie, json=movie_body(title="Stolen"))).status_code == 403
    files = {"poster": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")}
    assert (await thief.call("POST", f"{movie}/poster", files=files)).status_code == 403

    assert (await thief.call("GET", "/vendor/shows")).json()["total"] == 0
    assert len((await thief.call("GET", "/vendor/theatres")).json()) == 1
    seen = await read(rival, show)
    assert (seen["status"], seen["prices"]) == ("SCHEDULED", PRICES)


async def test_suspended_vendor_loses_access(cinema, admin):
    vendors = (await admin.call("GET", "/admin/vendors")).json()["items"]
    reason = {"reason": "Licence expired"}
    await admin.call("POST", f"/admin/vendors/{vendors[0]['id']}/suspend", json=reason)
    assert (await cinema.schedule()).status_code == 403


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"language": "Hindi"}, 422),
        ({"format": "3D"}, 422),
        ({"prices": {"SILVER": 15000}}, 422),
        ({"prices": {**PRICES, "PLATINUM": 30000}}, 422),
        ({"prices": {**PRICES, "GOLD": 0}}, 422),
        ({"prices": {**PRICES, "GOLD": 150.5}}, 422),
        ({"starts_at": "2030-01-01T10:00:00"}, 422),
        ({"days": 15}, 422),
    ],
    ids=["language", "format", "missing-price", "extra-price", "free", "part-paise",
         "no-time-zone", "too-many-days"],
)  # fmt: skip
async def test_bad_shows_are_refused(cinema, changes, status):
    assert (await cinema.schedule(**changes)).status_code == status


async def test_show_times_must_make_sense(cinema):
    for hours in (-1, 24 * 200):
        assert (await cinema.schedule(hours)).json()["error"]["code"] == "INVALID_TIME"
    later = movie_body(release_date="2099-01-01")
    await cinema.owner.call("PUT", f"/vendor/movies/{cinema.movie}", json=later)
    reply = await cinema.schedule()
    assert "releases on 01 Jan 2099" in reply.json()["error"]["message"]


async def test_movie_must_be_listed_at_the_theatre(cinema):
    path = f"/vendor/theatres/{cinema.theatre}/movies/{cinema.movie}"
    await cinema.owner.call("DELETE", path)
    assert (await cinema.schedule()).json()["error"]["code"] == "NOT_LISTED"


async def test_screen_without_seats_cannot_sell(cinema):
    body = {"name": "Screen 2", "screen_type": "Standard"}
    empty = await cinema.make(f"/vendor/theatres/{cinema.theatre}/screens", body)
    assert (await cinema.schedule(screen_id=empty)).json()["error"]["code"] == "NO_SEATS"


async def test_shows_on_a_screen_cannot_overlap(cinema):
    await cinema.show(48)
    reply = await cinema.schedule(49.9)  # ends at 50 h, counting cleaning
    assert (reply.status_code, reply.json()["error"]["code"]) == (409, "SCREEN_BUSY")
    await cinema.show(50.01)


async def test_ten_requests_for_one_slot_make_one_show(cinema):
    body = cinema.show_body()
    replies = await asyncio.gather(
        *(cinema.owner.call("POST", "/vendor/shows", json=body) for _ in range(10))
    )
    assert sorted(reply.status_code for reply in replies) == [201] + [409] * 9


async def test_repeating_a_show_is_all_or_nothing(cinema):
    await cinema.show(48 + 24 * 2)
    assert (await cinema.schedule(48, days=5)).status_code == 409
    assert (await cinema.owner.call("GET", "/vendor/shows")).json()["total"] == 1
    assert len((await cinema.schedule(48, days=2)).json()["ids"]) == 2


async def test_shows_can_be_listed_by_indian_day(cinema):
    seen = await read(cinema, await cinema.show())
    start = datetime.fromisoformat(seen["starts_at"]) + timedelta(hours=5, minutes=30)
    for shift, total in {0: 1, 1: 0, -1: 0}.items():
        day = (start + timedelta(days=shift)).date().isoformat()
        reply = await cinema.owner.call("GET", "/vendor/shows", params={"on": day})
        assert reply.json()["total"] == total


async def test_edit_reprice_close_and_reopen(cinema):
    show = await cinema.show()
    path = f"/vendor/shows/{show}"
    starts = cinema.show_body(49)["starts_at"]  # overlaps only itself
    changes = {"language": "English", "starts_at": starts}
    assert (await cinema.owner.call("PATCH", path, json=changes)).status_code == 204
    prices = {"prices": {"SILVER": 12000, "GOLD": 20000}}
    assert (await cinema.owner.call("PUT", f"{path}/prices", json=prices)).status_code == 204
    seen = await read(cinema, show)
    assert (seen["language"], seen["prices"]) == ("English", prices["prices"])
    for is_open, status in ((False, "CLOSED"), (True, "SCHEDULED")):
        await cinema.owner.call("PATCH", f"{path}/availability", json={"open": is_open})
        assert (await read(cinema, show))["status"] == status


async def test_booked_show_cannot_move_but_can_be_repriced(cinema, customer, db):
    show = await cinema.show()
    booking = await book(db, show, customer)
    path = f"/vendor/shows/{show}"
    reply = await cinema.owner.call("PATCH", path, json={"language": "English"})
    assert (reply.status_code, reply.json()["error"]["code"]) == (409, "HAS_BOOKINGS")
    prices = {"prices": {"SILVER": 99900, "GOLD": 99900}}
    assert (await cinema.owner.call("PUT", f"{path}/prices", json=prices)).status_code == 204
    paid = select(BookingSeat.price_paise).where(BookingSeat.booking_id == booking.id)
    assert await db.scalar(paid) == 15000


async def test_cancelling_refunds_everyone_once(cinema, customer, db):
    show = await cinema.show()
    booking = await book(db, show, customer)
    path = f"/vendor/shows/{show}/cancel"
    replies = await asyncio.gather(*(cinema.owner.call("POST", path) for _ in range(4)))
    assert sorted(reply.status_code for reply in replies) == [204, 409, 409, 409]
    db.expire_all()
    await db.refresh(booking)
    assert booking.status == "CANCELLED" and booking.cancelled_at
    refunds = (await db.scalars(select(Payment).where(Payment.booking_id == booking.id))).all()
    assert [(item.status, item.amount_paise) for item in refunds] == [("REFUNDED", 15590)]
    assert await db.scalar(select(BookingSeat.status)) == "CANCELLED"
    assert (await read(cinema, show))["status"] == "CANCELLED"
    await cinema.show()  # the slot is free again


async def test_started_show_cannot_change(cinema, db):
    show = await cinema.show()
    start = datetime.fromisoformat((await read(cinema, show))["starts_at"]) - timedelta(hours=49)
    await db.execute(update(Show).values(starts_at=start, ends_at=start + timedelta(hours=2)))
    await db.commit()
    for method, end, body in (
        ("PATCH", "", {"language": "English"}),
        ("PUT", "/prices", {"prices": PRICES}),
        ("PATCH", "/availability", {"open": False}),
        ("POST", "/cancel", None),
    ):
        reply = await cinema.owner.call(method, f"/vendor/shows/{show}{end}", json=body)
        assert reply.json()["error"]["code"] == "SHOW_STARTED"
    assert await db.scalar(select(Booking.id)) is None
