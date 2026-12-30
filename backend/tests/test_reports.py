"""Sales figures match the booking records, and nobody sees figures that aren't theirs."""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from app.models import AuditLog, Booking, BookingSeat, IssueReport, VendorProfile
from app.services.shows import INDIA
from tests.conftest import movie_body
from tests.test_bookings import buy, reserve
from tests.test_seats import problem


async def get(person, path, **params) -> dict:
    reply = await person.call("GET", path, params=params)
    assert reply.status_code == 200, reply.text
    return reply.json()


async def paid_on(db, booking: dict, when: datetime) -> None:
    await db.execute(
        update(Booking).where(Booking.id == uuid.UUID(booking["id"])).values(confirmed_at=when)
    )
    await db.commit()


async def test_totals_match_the_booking_records(cinema, rival, customer, vendor, db):
    show_id, other_show = await cinema.show(), await rival.show()
    await buy(customer, show_id, "A1", "B2")
    await buy(customer, show_id, "A2")
    lost = await buy(customer, show_id, "A3")
    await buy(customer, other_show, "A1")
    assert (await customer.call("POST", f"/bookings/{lost['id']}/cancel")).status_code == 200
    await reserve(customer, show_id, "B1")  # Never paid, so never a sale.

    data = await get(vendor, "/vendor/analytics", days=7)
    assert (data["bookings"], data["tickets"], data["cancelled"]) == (2, 3, 1)
    assert data["revenue_paise"] == 15000 + 22000 + 15000
    assert len(data["days"]) == 7
    assert data["days"][-1] == {
        "day": str(datetime.now(INDIA).date()), "bookings": 2, "tickets": 3,
        "revenue_paise": 52000,
    }  # fmt: skip
    for part in ("days", "movies", "theatres", "categories"):
        assert sum(line["revenue_paise"] for line in data[part]) == 52000, part
        assert sum(line["tickets"] for line in data[part]) == 3, part
    assert [line["name"] for line in data["categories"]] == ["SILVER", "GOLD"]

    home = await get(vendor, "/vendor/dashboard")
    assert (home["bookings"], home["tickets_sold"], home["revenue_paise"]) == (2, 3, 52000)
    records = await db.scalar(
        select(func.sum(BookingSeat.price_paise)).where(
            BookingSeat.show_id == uuid.UUID(show_id), BookingSeat.status == "CONFIRMED"
        )
    )
    assert records == 52000


async def test_sales_use_indian_days_and_the_chosen_period(cinema, customer, vendor, db):
    show_id = await cinema.show()
    today = datetime.now(INDIA).replace(hour=0, minute=0, second=0, microsecond=0)
    early, late, old = [await buy(customer, show_id, seat) for seat in ("A1", "A2", "A3")]
    # Half past midnight in India is still the day before in UTC.
    await paid_on(db, early, today - timedelta(days=2) + timedelta(minutes=30))
    await paid_on(db, late, today - timedelta(days=2) - timedelta(minutes=1))
    await paid_on(db, old, today - timedelta(days=7) + timedelta(hours=12))
    data = await get(vendor, "/vendor/analytics", days=7)
    sold = {line["day"]: line["tickets"] for line in data["days"] if line["tickets"]}
    day = today.date()
    assert sold == {str(day - timedelta(days=2)): 1, str(day - timedelta(days=3)): 1}
    assert (await get(vendor, "/vendor/analytics", days=30))["tickets"] == 3
    assert problem(await vendor.call("GET", "/vendor/analytics?days=9999"))[0] == 422


async def test_figures_can_be_narrowed_to_one_theatre(cinema, rival, customer, vendor):
    await buy(customer, await cinema.show(), "A1")
    data = await get(vendor, "/vendor/analytics", theatre_id=cinema.theatre)
    assert data["tickets"] == 1
    reply = await vendor.call("GET", f"/vendor/analytics?theatre_id={rival.theatre}")
    assert problem(reply) == (404, "NOT_FOUND")


async def test_vendors_see_their_own_bookings_without_contact_details(
    cinema, rival, customer, vendor
):
    show_id, other_show = await cinema.show(), await rival.show()
    booking = await buy(customer, show_id, "B2", "A1")
    theirs = await buy(customer, other_show, "A1")
    reply = await vendor.call("GET", "/vendor/bookings")
    [item] = reply.json()["items"]
    assert item["booking_code"] == booking["booking_code"]
    assert item["seats"] == ["A1", "B2"]
    assert item["customer_name"] == "Test Person"
    assert item["ticket_paise"] == 37000
    assert customer.email not in reply.text
    assert not {"customer_email", "ticket_token", "total_paise"} & set(item)
    assert theirs["booking_code"] not in reply.text
    home = await get(vendor, "/vendor/dashboard")
    assert [row["booking_code"] for row in home["recent_bookings"]] == [booking["booking_code"]]
    assert [(row["id"], row["sold"], row["seats"]) for row in home["upcoming_shows"]] == [
        (show_id, 2, 5)
    ]
    assert customer.email not in str(home)

    reply = await vendor.call("GET", f"/vendor/bookings?show_id={other_show}")
    assert problem(reply) == (404, "NOT_FOUND")


