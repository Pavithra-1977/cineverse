"""Who can log in, and what each role can reach."""

import re
import time
import uuid

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select

from app.main import app
from app.models import UserRole
from tests.conftest import Person, make_token, vendor_id_of

SOME_ID = uuid.uuid4()


def protected(prefix: str) -> list[tuple[str, str]]:
    """Every endpoint under a prefix, read from the app so new ones are covered too."""
    found = []
    for path, methods in app.openapi()["paths"].items():
        if path.startswith(f"/api/v1/{prefix}"):
            for method in methods:
                short = path.removeprefix("/api/v1")
                short = re.sub(r"\{\w+_id\}", str(SOME_ID), short)
                found.append((method.upper(), short))
    assert found
    return found


@pytest.mark.parametrize(("method", "path"), protected("admin") + protected("vendor"))
async def test_login_is_required(visitor, method, path):
    reply = await visitor.request(method, path)
    assert reply.status_code == 401
    assert reply.json()["error"]["code"] == "NOT_LOGGED_IN"


@pytest.mark.parametrize(("method", "path"), protected("admin"))
async def test_customers_cannot_use_admin(customer, method, path):
    reply = await customer.call(method, path, json={"reason": "a good reason", "is_active": False})
    assert reply.status_code == 403


async def test_vendors_cannot_use_admin(vendor):
    for method, path in protected("admin"):
        body = {"reason": "a good reason", "is_active": False}
        assert (await vendor.call(method, path, json=body)).status_code == 403, path


@pytest.mark.parametrize(
    ("method", "path"), [item for item in protected("vendor") if "/application" not in item[1]]
)
async def test_customers_cannot_use_vendor_tools(customer, method, path):
    assert (await customer.call(method, path, json={})).status_code == 403


async def test_only_approved_vendors_reach_the_dashboard(customer, applicant, admin):
    async def dashboard(person):
        reply = await person.call("GET", "/vendor/dashboard")
        return reply.status_code, reply.json().get("error", {}).get("code")

    assert await dashboard(customer) == (403, "NOT_ALLOWED")
    assert await dashboard(admin) == (403, "NOT_ALLOWED")
    assert await dashboard(applicant) == (403, "VENDOR_PENDING")
    vendor_id = await vendor_id_of(admin, applicant.email)
    await admin.call("POST", f"/admin/vendors/{vendor_id}/approve")
    assert await dashboard(applicant) == (200, None)


@pytest.mark.parametrize(
    "token",
    [
        "nonsense",
        make_token(SOME_ID, "a@test.example", exp=int(time.time()) - 5),
        make_token(SOME_ID, "a@test.example", iss="https://evil.example/auth/v1"),
        make_token(SOME_ID, "a@test.example", aud="anon"),
        make_token(SOME_ID, "a@test.example", exp=None),
        make_token(SOME_ID, "a@test.example", is_anonymous=True),
        make_token("not-an-id", "a@test.example"),
        make_token(SOME_ID, "a@test.example", key=ec.generate_private_key(ec.SECP256R1())),
        make_token(SOME_ID, "a@test.example", key="x" * 40, algorithm="HS256"),
    ],
    ids=["nonsense", "expired", "issuer", "audience", "no-expiry", "anonymous", "bad-id",
         "wrong-key", "hs256"],
)  # fmt: skip
async def test_bad_tokens_are_refused(visitor, token):
    reply = await visitor.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert reply.status_code == 401


async def test_role_cannot_be_chosen_at_sign_up_or_in_the_profile(db):
    person = Person(
        "sneaky@test.example",
        user_metadata={"full_name": "Sneaky", "role": "ADMIN"},
        app_metadata={"role": "ADMIN"},
    )
    assert (await person.call("GET", "/me")).json()["role"] == "USER"
    body = {"role": "ADMIN", "vendor_status": "APPROVED", "is_active": True, "phone": "9876543210"}
    reply = await person.call("PATCH", "/me", json=body)
    assert (reply.status_code, reply.json()["role"]) == (200, "USER")
    assert reply.json()["phone"] == "9876543210"
    role = await db.scalar(select(UserRole.role).where(UserRole.user_id == person.id))
    assert role == "USER"


async def test_first_page_for_each_account(customer, applicant, admin):
    async def home(person):
        return (await person.call("GET", "/me")).json()["home_path"]

    assert await home(customer) == "/"
    assert await home(admin) == "/admin"
    assert await home(applicant) == "/vendor/status"
    base = f"/admin/vendors/{await vendor_id_of(admin, applicant.email)}"
    await admin.call("POST", f"{base}/approve")
    assert await home(applicant) == "/vendor"
    await admin.call("POST", f"{base}/suspend", json={"reason": "Licence expired"})
    assert await home(applicant) == "/vendor/status"


async def test_disabled_account_is_blocked_at_once(customer, admin):
    path = f"/admin/users/{customer.id}/status"
    assert (await admin.call("PATCH", path, json={"is_active": False})).status_code == 204
    reply = await customer.call("GET", "/me")
    assert (reply.status_code, reply.json()["error"]["code"]) == (403, "ACCOUNT_DISABLED")
    await admin.call("PATCH", path, json={"is_active": True})
    assert (await customer.call("GET", "/me")).status_code == 200


async def test_admin_cannot_disable_an_admin(admin):
    reply = await admin.call("PATCH", f"/admin/users/{admin.id}/status", json={"is_active": False})
    assert reply.status_code == 409
