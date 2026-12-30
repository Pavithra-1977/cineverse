"""What customers can browse, how theatres are ranked, and who can review."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from app.models import BookingSeat, City, Movie, Show, ShowStatus, Theatre
from app.services import cache
from app.services.ranking import Facts, fair_rating, score
from tests.conftest import Person, book, movie_body


async def get(visitor, path: str, **params) -> dict:
    reply = await visitor.get(path, params=params)
    assert reply.status_code == 200, reply.text
    return reply.json()


async def titles(visitor, **params) -> list[str]:
    return [item["title"] for item in (await get(visitor, "/movies", **params))["items"]]


async def test_showing_and_upcoming_are_separate(visitor, cinema, city):
    assert await titles(visitor, section="showing", city_id=city.id) == []
    await cinema.show()
    later = movie_body(title="Far Future", release_date="2099-01-01")
    await cinema.owner.call("POST", "/vendor/movies", json=later)
    assert await titles(visitor, section="showing", city_id=city.id) == ["Paper Lanterns"]
    assert await titles(visitor, section="upcoming", city_id=city.id) == ["Far Future"]
    assert await titles(visitor) == ["Far Future", "Paper Lanterns"]
    assert await titles(visitor, section="showing", city_id=uuid.uuid4()) == []


async def test_search_and_filters(visitor, cinema, city):
    credits = [{"kind": "CAST", "person_name": "Mira Sen", "credited_as": "Leela"}]
    body = movie_body(credits=credits)
    await cinema.owner.call("PUT", f"/vendor/movies/{cinema.movie}", json=body)
    await cinema.show()  # in Tamil, though the movie also exists in English
    expected = {
        ("search", "LANTERN"): 1, ("search", "mira"): 1, ("search", "%"): 0,
        ("genre", "Drama"): 1, ("genre", "Horror"): 0,
        ("language", "Tamil"): 1, ("language", "English"): 0,
        ("format", "2D"): 1, ("format", "3D"): 0,
    }  # fmt: skip
    for (name, value), count in expected.items():
        found = await titles(visitor, section="showing", city_id=city.id, **{name: value})
        assert len(found) == count, (name, value)
    assert await titles(visitor, language="English") == ["Paper Lanterns"]


async def test_prices_and_seats_come_from_the_vendor(visitor, cinema, customer, city, db):
    show = await cinema.show()
    await book(db, show, customer)
    card = await get(visitor, f"/movies/{cinema.movie}", city_id=city.id)
    assert (card["from_paise"], card["rating"], card["reviews"]) == (15000, None, 0)
    seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=city.id)
    [theatre] = seen["theatres"]
    [time] = theatre["shows"]
    assert (time["from_paise"], time["seats"], time["available"], time["open"]) == (
        15000,
        5,
        4,
        True,
    )
    assert [item["price_paise"] for item in time["categories"]] == [15000, 22000]
    page = await get(visitor, f"/shows/{show}")
    assert (page["theatre_name"], page["movie"]["title"]) == ("Coral Marina", "Paper Lanterns")
    listed = await get(visitor, f"/theatres/{cinema.theatre}/shows")
    assert [item["movie"]["title"] for item in listed["movies"]] == ["Paper Lanterns"]


async def test_price_of_a_removed_seat_type_is_not_shown(visitor, cinema, city):
    cheap_gold = {"SILVER": 15000, "GOLD": 100}
    show = (await cinema.schedule(prices=cheap_gold)).json()["ids"][0]
    only_silver = {"rows": [{"label": "A", "category": "SILVER", "cells": [True]}]}
    path = f"/vendor/screens/{cinema.screen}/layout"
    assert (await cinema.owner.call("PUT", path, json=only_silver)).status_code == 204
    assert (await get(visitor, f"/shows/{show}"))["from_paise"] == 15000
    assert (await get(visitor, f"/movies/{cinema.movie}"))["from_paise"] == 15000


async def test_days_follow_the_indian_calendar(visitor, cinema, city):
    await cinema.schedule(30, days=2)
    seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=city.id)
    first = datetime.now(UTC) + timedelta(hours=30 + 5.5)
    days = [(first + timedelta(days=day)).date().isoformat() for day in (0, 1)]
    assert (seen["dates"], seen["on"]) == (days, days[0])
    for day in days:
        seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=city.id, on=day)
        assert len(seen["theatres"][0]["shows"]) == 1


@pytest.mark.parametrize("change", ["cancel", "close-theatre", "suspend", "start"])
async def test_hidden_everywhere_when_not_available(visitor, cinema, city, admin, db, change):
    show = await cinema.show()
    if change == "cancel":
        await cinema.owner.call("POST", f"/vendor/shows/{show}/cancel")
    elif change == "close-theatre":
        await db.execute(update(Theatre).values(is_active=False))
    elif change == "start":
        now = datetime.now(UTC)
        await db.execute(update(Show).values(starts_at=now - timedelta(minutes=1)))
    else:
        [vendor] = (await admin.call("GET", "/admin/vendors")).json()["items"]
        reason = {"reason": "Licence expired"}
        await admin.call("POST", f"/admin/vendors/{vendor['id']}/suspend", json=reason)
    await db.commit()
    assert await titles(visitor, section="showing", city_id=city.id) == []
    assert (await visitor.get(f"/shows/{show}")).status_code == 404
    best = await get(visitor, "/theatres/recommended", city_id=city.id)
    assert best["items"] == []
    seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=city.id)
    assert (seen["dates"], seen["theatres"]) == ([], [])
    hidden = change in ("close-theatre", "suspend")
    listed = await get(visitor, "/theatres", city_id=city.id)
    assert listed["total"] == (0 if hidden else 1)
    page = await visitor.get(f"/theatres/{cinema.theatre}")
    assert page.status_code == (404 if hidden else 200)


async def test_closed_sales_are_listed_but_not_recommended(visitor, cinema, city, db):
    await cinema.show()
    await db.execute(update(Show).values(status=ShowStatus.CLOSED))
    await db.commit()
    seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=city.id)
    assert seen["theatres"][0]["shows"][0]["open"] is False
    assert (await get(visitor, "/theatres/recommended", city_id=city.id))["items"] == []


async def test_nearest_theatre_wins_when_the_rest_is_equal(visitor, cinema, rival, city, db):
    """The same visitor question from two places gives two different answers."""
    away = update(Theatre).where(Theatre.id == uuid.UUID(rival.theatre))
    await db.execute(away.values(latitude=13.20, longitude=80.10, name="Rival Hall"))
    await db.commit()
    await cinema.show()
    await rival.show()

    async def best(latitude, longitude):
        place = {"latitude": latitude, "longitude": longitude}
        seen = await get(visitor, "/theatres/recommended", city_id=city.id, **place)
        return seen["measured_from"], [item["name"] for item in seen["items"]]

    assert await best(13.05, 80.28) == ("you", ["Coral Marina", "Rival Hall"])
    assert await best(13.20, 80.10) == ("you", ["Rival Hall", "Coral Marina"])
    # Someone in Delhi looking at Chennai gets distances from the middle of Chennai.
    assert (await best(28.61, 77.20))[0] == "city"
    seen = await get(visitor, "/theatres/recommended", city_id=city.id, movie_id=rival.movie)
    assert [item["name"] for item in seen["items"]] == ["Rival Hall"]
    assert "km from the centre of Chennai, 1 show, tickets from ₹150" in seen["items"][0]["reason"]


def test_ranking_formula():
    def points(**changes):
        facts = dict(distance=5.0, rating=4.0, reviews=20, shows=5, price=20000, share_left=0.5)
        return score(Facts(**{**facts, **changes}), cheapest=10000)

    usual = points()
    assert 0 < usual < 100
    better = [
        {"distance": 1.0},
        {"rating": 5.0},
        {"shows": 10},
        {"price": 10000},
        {"share_left": 1},
    ]
    assert all(points(**change) > usual for change in better)
    assert (
        points(distance=0.0, rating=5.0, reviews=10**6, shows=10, price=10000, share_left=1) == 100
    )
    # One perfect review counts for less than many very good ones.
    assert fair_rating(5.0, 1) < fair_rating(4.5, 50)


async def test_theatre_list_search_and_facilities(visitor, cinema, city):
    for params, total in [({"search": "marina"}, 1), ({"search": "beach road"}, 1),
                          ({"search": "zzz"}, 0), ({"facility": "Parking"}, 1),
                          ({"facility": "Hearing loop"}, 0)]:  # fmt: skip
        assert (await get(visitor, "/theatres", city_id=city.id, **params))["total"] == total
    page = await get(visitor, f"/theatres/{cinema.theatre}")
    assert page["screens"] == ["Screen 1, Standard"]


async def test_unknown_things_are_not_found(visitor, city):
    nothing = uuid.uuid4()
    for path in (f"/movies/{nothing}", f"/theatres/{nothing}", f"/shows/{nothing}",
                 f"/movies/{nothing}/reviews", f"/theatres?city_id={nothing}"):  # fmt: skip
        assert (await visitor.get(path)).status_code == 404, path
    assert (await visitor.get("/theatres/recommended")).status_code == 422
    bad = {"city_id": city.id, "latitude": 91, "longitude": 0}
    assert (await visitor.get("/theatres/recommended", params=bad)).status_code == 422


async def test_one_movie_review_per_person(visitor, cinema, customer, vendor):
    path = f"/movies/{cinema.movie}"
    replies = await asyncio.gather(
        *(customer.call("POST", f"{path}/reviews", json={"rating": 2}) for _ in range(4))
    )
    assert {reply.status_code for reply in replies} == {204}
    better = {"rating": 5, "comment": "  Lovely.  "}
    assert (await customer.call("POST", f"{path}/reviews", json=better)).status_code == 204
    other = Person("second@test.example")
    await other.call("POST", f"{path}/reviews", json={"rating": 4})
    seen = await get(visitor, path)
    assert (seen["rating"], seen["reviews"]) == (4.5, 2)
    listed = await get(visitor, f"{path}/reviews")
    assert {(item["author"], item["comment"]) for item in listed["items"]} == {
        ("Test", "Lovely."), ("Test", None)
    }  # fmt: skip
    assert "email" not in listed["items"][0]
    assert (await customer.call("GET", f"{path}/my-review")).json()["rating"] == 5
    await customer.call("DELETE", f"{path}/my-review")
    assert (await get(visitor, path))["reviews"] == 1


async def test_who_can_review_a_movie(visitor, cinema, customer, vendor, admin, db):
    path, body = f"/movies/{cinema.movie}/reviews", {"rating": 5}
    assert (await visitor.post(path, json=body)).status_code == 401
    assert (await vendor.call("POST", path, json=body)).status_code == 403
    assert (await admin.call("POST", path, json=body)).status_code == 403
    for rating in (0, 6, 4.5, "5", None):
        assert (await customer.call("POST", path, json={"rating": rating})).status_code == 422
    await db.execute(update(Movie).values(release_date=datetime(2099, 1, 1).date()))
    await db.commit()
    assert (await customer.call("POST", path, json=body)).status_code == 403


async def test_only_people_who_went_can_review_a_theatre(visitor, cinema, customer, db):
    path, body = f"/theatres/{cinema.theatre}", {"rating": 4}
    show = await cinema.show()
    assert (await customer.call("POST", f"{path}/reviews", json=body)).status_code == 403
    await book(db, show, customer)
    assert (await customer.call("GET", f"{path}/my-review")).json()["allowed"] is False
    past = datetime.now(UTC) - timedelta(hours=5)
    await db.execute(update(Show).values(starts_at=past, ends_at=past + timedelta(hours=2)))
    await db.commit()
    assert (await customer.call("POST", f"{path}/reviews", json=body)).status_code == 204
    assert (await get(visitor, path))["rating"] == 4.0


async def test_sold_out_show_is_marked_and_not_recommended(visitor, cinema, customer, city, db):
    one_seat = {"rows": [{"label": "A", "category": "SILVER", "cells": [True]}]}
    await cinema.owner.call("PUT", f"/vendor/screens/{cinema.screen}/layout", json=one_seat)
    show = (await cinema.schedule(prices={"SILVER": 9000})).json()["ids"][0]
    await book(db, show, customer)
    seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=city.id)
    assert seen["theatres"][0]["shows"][0]["available"] == 0
    assert (await get(visitor, "/theatres/recommended", city_id=city.id))["items"] == []
    await db.execute(update(BookingSeat).values(status="CANCELLED"))
    await db.commit()
    await cache.forget()  # this change went around the backend, which normally does it
    assert len((await get(visitor, "/theatres/recommended", city_id=city.id))["items"]) == 1


async def test_theatres_are_kept_to_their_city(visitor, cinema, db):
    other = City(name="Kochi", state="Kerala", latitude=9.93, longitude=76.27)
    db.add(other)
    await db.commit()
    await cinema.show()
    assert (await get(visitor, "/theatres", city_id=other.id))["total"] == 0
    seen = await get(visitor, f"/movies/{cinema.movie}/shows", city_id=other.id)
    assert seen["theatres"] == []
    assert (await get(visitor, f"/movies/{cinema.movie}", city_id=other.id))["from_paise"] is None