async def test_vendor_bookings_can_be_searched_and_filtered(cinema, customer, vendor):
    show_id = await cinema.show()
    kept, dropped = await buy(customer, show_id, "A1"), await buy(customer, show_id, "A2")
    await customer.call("POST", f"/bookings/{dropped['id']}/cancel")
    await reserve(customer, show_id, "B1")

    async def codes(**params):
        return {
            item["booking_code"]
            for item in (await get(vendor, "/vendor/bookings", **params))["items"]
        }

    assert await codes() == {kept["booking_code"], dropped["booking_code"]}
    assert await codes(status="CANCELLED") == {dropped["booking_code"]}
    assert await codes(search=kept["booking_code"].lower()) == {kept["booking_code"]}
    assert await codes(search="lanterns", show_id=show_id, status="CONFIRMED") == {
        kept["booking_code"]
    }
    assert await codes(search="%") == set()


async def test_a_show_the_vendor_cancels_leaves_the_sales(cinema, customer, vendor):
    show_id = await cinema.show()
    await buy(customer, show_id, "A1")
    await reserve(customer, show_id, "A2")
    assert (await vendor.call("POST", f"/vendor/shows/{show_id}/cancel")).status_code == 204
    data = await get(vendor, "/vendor/analytics")
    # The unpaid booking is neither a sale nor a cancelled one.
    assert (data["tickets"], data["revenue_paise"], data["cancelled"]) == (0, 0, 1)
    home = await get(vendor, "/vendor/dashboard")
    assert home["upcoming_shows"] == [] and home["revenue_paise"] == 0


async def test_admin_monitoring(cinema, rival, customer, admin):
    show_id = await cinema.show()
    booking = await buy(customer, show_id, "A1", "B2")
    await buy(customer, await rival.show(), "A1")
    data = await get(admin, "/admin/analytics", days=7)
    assert (data["bookings"], data["tickets"], data["revenue_paise"]) == (2, 3, 52000)

    page = await get(admin, "/admin/theatres")
    assert page["total"] == 2
    mine = next(item for item in page["items"] if item["id"] == cinema.theatre)
    assert (mine["business_name"], mine["city"]) == ("Coral Screens", "Chennai")
    assert (mine["screens"], mine["upcoming_shows"], mine["tickets_sold"]) == (1, 1, 2)
    assert (await get(admin, "/admin/theatres", search="rival"))["total"] == 1

    page = await get(admin, "/admin/movies", search="paper")
    [movie] = page["items"]
    assert (movie["added_by"], movie["theatres"], movie["upcoming_shows"]) == (
        "Coral Screens",
        1,
        1,
    )
    assert (movie["tickets_sold"], movie["rating"], movie["reviews"]) == (2, None, 0)

    page = await get(admin, "/admin/shows", search="paper")
    assert [(item["id"], item["sold"], item["seats"]) for item in page["items"]] == [
        (show_id, 2, 5)
    ]
    assert (await get(admin, "/admin/shows", when="past"))["total"] == 0
    assert (await get(admin, "/admin/shows", when="cancelled"))["total"] == 0

    page = await get(admin, "/admin/bookings", search=booking["booking_code"])
    [item] = page["items"]
    assert (item["customer_email"], item["total_paise"]) == (customer.email, 39183)
    assert "ticket_token" not in item


async def test_admins_can_correct_a_shared_movie(cinema, admin, vendor, customer, db):
    await cinema.show()
    path = f"/admin/movies/{cinema.movie}"
    body = movie_body(title="Paper Lanterns", description="A corrected description of the movie.")
    assert (await admin.call("PATCH", path, json=body)).status_code == 204
    assert (await get(admin, path))["description"] == body["description"]
    # The rules that protect scheduled shows still apply.
    assert problem(await admin.call("PATCH", path, json={**body, "duration_min": 90})) == (
        409,
        "HAS_SHOWS",
    )
    assert problem(await admin.call("PATCH", f"/admin/movies/{uuid.uuid4()}", json=body))[0] == 404
    actions = list(await db.scalars(select(AuditLog.action)))
    assert actions.count("movie.correct") == 1
    [line, *_] = (await get(admin, "/admin/activity"))["items"]
    assert (line["action"], line["target"]) == ("movie.correct", "Paper Lanterns")


