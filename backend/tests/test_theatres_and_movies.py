"""Theatres, screens, seat layouts, movies and posters."""

import asyncio

import pytest

from tests.conftest import PDF, PNG, ROWS, book, movie_body


async def test_theatre_can_be_added_read_and_edited(cinema):
    owner, path = cinema.owner, f"/vendor/theatres/{cinema.theatre}"
    changes = {"name": "Coral Grand", "facilities": ["Hearing loop", "Parking", "Parking"]}
    assert (await owner.call("PATCH", path, json=changes)).status_code == 204
    seen = (await owner.call("GET", path)).json()
    assert (seen["name"], seen["city"]) == ("Coral Grand", "Chennai")
    assert seen["facilities"] == ["Parking", "Hearing loop"]
    assert [screen["seat_count"] for screen in seen["screens"]] == [5]
    assert [movie["title"] for movie in seen["movies"]] == ["Paper Lanterns"]
    [row] = (await owner.call("GET", "/vendor/theatres")).json()
    assert (row["screens"], row["upcoming_shows"]) == (1, 0)


async def test_wrong_map_position_is_refused(cinema):
    swapped = {"latitude": 80.28, "longitude": 13.05}
    path = f"/vendor/theatres/{cinema.theatre}"
    reply = await cinema.owner.call("PATCH", path, json=swapped)
    assert (reply.status_code, reply.json()["error"]["code"]) == (422, "INVALID_POSITION")


async def test_theatre_with_upcoming_shows_cannot_close(cinema):
    path, close = f"/vendor/theatres/{cinema.theatre}", {"is_active": False}
    show = await cinema.show()
    assert (await cinema.owner.call("PATCH", path, json=close)).status_code == 409
    await cinema.owner.call("POST", f"/vendor/shows/{show}/cancel")
    assert (await cinema.owner.call("PATCH", path, json=close)).status_code == 204
    assert (await cinema.schedule()).json()["error"]["code"] == "THEATRE_CLOSED"


async def test_screen_names_are_unique_in_a_theatre(cinema):
    body = {"name": "Screen 1", "screen_type": "Premium"}
    path = f"/vendor/theatres/{cinema.theatre}/screens"
    reply = await cinema.owner.call("POST", path, json=body)
    assert (reply.status_code, reply.json()["error"]["code"]) == (409, "NAME_TAKEN")


async def test_layout_is_saved_exactly(cinema):
    seen = (await cinema.owner.call("GET", f"/vendor/screens/{cinema.screen}")).json()
    assert seen["layout"] == ROWS
    assert (seen["seat_count"], seen["categories"]) == (5, ["SILVER", "GOLD"])
    assert seen["locked"] is False


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [ROWS[0], ROWS[0]],
        [ROWS[0], {**ROWS[1], "cells": [True]}],
        [{**ROWS[0], "cells": [False, False]}],
        [{**ROWS[0], "category": "DIAMOND"}],
        [{**ROWS[0], "cells": [True] * 61}],
    ],
    ids=["empty", "same-label", "uneven", "no-seats", "unknown-type", "too-wide"],
)
async def test_bad_layouts_are_refused(cinema, rows):
    path = f"/vendor/screens/{cinema.screen}/layout"
    assert (await cinema.owner.call("PUT", path, json={"rows": rows})).status_code == 422


async def test_layout_locks_once_someone_has_booked(cinema, customer, db):
    show = await cinema.show()
    await book(db, show, customer)
    path = f"/vendor/screens/{cinema.screen}"
    assert (await cinema.owner.call("GET", path)).json()["locked"] is True
    reply = await cinema.owner.call("PUT", f"{path}/layout", json={"rows": ROWS})
    assert (reply.status_code, reply.json()["error"]["code"]) == (409, "LAYOUT_LOCKED")


