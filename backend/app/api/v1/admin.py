"""Everything here needs the ADMIN role, checked once for the whole router."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import Admin, load_user, require_admin
from app.models import (
    AuditLog,
    Booking,
    BookingStatus,
    IssueReport,
    IssueStatus,
    Movie,
    Role,
    Show,
    ShowStatus,
    Theatre,
    User,
    UserRole,
    VendorDocument,
    VendorProfile,
    VendorStatus,
)
from app.schemas.api import (
    AdminDashboardOut,
    AdminUserOut,
    DocumentLinkOut,
    DocumentOut,
    HistoryOut,
    Page,
    ReasonIn,
    RoleFilter,
    UserStatusIn,
    VendorDetailOut,
    VendorFilter,
    VendorSummaryOut,
)
from app.services import vendors
from app.services.storage import SupabaseStorage, get_storage

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])
Db = Annotated[AsyncSession, Depends(get_db)]
PageNumber = Annotated[int, Query(ge=1, le=10_000)]
Search = Annotated[str, Query(max_length=100)]
PAGE_SIZE = 20


def matches(search: str, *columns):
    """A 'contains' search. autoescape stops % and _ acting as wildcards."""
    return or_(*(column.icontains(search.strip(), autoescape=True) for column in columns))


@router.get("/dashboard")
async def dashboard(db: Db) -> AdminDashboardOut:
    async def count(column, *where) -> int:
        return await db.scalar(select(func.count(column)).where(*where)) or 0

    return AdminDashboardOut(
        customers=await count(UserRole.user_id, UserRole.role == Role.USER),
        vendors=await count(VendorProfile.id, VendorProfile.status == VendorStatus.APPROVED),
        pending_vendors=await count(VendorProfile.id, VendorProfile.status == VendorStatus.PENDING),
        theatres=await count(Theatre.id),
        movies=await count(Movie.id),
        upcoming_shows=await count(
            Show.id, Show.starts_at > func.now(), Show.status != ShowStatus.CANCELLED
        ),
        confirmed_bookings=await count(Booking.id, Booking.status == BookingStatus.CONFIRMED),
        open_issues=await count(IssueReport.id, IssueReport.status != IssueStatus.RESOLVED),
    )


@router.get("/users")
async def list_users(
    db: Db, search: Search = "", role: RoleFilter | None = None, page: PageNumber = 1
) -> Page[AdminUserOut]:
    query = select(User, UserRole.role).join(UserRole)
    if search.strip():
        query = query.where(matches(search, User.email, User.full_name))
    if role:
        query = query.where(UserRole.role == role)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.execute(
        query.order_by(User.created_at.desc(), User.id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    items = [
        AdminUserOut(
            id=user.id, email=user.email, full_name=user.full_name, role=user_role,
            is_active=user.is_active, created_at=user.created_at,
        )
        for user, user_role in rows
    ]  # fmt: skip
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.patch("/users/{user_id}/status", status_code=204)
async def set_user_status(user_id: uuid.UUID, change: UserStatusIn, admin: Admin, db: Db) -> None:
    user = await load_user(db, user_id)
    if user is None:
        raise AppError(404, "NOT_FOUND", "User not found.")
    if user.role == Role.ADMIN:
        raise AppError(409, "NOT_ALLOWED", "Administrator accounts cannot be disabled here.")
    if user.is_active == change.is_active:
        return
    user.is_active = change.is_active
    db.add(
        AuditLog(
            actor_id=admin.id,
            action="user.enable" if change.is_active else "user.disable",
            target_type="user",
            target_id=user.id,
            details={},
        )
    )
    await db.commit()


@router.get("/vendors")
async def list_vendors(
    db: Db, search: Search = "", status: VendorFilter | None = None, page: PageNumber = 1
) -> Page[VendorSummaryOut]:
    query = select(VendorProfile, User).join(User, User.id == VendorProfile.user_id)
    if search.strip():
        query = query.where(matches(search, VendorProfile.business_name, User.email))
    if status:
        query = query.where(VendorProfile.status == status)
    total = (
        await db.scalar(
            select(func.count()).select_from(query.with_only_columns(VendorProfile.id).subquery())
        )
        or 0
    )
    rows = await db.execute(
        query.order_by(VendorProfile.submitted_at.desc(), VendorProfile.id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    items = [
        VendorSummaryOut(
            id=vendor.id, business_name=vendor.business_name, owner_name=user.full_name,
            email=user.email, status=vendor.status, submitted_at=vendor.submitted_at,
        )
        for vendor, user in rows
    ]  # fmt: skip
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get("/vendors/{vendor_id}")
async def vendor_detail(vendor_id: uuid.UUID, db: Db) -> VendorDetailOut:
    vendor = await vendors.get_vendor(db, vendor_id)
    history = await db.execute(
        select(AuditLog, User.full_name, User.email)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(AuditLog.target_type == "vendor", AuditLog.target_id == vendor.id)
        .order_by(AuditLog.created_at.desc())
    )
    return VendorDetailOut(
        id=vendor.id,
        business_name=vendor.business_name,
        owner_name=vendor.user.full_name,
        email=vendor.user.email,
        phone=vendor.user.phone,
        business_address=vendor.business_address,
        status=vendor.status,
        status_reason=vendor.status_reason,
        submitted_at=vendor.submitted_at,
        reviewed_at=vendor.reviewed_at,
        documents=[DocumentOut.model_validate(item) for item in vendor.documents],
        history=[
            HistoryOut(
                action=log.action.removeprefix("vendor."),
                by=name or email or "Deleted account",
                reason=log.details.get("reason"),
                at=log.created_at,
            )
            for log, name, email in history
        ],
    )


@router.get("/vendors/{vendor_id}/documents/{document_id}")
async def document_link(
    vendor_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Db,
    storage: Annotated[SupabaseStorage, Depends(get_storage)],
) -> DocumentLinkOut:
    document = await db.scalar(
        select(VendorDocument).where(
            VendorDocument.id == document_id, VendorDocument.vendor_id == vendor_id
        )
    )
    if document is None:
        raise AppError(404, "NOT_FOUND", "Document not found.")
    settings = get_settings()
    seconds = settings.document_link_seconds
    url = await storage.temporary_link(settings.documents_bucket, document.storage_path, seconds)
    return DocumentLinkOut(url=url, expires_in=seconds)


@router.post("/vendors/{vendor_id}/approve", status_code=204)
async def approve(vendor_id: uuid.UUID, admin: Admin, db: Db) -> None:
    await vendors.change_status(db, admin, vendor_id, "approve", None)


@router.post("/vendors/{vendor_id}/reject", status_code=204)
async def reject(vendor_id: uuid.UUID, body: ReasonIn, admin: Admin, db: Db) -> None:
    await vendors.change_status(db, admin, vendor_id, "reject", body.reason)


@router.post("/vendors/{vendor_id}/suspend", status_code=204)
async def suspend(vendor_id: uuid.UUID, body: ReasonIn, admin: Admin, db: Db) -> None:
    await vendors.change_status(db, admin, vendor_id, "suspend", body.reason)


@router.post("/vendors/{vendor_id}/reactivate", status_code=204)
async def reactivate(vendor_id: uuid.UUID, admin: Admin, db: Db) -> None:
    await vendors.change_status(db, admin, vendor_id, "reactivate", None)