async def test_activity_names_who_did_what(admin, vendor, customer):
    await admin.call("PATCH", f"/admin/users/{customer.id}/status", json={"is_active": False})
    page = await get(admin, "/admin/activity")
    assert [(item["action"], item["target"]) for item in page["items"]][:2] == [
        ("user.disable", customer.email),
        ("vendor.approve", "Coral Screens"),
    ]


ISSUE = {"subject": "Wrong showtime", "description": "The 7 pm show started at 8 pm."}


async def test_reporting_and_answering_an_issue(customer, vendor, admin, db):
    reply = await customer.call("POST", "/issues", json={**ISSUE, "status": "RESOLVED"})
    assert reply.status_code == 201
    issue = reply.json()
    assert issue["status"] == "OPEN" and issue["admin_note"] is None
    assert (await vendor.call("POST", "/issues", json=ISSUE)).status_code == 201
    assert (await get(admin, "/admin/dashboard"))["open_issues"] == 2

    page = await get(admin, "/admin/issues", search=customer.email)
    [item] = page["items"]
    assert (item["reporter_email"], item["reporter_role"]) == (customer.email, "USER")
    change = {"status": "RESOLVED", "admin_note": "Thanks, the theatre has fixed it."}
    path = f"/admin/issues/{issue['id']}"
    assert (await admin.call("PATCH", path, json=change)).status_code == 204
    assert (await admin.call("PATCH", path, json=change)).status_code == 204
    [mine] = (await get(customer, "/me/issues"))["items"]
    assert (mine["status"], mine["admin_note"]) == ("RESOLVED", change["admin_note"])
    assert (await get(vendor, "/me/issues"))["items"][0]["status"] == "OPEN"
    assert (await get(admin, "/admin/issues", status="OPEN"))["total"] == 1
    assert (await get(admin, "/admin/issues"))["items"][-1]["id"] == issue["id"]
    logged = await db.scalars(select(AuditLog).where(AuditLog.target_type == "issue"))
    assert [log.action for log in logged] == ["issue.resolved"]


async def test_reports_are_checked_and_limited(customer, visitor, admin, db):
    for body in ({"subject": "Hi", "description": "x" * 20}, {**ISSUE, "description": "x" * 2001}):
        assert problem(await customer.call("POST", "/issues", json=body))[0] == 422
    assert (await visitor.post("/issues", json=ISSUE)).status_code == 401
    codes = [(await customer.call("POST", "/issues", json=ISSUE)).status_code for _ in range(6)]
    assert codes == [201] * 5 + [429]
    assert await db.scalar(select(func.count(IssueReport.id))) == 5
    assert problem(await admin.call("GET", f"/admin/issues/{uuid.uuid4()}")) == (404, "NOT_FOUND")


VENDOR_PATHS = ["/vendor/analytics", "/vendor/bookings"]
ADMIN_PATHS = [
    f"/admin/{name}"
    for name in (
        "analytics", "theatres", "movies", "shows", "bookings", "activity", "issues",
        f"movies/{uuid.uuid4()}", f"issues/{uuid.uuid4()}",
    )
]  # fmt: skip


@pytest.mark.parametrize("path", VENDOR_PATHS + ADMIN_PATHS)
async def test_only_the_right_role_gets_in(path, customer, vendor, admin, visitor):
    assert (await visitor.get(path)).status_code == 401
    assert problem(await customer.call("GET", path)) == (403, "NOT_ALLOWED")
    wrong = admin if path in VENDOR_PATHS else vendor
    assert problem(await wrong.call("GET", path)) == (403, "NOT_ALLOWED")


async def test_only_admins_change_issues_and_shared_movies(customer, vendor):
    for person in (customer, vendor):
        for path in (f"/admin/issues/{uuid.uuid4()}", f"/admin/movies/{uuid.uuid4()}"):
            reply = await person.call("PATCH", path, json={"status": "OPEN"})
            assert problem(reply) == (403, "NOT_ALLOWED")


async def test_a_suspended_vendor_loses_the_figures(vendor, admin, db):
    await db.execute(update(VendorProfile).values(status="SUSPENDED"))
    await db.commit()
    for path in VENDOR_PATHS:
        assert problem(await vendor.call("GET", path)) == (403, "VENDOR_SUSPENDED")
