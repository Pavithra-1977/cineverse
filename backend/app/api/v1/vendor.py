from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.rate_limit import enforce_limit
from app.core.security import ApprovedVendor, CurrentUser
from app.models import Booking, BookingSeat, BookingStatus, Screen, SeatSaleStatus, Show, Theatre
from app.schemas.api import (
    Address,
    ApplicationOut,
    BusinessName,
    DocumentOut,
    Name,
    Phone,
)
from app.schemas.reports import VendorDashboardOut
from app.services import reports, vendors
from app.services.storage import SupabaseStorage, get_storage

router = APIRouter(prefix="/vendor", tags=["Vendor"])
Db = Annotated[AsyncSession, Depends(get_db)]
Storage = Annotated[SupabaseStorage, Depends(get_storage)]


async def read_application(db: AsyncSession, user: CurrentUser) -> ApplicationOut:
    if user.vendor_profile is None:
        raise AppError(404, "NOT_FOUND", "You have not applied yet.")
    vendor = await vendors.get_vendor(db, user.vendor_profile.id)
    return ApplicationOut(
        business_name=vendor.business_name,
        business_address=vendor.business_address,
        phone=vendor.user.phone,
        status=vendor.status,
        status_reason=vendor.status_reason,
        submitted_at=vendor.submitted_at,
        reviewed_at=vendor.reviewed_at,
        documents=[DocumentOut.model_validate(item) for item in vendor.documents],
    )


@router.get("/application")
async def get_application(user: CurrentUser, db: Db) -> ApplicationOut:
    return await read_application(db, user)


async def save_application(user, db, storage, resubmitting, documents, **details) -> None:
    await enforce_limit("apply", str(user.id), get_settings().applications_per_hour, 3600)
    files = await vendors.check_files(documents)
    await vendors.submit_application(
        db, storage, user, files=files, resubmitting=resubmitting, **details
    )


@router.post("/application", status_code=201)
async def apply(
    user: CurrentUser,
    db: Db,
    storage: Storage,
    full_name: Annotated[Name, Form()],
    phone: Annotated[Phone, Form()],
    business_name: Annotated[BusinessName, Form()],
    business_address: Annotated[Address, Form()],
    documents: Annotated[list[UploadFile], File()],
) -> dict[str, str]:
    await save_application(
        user, db, storage, False, documents,
        full_name=full_name, phone=phone,
        business_name=business_name, business_address=business_address,
    )  # fmt: skip
    return {"status": "PENDING"}


@router.put("/application")
async def resubmit(
    user: CurrentUser,
    db: Db,
    storage: Storage,
    full_name: Annotated[Name, Form()],
    phone: Annotated[Phone, Form()],
    business_name: Annotated[BusinessName, Form()],
    business_address: Annotated[Address, Form()],
    documents: Annotated[list[UploadFile], File()],
) -> dict[str, str]:
    await save_application(
        user, db, storage, True, documents,
        full_name=full_name, phone=phone,
        business_name=business_name, business_address=business_address,
    )  # fmt: skip
    return {"status": "PENDING"}


@router.get("/dashboard")
async def dashboard(vendor: ApprovedVendor, db: Db) -> VendorDashboardOut:
    async def count(query) -> int:
        return await db.scalar(query) or 0

    mine = Theatre.vendor_id == vendor.id
    to_theatre = (Theatre, Theatre.id == Screen.theatre_id)
    confirmed = Booking.status == BookingStatus.CONFIRMED
    bookings = (
        select(func.count(Booking.id))
        .join(Show, Show.id == Booking.show_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(*to_theatre)
        .where(mine, confirmed)
    )
    return VendorDashboardOut(
        business_name=vendor.business_name,
        theatres=await count(select(func.count(Theatre.id)).where(mine)),
        screens=await count(select(func.count(Screen.id)).join(*to_theatre).where(mine)),
        shows=await count(
            select(func.count(Show.id))
            .join(Screen, Screen.id == Show.screen_id)
            .join(*to_theatre)
            .where(mine)
        ),
        bookings=await count(bookings),
        tickets_sold=await count(
            select(func.count(BookingSeat.id))
            .join(Screen, Screen.id == BookingSeat.screen_id)
            .join(*to_theatre)
            .where(mine, BookingSeat.status == SeatSaleStatus.CONFIRMED)
        ),
        revenue_paise=await count(
            bookings.with_only_columns(func.sum(Booking.ticket_paise), maintain_column_froms=True)
        ),
        upcoming_shows=await reports.next_shows(db, vendor.id, 5),
        recent_bookings=await reports.bookings_out(
            db, reports.sold_bookings().where(mine).limit(5)
        ),
    )
