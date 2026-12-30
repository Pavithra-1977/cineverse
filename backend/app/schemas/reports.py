"""Shapes for sales figures, monitoring and reported issues."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel

from app.schemas.api import Input, text_field

Days = Literal["7", "30", "90"]
IssueState = Literal["OPEN", "IN_PROGRESS", "RESOLVED"]
ShowsWhen = Literal["upcoming", "past", "cancelled"]
SoldState = Literal["CONFIRMED", "CANCELLED"]


class DaySales(BaseModel):
    day: date
    bookings: int
    tickets: int
    revenue_paise: int


class NamedSales(BaseModel):
    name: str
    tickets: int
    revenue_paise: int


class AnalyticsOut(BaseModel):
    """Confirmed bookings only, on the Indian day they were paid. Revenue is ticket prices."""

    bookings: int
    tickets: int
    revenue_paise: int
    cancelled: int
    days: list[DaySales]
    movies: list[NamedSales]
    theatres: list[NamedSales]
    categories: list[NamedSales]


class SoldBooking(BaseModel):
    """What a vendor may see: a name, but no email, phone or ticket token."""

    id: uuid.UUID
    booking_code: str
    status: str
    customer_name: str
    movie_title: str
    theatre_name: str
    screen_name: str
    show_id: uuid.UUID
    starts_at: datetime
    seats: list[str]
    ticket_paise: int
    booked_at: datetime


class AdminBooking(SoldBooking):
    customer_email: str
    total_paise: int


class UpcomingShow(BaseModel):
    id: uuid.UUID
    movie_title: str
    theatre_name: str
    screen_name: str
    starts_at: datetime
    status: str
    seats: int
    sold: int


class AdminShow(UpcomingShow):
    city: str
    business_name: str


class AdminTheatre(BaseModel):
    id: uuid.UUID
    name: str
    city: str
    business_name: str
    vendor_id: uuid.UUID
    is_active: bool
    screens: int
    upcoming_shows: int
    tickets_sold: int


class AdminMovie(BaseModel):
    id: uuid.UUID
    title: str
    release_date: date
    added_by: str | None
    theatres: int
    upcoming_shows: int
    tickets_sold: int
    rating: float | None
    reviews: int


class ActivityOut(BaseModel):
    """One line of the record of administrator and vendor decisions."""

    id: uuid.UUID
    action: str
    by: str
    target: str
    reason: str | None
    at: datetime


class IssueIn(Input):
    subject: Annotated[str, text_field(5, 160)]
    description: Annotated[str, text_field(10, 2000)]


class IssueOut(BaseModel):
    id: uuid.UUID
    subject: str
    description: str
    status: str
    admin_note: str | None
    created_at: datetime
    updated_at: datetime


class AdminIssue(IssueOut):
    reporter_name: str
    reporter_email: str
    reporter_role: str


class IssueUpdate(Input):
    status: IssueState
    admin_note: Annotated[str, text_field(0, 1000)] = ""


class VendorDashboardOut(BaseModel):
    business_name: str
    theatres: int
    screens: int
    shows: int
    bookings: int
    tickets_sold: int
    revenue_paise: int
    upcoming_shows: list[UpcomingShow]
    recent_bookings: list[SoldBooking]
