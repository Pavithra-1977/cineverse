"""Vendor applications and the approval rules."""

import logging
import uuid
from dataclasses import dataclass

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import AuditLog, Role, User, VendorDocument, VendorProfile, VendorStatus
from app.services.storage import SupabaseStorage

logger = logging.getLogger("cineverse")

# The first bytes of a file show what it really is, whatever its name says.
FILE_SIGNATURES = {
    b"%PDF-": ("application/pdf", "pdf"),
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
}

# action: (statuses it can start from, status it leads to)
TRANSITIONS = {
    "approve": ({VendorStatus.PENDING}, VendorStatus.APPROVED),
    "reject": ({VendorStatus.PENDING}, VendorStatus.REJECTED),
    "suspend": ({VendorStatus.APPROVED}, VendorStatus.SUSPENDED),
    "reactivate": ({VendorStatus.SUSPENDED}, VendorStatus.APPROVED),
}


@dataclass
class CheckedFile:
    name: str
    content: bytes
    content_type: str
    extension: str


async def check_files(files: list[UploadFile]) -> list[CheckedFile]:
    settings = get_settings()
    if not 1 <= len(files) <= settings.max_documents:
        raise AppError(
            422, "INVALID_DOCUMENTS", f"Upload between 1 and {settings.max_documents} documents."
        )
    checked = []
    for file in files:
        name = (file.filename or "document").replace("\\", "/").split("/")[-1][-200:]
        content = await file.read(settings.max_document_bytes + 1)
        if len(content) > settings.max_document_bytes:
            limit = settings.max_document_bytes // (1024 * 1024)
            raise AppError(422, "INVALID_DOCUMENTS", f"{name} is larger than {limit} MB.")
        kind = next((v for k, v in FILE_SIGNATURES.items() if content.startswith(k)), None)
        if kind is None:
            raise AppError(422, "INVALID_DOCUMENTS", f"{name} is not a PDF, JPG or PNG file.")
        checked.append(CheckedFile(name, content, *kind))
    return checked


async def submit_application(
    db: AsyncSession,
    storage: SupabaseStorage,
    user: User,
    *,
    full_name: str,
    phone: str,
    business_name: str,
    business_address: str,
    files: list[CheckedFile],
    resubmitting: bool,
) -> None:
    # Lock the account row so two quick clicks cannot create two applications.
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    profile = await db.scalar(
        select(VendorProfile)
        .where(VendorProfile.user_id == user.id)
        .execution_options(populate_existing=True)
    )
    if user.role == Role.ADMIN:
        raise AppError(403, "NOT_ALLOWED", "Administrators cannot apply as vendors.")
    if resubmitting:
        if profile is None:
            raise AppError(404, "NOT_FOUND", "There is no application to resubmit.")
        if profile.status != VendorStatus.REJECTED:
            raise AppError(409, "WRONG_STATUS", "Only a rejected application can be resubmitted.")
    elif profile is not None:
        raise AppError(409, "ALREADY_APPLIED", "You have already applied.")

    if profile is None:
        profile = VendorProfile(id=uuid.uuid4(), user_id=user.id)
        db.add(profile)
    profile.business_name = business_name
    profile.business_address = business_address
    profile.status = VendorStatus.PENDING
    profile.status_reason = None
    profile.submitted_at = func.now()
    profile.reviewed_by = None
    profile.reviewed_at = None
    user.full_name = full_name
    user.phone = phone
    user.role_row.role = Role.VENDOR
    await db.flush()

    bucket = get_settings().documents_bucket
    saved: list[str] = []
    try:
        for file in files:
            path = f"{profile.id}/{uuid.uuid4()}.{file.extension}"
            await storage.save(bucket, path, file.content, file.content_type)
            saved.append(path)
            db.add(
                VendorDocument(
                    vendor_id=profile.id,
                    file_name=file.name,
                    content_type=file.content_type,
                    size_bytes=len(file.content),
                    storage_path=path,
                )
            )
        db.add(
            AuditLog(
                actor_id=user.id,
                action="vendor.resubmit" if resubmitting else "vendor.apply",
                target_type="vendor",
                target_id=profile.id,
                details={},
            )
        )
        await db.commit()
    except Exception:
        await db.rollback()
        try:
            await storage.remove(bucket, saved)
        except AppError:
            logger.error("Could not clean up %d uploaded files", len(saved))
        raise


async def get_vendor(db: AsyncSession, vendor_id: uuid.UUID, lock: bool = False) -> VendorProfile:
    query = (
        select(VendorProfile)
        .where(VendorProfile.id == vendor_id)
        .options(selectinload(VendorProfile.user), selectinload(VendorProfile.documents))
    )
    if lock:
        query = query.with_for_update(of=VendorProfile)
    vendor = await db.scalar(query)
    if vendor is None:
        raise AppError(404, "NOT_FOUND", "Vendor not found.")
    return vendor


async def change_status(
    db: AsyncSession, admin: User, vendor_id: uuid.UUID, action: str, reason: str | None
) -> None:
    vendor = await get_vendor(db, vendor_id, lock=True)
    allowed_from, new_status = TRANSITIONS[action]
    if vendor.status not in allowed_from:
        raise AppError(
            409, "WRONG_STATUS", f"This vendor is {vendor.status.lower()}, so that is not possible."
        )
    vendor.status = new_status
    vendor.status_reason = reason
    vendor.reviewed_by = admin.id
    vendor.reviewed_at = func.now()
    db.add(
        AuditLog(
            actor_id=admin.id,
            action=f"vendor.{action}",
            target_type="vendor",
            target_id=vendor.id,
            details={"reason": reason} if reason else {},
        )
    )
    await db.commit()
