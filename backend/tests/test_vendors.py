"""Applying, approval rules, and document privacy."""

import asyncio

import pytest
from sqlalchemy import func, select

from app.models import AuditLog, VendorDocument, VendorProfile
from tests.conftest import PDF, Person, vendor_id_of

REASON = {"reason": "The licence is not readable"}


async def test_full_approval_story(applicant, admin):
    base = f"/admin/vendors/{await vendor_id_of(admin, applicant.email)}"

    assert (await admin.call("POST", f"{base}/reject", json=REASON)).status_code == 204
    seen = (await applicant.call("GET", "/vendor/application")).json()
    assert (seen["status"], seen["status_reason"]) == ("REJECTED", REASON["reason"])

    assert (await applicant.apply("PUT", business_name="Coral Screens Two")).status_code == 200
    seen = (await applicant.call("GET", "/vendor/application")).json()
    assert (seen["status"], seen["status_reason"]) == ("PENDING", None)
    assert len(seen["documents"]) == 2

    assert (await admin.call("POST", f"{base}/approve")).status_code == 204
    assert (await admin.call("POST", f"{base}/suspend", json=REASON)).status_code == 204
    assert (await admin.call("POST", f"{base}/reactivate")).status_code == 204
    detail = (await admin.call("GET", base)).json()
    assert detail["status"] == "APPROVED"
    actions = [item["action"] for item in detail["history"]]
    assert actions == ["reactivate", "suspend", "approve", "resubmit", "reject", "apply"]


@pytest.mark.parametrize("action", ["suspend", "reactivate"])
async def test_steps_out_of_order_are_refused(applicant, admin, action):
    base = f"/admin/vendors/{await vendor_id_of(admin, applicant.email)}"
    assert (await admin.call("POST", f"{base}/{action}", json=REASON)).status_code == 409


async def test_two_admin_clicks_at_once_make_one_decision(applicant, admin, db):
    base = f"/admin/vendors/{await vendor_id_of(admin, applicant.email)}"
    replies = await asyncio.gather(
        *(admin.call("POST", f"{base}/approve") for _ in range(3)),
        *(admin.call("POST", f"{base}/reject", json=REASON) for _ in range(3)),
    )
    assert sorted(reply.status_code for reply in replies) == [204] + [409] * 5
    decisions = select(func.count(AuditLog.id)).where(
        AuditLog.action.in_(["vendor.approve", "vendor.reject"])
    )
    assert await db.scalar(decisions) == 1


async def test_a_reason_is_needed_to_reject(applicant, admin):
    base = f"/admin/vendors/{await vendor_id_of(admin, applicant.email)}"
    assert (await admin.call("POST", f"{base}/reject", json={"reason": " "})).status_code == 422


async def test_applying_twice_at_once_makes_one_application(storage, db):
    person = Person("double@test.example")
    await person.call("GET", "/me")
    replies = await asyncio.gather(*(person.apply() for _ in range(4)))
    assert sorted(reply.status_code for reply in replies) == [201, 409, 409, 409]
    assert await db.scalar(select(func.count(VendorProfile.id))) == 1
    assert len(storage.files) == 1


async def test_pending_vendor_cannot_resubmit(applicant):
    assert (await applicant.apply("PUT")).status_code == 409


@pytest.mark.parametrize(
    "files",
    [
        [("documents", ("virus.pdf", b"MZ this is a program", "application/pdf"))],
        [("documents", ("big.pdf", PDF + b"0" * 5 * 1024 * 1024, "application/pdf"))],
        [("documents", (f"{n}.pdf", PDF, "application/pdf")) for n in range(6)],
    ],
    ids=["fake-pdf", "too-big", "too-many"],
)
async def test_bad_documents_are_refused(storage, files):
    person = Person("files@test.example")
    reply = await person.apply(files=files)
    assert (reply.status_code, reply.json()["error"]["code"]) == (422, "INVALID_DOCUMENTS")
    assert storage.files == {}
    assert (await person.call("GET", "/me")).json()["role"] == "USER"


async def test_bad_details_name_the_field(storage):
    reply = await Person("form@test.example").apply(phone="12", business_name="")
    assert reply.status_code == 422
    assert set(reply.json()["error"]["fields"]) == {"phone", "business_name"}


async def test_failed_upload_leaves_nothing_behind(storage, db):
    storage.fail_after = 1
    person = Person("unlucky@test.example")
    files = [("documents", (f"{n}.pdf", PDF, "application/pdf")) for n in range(2)]
    assert (await person.apply(files=files)).status_code == 503
    assert storage.files == {}
    assert await db.scalar(select(func.count(VendorProfile.id))) == 0
    assert (await person.call("GET", "/me")).json()["role"] == "USER"


async def test_documents_open_only_through_a_short_admin_link(applicant, admin, db):
    vendor_id = await vendor_id_of(admin, applicant.email)
    document = await db.scalar(select(VendorDocument))
    path = f"/admin/vendors/{vendor_id}/documents/{document.id}"
    reply = await admin.call("GET", path)
    assert reply.json()["expires_in"] == 300
    assert (await applicant.call("GET", path)).status_code == 403
    assert "storage_path" not in (await admin.call("GET", f"/admin/vendors/{vendor_id}")).text


async def test_new_vendor_dashboard_is_empty(vendor):
    numbers = (await vendor.call("GET", "/vendor/dashboard")).json()
    assert numbers.pop("business_name") == "Coral Screens"
    assert numbers.pop("upcoming_shows") == numbers.pop("recent_bookings") == []
    assert set(numbers.values()) == {0}