async def test_new_seat_type_needs_a_price_in_upcoming_shows(cinema):
    await cinema.show()
    path = f"/vendor/screens/{cinema.screen}/layout"
    recliner = [*ROWS, {"label": "C", "category": "RECLINER", "cells": [True] * 4}]
    reply = await cinema.owner.call("PUT", path, json={"rows": recliner})
    assert (reply.status_code, reply.json()["error"]["code"]) == (409, "PRICES_MISSING")
    assert (await cinema.owner.call("PUT", path, json={"rows": ROWS[:1]})).status_code == 204


async def test_movie_details_and_search(cinema):
    credits = [{"kind": "CAST", "person_name": "Mira Sen", "credited_as": "Leela"}]
    body = movie_body(credits=credits, trailer_url="https://youtu.be/abcdefghijk?t=3")
    path = f"/vendor/movies/{cinema.movie}"
    assert (await cinema.owner.call("PUT", path, json=body)).status_code == 204
    seen = (await cinema.owner.call("GET", path)).json()
    assert seen["credits"] == credits
    assert seen["trailer_url"] == "https://www.youtube.com/watch?v=abcdefghijk"
    for search, total in {"lantern": 1, "%": 0, "nothing": 0}.items():
        reply = await cinema.owner.call("GET", "/vendor/movies", params={"search": search})
        assert reply.json()["total"] == total, search


@pytest.mark.parametrize(
    "changes",
    [
        {"trailer_url": "javascript:alert(1)"},
        {"trailer_url": "https://evil.example/watch?v=abcdefghijk"},
        {"genres": ["Nonsense"]},
        {"languages": []},
        {"duration_min": 5},
        {"title": "   "},
    ],
)
async def test_bad_movie_details_are_refused(vendor, changes):
    reply = await vendor.call("POST", "/vendor/movies", json=movie_body(**changes))
    assert reply.status_code == 422


async def test_same_movie_is_not_added_twice(cinema):
    body = movie_body(title="paper LANTERNS")
    reply = await cinema.owner.call("POST", "/vendor/movies", json=body)
    assert (reply.status_code, reply.json()["error"]["code"]) == (409, "ALREADY_LISTED")


async def test_movie_edits_cannot_break_upcoming_shows(cinema):
    await cinema.show()
    path = f"/vendor/movies/{cinema.movie}"
    for changes in ({"duration_min": 200}, {"languages": ["English"]}, {"formats": ["3D"]}):
        reply = await cinema.owner.call("PUT", path, json=movie_body(**changes))
        assert reply.status_code == 409, changes
    fine = movie_body(description="A new description of the same movie.")
    assert (await cinema.owner.call("PUT", path, json=fine)).status_code == 204
    remove = f"/vendor/theatres/{cinema.theatre}/movies/{cinema.movie}"
    assert (await cinema.owner.call("DELETE", remove)).status_code == 409


async def test_poster_is_checked_and_replaces_the_old_one(cinema, storage):
    path = f"/vendor/movies/{cinema.movie}"

    async def upload(content, name="poster.png"):
        files = {"poster": (name, content, "image/png")}
        return (await cinema.owner.call("POST", f"{path}/poster", files=files)).status_code

    documents = set(storage.files)
    assert await upload(PDF) == 422  # a document renamed to .png
    assert await upload(PNG + b"0" * 2 * 1024 * 1024) == 422
    assert await upload(PNG) == 204
    first = set(storage.files) - documents
    assert await upload(PNG) == 204
    second = set(storage.files) - documents
    assert len(second) == 1 and first != second
    url = (await cinema.owner.call("GET", path)).json()["poster_url"]
    assert url.endswith(second.pop())


async def test_same_screen_added_twice_at_once(cinema):
    body = {"name": "Screen 2", "screen_type": "Standard"}
    path = f"/vendor/theatres/{cinema.theatre}/screens"
    replies = await asyncio.gather(*(cinema.owner.call("POST", path, json=body) for _ in range(4)))
    assert sorted(reply.status_code for reply in replies) == [201, 409, 409, 409]
