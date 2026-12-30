"""Preferences, and movie suggestions that say why."""

import uuid
from collections import Counter

import pytest
from sqlalchemy import update

from app.models import Booking, MovieReview, Show, ShowStatus, VendorProfile
from app.services.movie_suggestions import WEIGHTS, Option, Taste, judge
from tests.conftest import Cinema, Person, book, movie_body

LIKES = {"genres": ["Thriller"], "languages": ["Tamil"], "formats": []}


async def add_movie(cinema: Cinema, title: str, hours: float = 48, language="Tamil", **changes):
    """Another movie at the same theatre, with one show."""
    movie = await cinema.make("/vendor/movies", movie_body(title=title, **changes))
    await cinema.owner.call("PUT", f"/vendor/theatres/{cinema.theatre}/movies/{movie}")
    reply = await cinema.schedule(hours, movie_id=movie, language=language)
    assert reply.status_code == 201, reply.text
    return movie, reply.json()["ids"][0]


async def suggested(person: Person, city, **params) -> dict:
    params = {"city_id": str(city.id), **params}
    reply = await person.call("GET", "/me/recommendations", params=params)
    assert reply.status_code == 200, reply.text
    return reply.json()


def titles(answer: dict) -> list[str]:
    return [item["title"] for item in answer["items"]]


async def test_preferences_are_saved_and_checked(customer):
    empty = {"genres": [], "languages": [], "formats": []}
    assert (await customer.call("GET", "/me/preferences")).json() == empty
    for body in (LIKES, {**LIKES, "genres": ["Drama", "Comedy", "Drama"]}):
        assert (await customer.call("PUT", "/me/preferences", json=body)).status_code == 200
    saved = (await customer.call("GET", "/me/preferences")).json()
    assert saved == {"genres": ["Comedy", "Drama"], "languages": ["Tamil"], "formats": []}
    wrong = await customer.call("PUT", "/me/preferences", json={"genres": ["Cooking"]})
    assert (wrong.status_code, list(wrong.json()["error"]["fields"])) == (422, ["genres"])
    other = Person("other@test.example")
    assert (await other.call("GET", "/me/preferences")).json() == empty


async def test_only_customers_get_suggestions(visitor, vendor, admin, city):
    where = {"city_id": str(city.id)}
    for path in ("/me/recommendations", "/me/preferences"):
        assert (await visitor.get(path, params=where)).status_code == 401
        for person in (vendor, admin):
            assert (await person.call("GET", path, params=where)).status_code == 403


async def test_a_new_customer_sees_the_best_rated(customer, cinema, city, db):
    await cinema.show()
    liked, _ = await add_movie(cinema, "Well Liked", hours=72)
    db.add(MovieReview(movie_id=uuid.UUID(liked), user_id=customer.id, rating=5))
    await db.commit()
    answer = await suggested(customer, city)
    assert (answer["based_on"], answer["has_preferences"]) == ("city", False)
    assert [(item["title"], item["reason"]) for item in answer["items"]] == [
        ("Well Liked", "Rated 5.0 by 1 person"),
        ("Paper Lanterns", "Showing now in Chennai"),
    ]
    assert len((await suggested(customer, city, limit=1))["items"]) == 1


async def test_choices_and_bookings_change_the_order(customer, cinema, city, db):
    first = await cinema.show()  # a Tamil drama
    await add_movie(cinema, "Night Ferry", hours=72, genres=["Thriller", "Crime"])
    await add_movie(cinema, "Old Songs", hours=96, genres=["Drama"], language="English")
    await customer.call("PUT", "/me/preferences", json=LIKES)
    answer = await suggested(customer, city)
    # The English drama matches nothing they like, so it isn't suggested.
    assert titles(answer) == ["Night Ferry", "Paper Lanterns"]
    assert answer["items"][0]["reason"] == "Because you like Thriller"
    assert (answer["based_on"], answer["has_preferences"]) == ("you", True)

    await book(db, first, customer)
    answer = await suggested(customer, city)
    assert "Paper Lanterns" not in titles(answer)  # already booked
    reasons = {item["title"]: item["reason"] for item in answer["items"]}
    assert reasons == {
        "Night Ferry": "Because you like Thriller and booked one Tamil movie",
        "Old Songs": "Because you booked one Drama movie",
    }
    # Someone else's bookings change nothing for me.
    other = Person("other@test.example")
    assert (await suggested(other, city))["based_on"] == "city"
    # A cancelled booking no longer counts.
    await db.execute(update(Booking).values(status="CANCELLED"))
    await db.commit()
    assert "Paper Lanterns" in titles(await suggested(customer, city))


async def test_only_movies_someone_can_book_here(customer, cinema, city, db):
    show = uuid.UUID(await cinema.show())
    assert titles(await suggested(customer, city)) == ["Paper Lanterns"]
    missing = await customer.call(
        "GET", "/me/recommendations", params={"city_id": str(uuid.uuid4())}
    )
    assert missing.status_code == 404

    async def after(change) -> list[str]:
        await db.execute(change)
        await db.commit()
        return titles(await suggested(customer, city))

    of_show = update(Show).where(Show.id == show)
    assert await after(of_show.values(status=ShowStatus.CANCELLED)) == []
    assert await after(of_show.values(status=ShowStatus.CLOSED)) == []
    assert await after(of_show.values(status=ShowStatus.SCHEDULED)) == ["Paper Lanterns"]
    assert await after(update(VendorProfile).values(status="SUSPENDED")) == []


async def test_a_sold_out_movie_is_not_suggested(customer, cinema, city, db, visitor):
    show = await cinema.show()
    other = Person("other@test.example")
    await other.call("GET", "/me")
    hall = (await visitor.get(f"/shows/{show}/seats")).json()
    for seat in hall["seats"]:
        assert titles(await suggested(customer, city)) == ["Paper Lanterns"]
        await book(db, show, other, seat["id"])
    assert titles(await suggested(customer, city)) == []


def test_the_formula():
    assert sum(WEIGHTS.values()) == 100
    booked = {uuid.uuid4(), uuid.uuid4()}
    fan = Taste(["Drama"], ["Tamil"], ["3D"], booked, Counter(Drama=2), Counter(Tamil=2))
    ideal = Option(["Drama"], {"Tamil"}, {"3D"}, 5.0, 100_000)
    reason = "Because you like Drama and booked two Drama movies. Rated 5.0 by 100000 people"
    assert judge(ideal, fan, "Chennai") == (100, reason, True)
    unlike = Option(["Horror"], {"Hindi"}, {"2D"}, 1.0, 100_000)
    assert judge(unlike, fan, "Chennai")[::2] == (0, False)
    # One 5-star review doesn't beat many good ones.
    one, many = Option([], rating=5.0, reviews=1), Option([], rating=4.6, reviews=60)
    assert judge(one, Taste(), "Chennai")[0] < judge(many, Taste(), "Chennai")[0]


@pytest.mark.parametrize(
    ("taste", "reason"),
    [
        (Taste(["Drama", "Crime", "Family"]), "Because you like Drama and Crime"),
        (Taste(["Horror"], ["Tamil", "English"]), "Because you like Tamil"),
        (Taste(formats=["2D"]), "Because you like 2D"),
        (Taste(["Horror"]), "Showing now in Kochi"),
    ],
)
def test_reasons_name_only_what_matched(taste, reason):
    option = Option(["Family", "Crime", "Drama"], {"Tamil"}, {"2D"})
    assert judge(option, taste, "Kochi")[1] == reason
