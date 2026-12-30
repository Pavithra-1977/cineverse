from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import CurrentUser
from app.models import City, Role, User, VendorStatus
from app.schemas.api import MeOut, ProfileUpdate

router = APIRouter(prefix="/me", tags=["Account"])


def home_path(user: User) -> str:
    """Where each kind of account goes after logging in."""
    if user.role == Role.ADMIN:
        return "/admin"
    if user.role == Role.VENDOR:
        approved = user.vendor_profile and user.vendor_profile.status == VendorStatus.APPROVED
        return "/vendor" if approved else "/vendor/status"
    return "/"


def me_out(user: User) -> MeOut:
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        city_id=user.city_id,
        role=user.role,
        vendor_status=user.vendor_profile.status if user.vendor_profile else None,
        home_path=home_path(user),
    )


@router.get("")
async def read_me(user: CurrentUser) -> MeOut:
    return me_out(user)


@router.patch("")
async def update_me(
    changes: ProfileUpdate, user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]
) -> MeOut:
    values = changes.model_dump(exclude_unset=True)
    if values.get("full_name", "") is None:
        values.pop("full_name")
    if values.get("city_id") and await db.get(City, values["city_id"]) is None:
        raise AppError(422, "INVALID_INPUT", "Choose a city from the list.")
    for name, value in values.items():
        setattr(user, name, value)
    await db.commit()
    return me_out(user)
