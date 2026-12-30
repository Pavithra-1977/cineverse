"""Shapes of the data going in and out of the API."""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


def clean_phone(value: str) -> str:
    phone = re.sub(r"[\s()-]", "", value)
    if not re.fullmatch(r"\+?\d{10,15}", phone):
        raise ValueError("Enter a phone number with 10 to 15 digits")
    return phone


def text_field(low: int, high: int):
    return StringConstraints(strip_whitespace=True, min_length=low, max_length=high)


Name = Annotated[str, text_field(2, 120)]
Phone = Annotated[str, AfterValidator(clean_phone)]
BusinessName = Annotated[str, text_field(2, 160)]
Address = Annotated[str, text_field(10, 500)]
Reason = Annotated[str, text_field(5, 500)]


class Input(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class CityOut(Output):
    id: uuid.UUID
    name: str
    state: str
    latitude: float
    longitude: float


class OptionsOut(BaseModel):
    genres: list[str]
    languages: list[str]
    formats: list[str]
    age_ratings: list[str]
    screen_types: list[str]
    facilities: list[str]


class ProfileUpdate(Input):
    """There is deliberately no role, email or status here, so they cannot be changed."""

    full_name: Name | None = None
    phone: Phone | None = None
    city_id: uuid.UUID | None = None


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    city_id: uuid.UUID | None
    role: str
    vendor_status: str | None
    home_path: str


class DocumentOut(Output):
    id: uuid.UUID
    file_name: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime


class ApplicationOut(BaseModel):
    business_name: str
    business_address: str
    phone: str | None
    status: str
    status_reason: str | None
    submitted_at: datetime
    reviewed_at: datetime | None
    documents: list[DocumentOut]


class AdminDashboardOut(BaseModel):
    customers: int
    vendors: int
    pending_vendors: int
    theatres: int
    movies: int
    upcoming_shows: int
    confirmed_bookings: int
    open_issues: int


class AdminUserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class UserStatusIn(Input):
    is_active: bool


class VendorSummaryOut(BaseModel):
    id: uuid.UUID
    business_name: str
    owner_name: str
    email: str
    status: str
    submitted_at: datetime


class HistoryOut(BaseModel):
    action: str
    by: str
    reason: str | None
    at: datetime


class VendorDetailOut(VendorSummaryOut):
    phone: str | None
    business_address: str
    status_reason: str | None
    reviewed_at: datetime | None
    documents: list[DocumentOut]
    history: list[HistoryOut]


class ReasonIn(Input):
    reason: Reason


class DocumentLinkOut(BaseModel):
    url: str
    expires_in: int


VendorFilter = Literal["PENDING", "APPROVED", "REJECTED", "SUSPENDED"]
RoleFilter = Literal["USER", "VENDOR", "ADMIN"]
