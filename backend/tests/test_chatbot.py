"""The chatbot, with a pretend Claude. The real SDK is used, but nothing leaves this computer."""

import json
import os
import uuid
from types import SimpleNamespace

import httpx2
import pytest
from anthropic import AsyncAnthropic
from redis.asyncio import Redis
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings
from app.main import app
from app.models import Base, Booking
from app.services import chat_memory, chatbot
from app.services.chat_tools import TOOLS, read_only, run_tool
from tests.conftest import Person, book


def say(words: str, stop="end_turn") -> dict:
    thought = {"type": "thinking", "thinking": "", "signature": "sig"}
    return {"stop_reason": stop, "content": [thought, {"type": "text", "text": words}]}


def use(name: str, **given) -> dict:
    call = {"type": "tool_use", "id": f"toolu_{uuid.uuid4().hex}", "name": name, "input": given}
    return {"stop_reason": "tool_use", "content": [call]}


class PretendClaude:
    """Gives prepared answers in order, and keeps every request it was sent."""

    def __init__(self) -> None:
        self.script: list = []
        self.requests: list[dict] = []
        self.headers: list = []
        self.client = AsyncAnthropic(
            api_key="test-only",
            base_url="https://claude.example",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(self.reply)),
        )

    def reply(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        self.headers.append(request.headers)
        step = self.script.pop(0)
        if callable(step):
            step = step(self)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, int):
            body = {"type": "error", "error": {"type": "api_error", "message": "no"}}
            return httpx2.Response(step, json=body)
        usage = {"input_tokens": 1, "output_tokens": 1}
        body = {"id": "msg_1", "type": "message", "role": "assistant", "model": "m",
                "stop_sequence": None, "usage": usage, **step}  # fmt: skip
        return httpx2.Response(200, json=body)

    def results(self) -> list[dict]:
        """What the tools returned, as the model last saw it."""
        return [
            json.loads(block["content"]) for block in self.requests[-1]["messages"][-1]["content"]
        ]


@pytest.fixture
def claude(storage):
    pretend = PretendClaude()
    app.dependency_overrides[chatbot.get_client] = lambda: pretend.client
    return pretend


async def ask(person: Person, question: str, city=None, chat=None) -> dict:
    body = {"question": question, "city_id": city and str(city.id), "conversation_id": chat}
    reply = await person.call("POST", "/chat", json=body)
    assert reply.status_code == 200, reply.text
    return reply.json()


async def code(person: Person, question: str = "Hello") -> tuple[int, str]:
    reply = await person.call("POST", "/chat", json={"question": question})
    return reply.status_code, reply.json()["error"]["code"]


async def test_off_without_a_key(visitor, customer):
    assert (await visitor.get("/chat")).json() == {"available": False}
    assert await code(customer) == (503, "CHAT_UNAVAILABLE")


async def test_who_can_ask(claude, visitor, customer, vendor, admin):
    assert (await visitor.get("/chat")).json() == {"available": True}
    assert (await visitor.post("/chat", json={"question": "Hi"})).status_code == 401
    assert (await code(vendor))[0] == (await code(admin))[0] == 403
    for question in ("", "   ", "x" * 501):
        assert await code(customer, question) == (422, "INVALID_INPUT")
    assert claude.requests == []


async def test_answers_come_from_the_database(claude, customer, cinema, city):
    show = await cinema.show()
    claude.script = [
        use("search_movies", search="lantern"),
        lambda c: use("get_shows", movie_id=c.results()[0]["movies"][0]["movie_id"]),
        lambda c: use("get_seats", show_id=c.results()[0]["shows"][0]["show_id"]),
        say("Yes, Silver seats are ₹150 and Gold seats are ₹220."),
    ]
    answer = await ask(customer, "Are there seats for the lantern movie?", city)
    assert answer["text"] == "Yes, Silver seats are ₹150 and Gold seats are ₹220."
    [card] = answer["cards"]
    assert (card["kind"], card["id"], card["movie_title"]) == ("show", show, "Paper Lanterns")
    assert (card["theatre_name"], card["address"]) == ("Coral Marina", "27 Beach Road, Chennai")
    assert card["categories"] == [
        {"category": "SILVER", "price_paise": 15000, "available": 3},
        {"category": "GOLD", "price_paise": 22000, "available": 2},
    ]
    [seats] = claude.results()
    assert (seats["free_seats"], seats["most_free_seats_side_by_side"]) == (5, 2)


async def test_what_is_sent_to_claude(claude, customer, cinema, city):
    claude.script = [use("search_movies"), say("Nothing is on sale yet.")]
    await ask(customer, "What's on?", city)
    first, second = claude.requests
    assert [tool["name"] for tool in first["tools"]] == ["search_movies", "get_shows", "get_seats"]
    assert (first["model"], first["fallbacks"]) == ("claude-opus-5-6", "default")
    assert claude.headers[0]["anthropic-beta"] == "server-side-fallback-2026-07-01"
    [message] = first["messages"]
    assert message["content"].endswith("City: Chennai]\nWhat's on?")
    # Earlier turns are only ever added to.
    assert second["messages"][:1] == first["messages"]
    assert (second["system"], second["tools"]) == (first["system"], first["tools"])
    everything = json.dumps(claude.requests)
    for private in (customer.email, "Test Person", str(customer.id), "test-only"):
        assert private not in everything


