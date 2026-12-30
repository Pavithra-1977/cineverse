"""Checks Supabase login tokens and works out who is calling.

Supabase proves WHO someone is. What they may DO is read from our own database on
every request, so a suspension or role change takes effect immediately. Nothing in
the token's editable user_metadata is ever used for permissions.
"""

import logging
import uuid
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models import Role, User, UserRole, VendorProfile, VendorStatus

logger = logging.getLogger("cineverse")
bearer = HTTPBearer(auto_error=False, description="Supabase access token")


@lru_cache
def get_jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(get_settings().jwks_url, cache_jwk_set=True, lifespan=600, timeout=10)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    invalid = AppError(401, "NOT_LOGGED_IN", "Your login has expired. Please log in again.")
    try:
        if jwt.get_unverified_header(token).get("alg") == "HS256":
            logger.error("Supabase is using its legacy JWT secret. Switch to JWT signing keys.")
            raise invalid
        key = get_jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
        uuid.UUID(claims["sub"])
    except jwt.PyJWKClientConnectionError as exc:
        logger.error("Could not reach Supabase to check a login: %s", exc)
        raise AppError(503, "LOGIN_UNAVAILABLE", "Login is unavailable. Try again soon.") from exc
    except (jwt.PyJWTError, ValueError) as exc:
        raise invalid from exc
    if claims.get("is_anonymous"):
        raise invalid
    return claims


async def load_user(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.role_row), selectinload(User.vendor_profile))
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if credentials is None:
        raise AppError(401, "NOT_LOGGED_IN", "Please log in to continue.")
    claims = await run_in_threadpool(decode_token, credentials.credentials)
    user_id = uuid.UUID(claims["sub"])

    user = await load_user(db, user_id)
    if user is None:
        # First visit after sign-up: create the profile. The role is ALWAYS "USER".
        metadata = claims.get("user_metadata") or {}
        name = str(metadata.get("full_name") or "").strip()[:120]
        email = str(claims.get("email") or "")[:320]
        await db.execute(
            insert(User).values(id=user_id, email=email, full_name=name).on_conflict_do_nothing()
        )
        await db.execute(
            insert(UserRole).values(user_id=user_id, role=Role.USER).on_conflict_do_nothing()
        )
        await db.commit()
        user = await load_user(db, user_id)
        assert user is not None
    if not user.is_active:
        raise AppError(403, "ACCOUNT_DISABLED", "This account has been disabled.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise AppError(403, "NOT_ALLOWED", "Only administrators can do this.")
    return user


async def require_approved_vendor(user: CurrentUser) -> VendorProfile:
    """Every vendor management endpoint depends on this check."""
    if user.role != Role.VENDOR or user.vendor_profile is None:
        raise AppError(403, "NOT_ALLOWED", "Only vendors can do this.")
    status = user.vendor_profile.status
    if status != VendorStatus.APPROVED:
        raise AppError(403, f"VENDOR_{status}", "Your vendor account is not active.")
    return user.vendor_profile


Admin = Annotated[User, Depends(require_admin)]
ApprovedVendor = Annotated[VendorProfile, Depends(require_approved_vendor)]
