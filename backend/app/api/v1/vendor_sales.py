"""A vendor's bookings and sales. Every query is limited to the vendor's own theatres."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import ApprovedVendor
from app.models import Booking, Movie, Show, Theatre, User
from app.schemas.api import Page
from app.schemas.reports import AnalyticsOut, Days, SoldBooking, SoldState
from app.services import reports
from app.services.owned import own_show, own_theatre

router = APIRouter(prefix="/vendor", tags=["Vendor sales"])
Db = Annotated[AsyncSession, Depends(get_db)]
PAGE_SIZE = 20


@router.get("/analytics")
async def analytics(
    vendor: ApprovedVendor, db: Db, days: Days = "30", theatre_id: uuid.UUID | None = None
) -> AnalyticsOut:
    where = [Theatre.vendor_id == vendor.id]
    if theatre_id:
        await own_theatre(db, vendor, theatre_id)
        where.append(Theatre.id == theatre_id)
    return await reports.analytics(db, int(days), *where)


@router.get("/bookings")
async def bookings(
    vendor: ApprovedVendor,
    db: Db,
    search: Annotated[str, Query(max_length=100)] = "",
    status: SoldState | None = None,
    show_id: uuid.UUID | None = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> Page[SoldBooking]:
    query = reports.sold_bookings().where(Theatre.vendor_id == vendor.id)
    if show_id:
        await own_show(db, vendor, show_id)
        query = query.where(Show.id == show_id)
    if status:
        query = query.where(Booking.status == status)
    if text := search.strip():
        columns = (Booking.booking_code, User.full_name, Movie.title)
        query = query.where(or_(*(column.icontains(text, autoescape=True) for column in columns)))
    total = await reports.count_rows(db, query.with_only_columns(Booking.id))
    items = await reports.bookings_out(db, query.limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)