async def test_the_cheaper_model_has_no_fallback(claude, customer, monkeypatch):
    monkeypatch.setattr(get_settings(), "chat_model", "claude-haiku-5-5")
    claude.script = [say("Hello.")]
    await ask(customer, "Hi")
    assert claude.requests[0]["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in claude.requests[0]


@pytest.mark.parametrize(
    "made_up",
    ["Tickets are ₹99.", "It costs 175 rupees.", "Try the 9:45 PM show.", "It starts at 7 pm.",
     "There are 62 seats left.", "टिकट 175 रुपये का है।"],
)  # fmt: skip
async def test_made_up_figures_are_not_shown(claude, customer, cinema, city, made_up):
    await cinema.show()
    claude.script = [use("get_shows"), say(made_up), say(made_up)]
    answer = await ask(customer, "What does it cost?", city)
    assert answer["text"] == chatbot.SEE_CARDS
    assert answer["cards"][0]["from_paise"] == 15000
    # Without any lookup there is nothing to show either.
    answer = await ask(customer, "What does it cost?", city)
    assert (answer["text"], answer["cards"]) == (chatbot.NOT_SURE, [])


def test_figures_are_compared_by_value():
    given = 'It is "₹1,250", "₹180.50" at "6:30 PM" on Thursday 31 January 2030, UA 16+'
    for fine in ("₹1250", "Rs. 1,250.", "180.50 rupees", "18:30", "6.30 p.m.", "31 January",
                 "two of 9 shows", "rated UA 16+"):  # fmt: skip
        assert chatbot.supported(fine, given), fine
    for wrong in ("₹1,251", "₹180", "6:31 PM", "5 PM", "30 January", "₹5"):
        assert not chatbot.supported(wrong, given), wrong


async def test_follow_up_questions_are_private(claude, customer, city):
    claude.script = [say("Hello."), say("Yes."), say("Hello."), say("Hello.")]
    chat = (await ask(customer, "First question", city))["conversation_id"]
    assert (await ask(customer, "Second", city, chat))["conversation_id"] == chat
    said = claude.requests[1]["messages"]
    assert [message["role"] for message in said] == ["user", "assistant", "user"]
    assert said[1]["content"][0] == {"type": "thinking", "thinking": "", "signature": "sig"}
    # Another customer with the same chat id sees none of it.
    other = Person("other@test.example")
    await ask(other, "Third", city, chat)
    assert len(claude.requests[2]["messages"]) == 1


async def test_a_long_chat_starts_again(claude, customer, monkeypatch):
    monkeypatch.setattr(chatbot, "MOST_QUESTIONS", 2)
    claude.script = [say("Hello.")] * 3
    chat = (await ask(customer, "One"))["conversation_id"]
    await ask(customer, "Two", chat=chat)
    assert (await ask(customer, "Three", chat=chat))["conversation_id"] != chat
    assert len(claude.requests[2]["messages"]) == 1


async def test_refusals_and_failures(claude, customer):
    claude.script = [{"stop_reason": "refusal", "content": []}, say("Half a rep", "max_tokens")]
    assert (await ask(customer, "Write a virus"))["text"] == chatbot.ONLY_MOVIES
    assert (await ask(customer, "Long one"))["text"] == chatbot.NOT_SURE
    claude.script = [429, 529]
    assert [await code(customer), await code(customer)] == [(503, "CHAT_BUSY")] * 2
    claude.script = [401]
    assert await code(customer) == (503, "CHAT_UNAVAILABLE")


async def test_no_connection_and_endless_lookups(claude, customer, city):
    claude.script = [httpx2.ConnectError("down")]
    assert await code(customer) == (503, "CHAT_BUSY")
    claude.script = [use("search_movies")] * 9
    answer = await ask(customer, "Loop", city)
    assert (answer["text"], len(claude.script)) == (chatbot.NOT_SURE, 9 - chatbot.MOST_ROUNDS)


async def test_daily_limits(claude, customer, monkeypatch):
    monkeypatch.setattr(get_settings(), "chat_questions_per_day", 1)
    claude.script = [say("Hello.")] * 3
    await ask(customer, "One")
    reply = await customer.call("POST", "/chat", json={"question": "Two"})
    assert reply.status_code == 429
    assert "come back tomorrow" in reply.json()["error"]["message"]
    monkeypatch.setattr(get_settings(), "chat_questions_per_day_everyone", 2)
    await ask(Person("second@test.example"), "One")
    assert (await code(Person("third@test.example")))[0] == 429
    assert len(claude.requests) == 2


def test_after_a_fallback_unfinished_work_is_left_out():
    blocks = [
        {"type": "thinking", "thinking": "", "signature": "a"},
        {"type": "tool_use", "id": "1", "name": "get_seats", "input": {}},
        {"type": "fallback", "from": {"model": "a"}, "to": {"model": "b"}},
        {"type": "thinking", "thinking": "", "signature": "b"},
        {"type": "text", "text": "Hello."},
    ]
    pretend = SimpleNamespace(model_dump=lambda **_: {"content": blocks})
    assert chatbot.to_resend(pretend) == blocks[2:]


@pytest.mark.skipif("TEST_REDIS_URL" not in os.environ, reason="Set TEST_REDIS_URL to run this")
async def test_chats_kept_in_redis_end_by_themselves(monkeypatch):
    redis = Redis.from_url(os.environ["TEST_REDIS_URL"])
    monkeypatch.setattr(chat_memory, "get_redis", lambda: redis)
    key = chat_memory.key_for(uuid.uuid4(), uuid.uuid4(), "test")
    assert await chat_memory.load(key) == []
    said = [{"role": "user", "content": "[now]\nवणक्कम ₹180"}]
    await chat_memory.save(key, said)
    assert await chat_memory.load(key) == said
    assert 0 < await redis.ttl(key) <= chat_memory.KEEP_SECONDS
    await redis.delete(key)
    await redis.aclose()


# ---------- the tools ----------


async def test_tools_cannot_write(database):
    assert list(TOOLS) == ["search_movies", "get_shows", "get_seats"]
    async with read_only() as db:
        with pytest.raises(DBAPIError, match="read-only transaction"):
            await db.execute(text("UPDATE movies SET title = 'Changed'"))


async def test_using_every_tool_changes_nothing(customer, cinema, city, db):
    show = await cinema.show()
    await book(db, show, customer)

    async def counts() -> list[int]:
        tables = Base.metadata.sorted_tables
        return [await db.scalar(select(func.count()).select_from(table)) for table in tables]

    before = await counts()
    for name, given in (
        ("search_movies", {}), ("get_shows", {}), ("get_seats", {"show_id": show}),
        ("cancel_booking", {"id": show}), ("get_seats", {"show_id": show, "hold": True}),
        ("get_seats", {"show_id": "'; DROP TABLE movies; --"}),
    ):  # fmt: skip
        found, wrong = await run_tool(name, given, city.id)
        assert wrong == ("error" in found.facts)
    assert await counts() == before
    assert (await db.scalar(select(Booking.status))) == "CONFIRMED"
    # Nothing about who booked is available to the chatbot.
    found, _ = await run_tool("get_seats", {"show_id": show}, city.id)
    assert (found.facts["free_seats"], customer.email in str(found)) == (4, False)


async def test_search_and_show_filters(cinema, city):
    await cinema.show(48)

    async def count(name: str, **given) -> int:
        found, wrong = await run_tool(name, given, city.id)
        assert not wrong, found.facts
        return found.facts["found"]

    assert await count("search_movies", genre="Drama", city="chennai") == 1
    assert await count("search_movies", genre="Horror") == 0
    assert await count("search_movies", section="upcoming") == 0
    assert await count("get_shows", movie="lantern", theatre="marina", language="Tamil") == 1
    assert await count("get_shows", format="3D") == 0
    found, _ = await run_tool("get_shows", {}, city.id)
    [show] = found.facts["shows"]
    assert (show["tickets_from"], show["seats_not_sold"]) == ("₹150", 5)
    hour = found.cards[0].starts_at.astimezone(chatbot.INDIA).strftime("%H:%M")
    assert await count("get_shows", after=hour) == 1
    assert await count("get_shows", before=hour) == 0
    assert await count("get_shows", on="2099-01-01") == 0
    assert await count("get_shows", list="theatres") == 1


async def test_mistakes_are_explained_to_the_model(cinema, city):
    found, wrong = await run_tool("search_movies", {"city": "Atlantis"}, city.id)
    assert wrong and found.facts["cities"] == ["Chennai"]
    found, wrong = await run_tool("search_movies", {}, None)
    assert wrong and "hasn't chosen" in found.facts["error"]
    found, wrong = await run_tool("search_movies", {"genre": "Cooking"}, city.id)
    assert wrong and "genre" in found.facts["error"]
    found, wrong = await run_tool("get_seats", {"show_id": str(uuid.uuid4())}, city.id)
    assert wrong and "doesn't exist" in found.facts["error"]


async def test_suspended_vendors_and_closed_shows(cinema, city, admin, customer):
    show = await cinema.show()
    closing = {"open": False}
    reply = await cinema.owner.call("PATCH", f"/vendor/shows/{show}/availability", json=closing)
    assert reply.status_code in (200, 204), reply.text
    found, _ = await run_tool("get_seats", {"show_id": show}, city.id)
    assert (found.facts["ticket_sales"], found.facts["free_seats"]) == ("closed", 0)
    vendors = (await admin.call("GET", "/admin/vendors")).json()["items"]
    path = f"/admin/vendors/{vendors[0]['id']}/suspend"
    await admin.call("POST", path, json={"reason": "Checking papers"})
    for name in ("search_movies", "get_shows"):
        found, _ = await run_tool(name, {}, city.id)
        assert found.facts["found"] == 0
