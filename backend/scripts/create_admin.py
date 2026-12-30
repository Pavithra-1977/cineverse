"""Makes an administrator. There is no public way to do this.

python -m scripts.create_admin --email you@example.com
"""

import argparse
import asyncio
import getpass

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.database import get_engine, get_session_factory
from app.models import AuditLog, Role, User, UserRole, VendorProfile
from scripts.supabase_admin import find_or_create_login


async def make_admin(email: str, name: str, password: str | None) -> bool:
    login_id, created = await find_or_create_login(email, password, name)
    async with get_session_factory()() as db:
        if await db.scalar(select(VendorProfile.id).where(VendorProfile.user_id == login_id)):
            raise SystemExit("This account is a vendor. Use a different email for the admin.")
        await db.execute(
            insert(User).values(id=login_id, email=email, full_name=name).on_conflict_do_nothing()
        )
        await db.execute(
            insert(UserRole)
            .values(user_id=login_id, role=Role.ADMIN)
            .on_conflict_do_update(index_elements=["user_id"], set_={"role": Role.ADMIN})
        )
        db.add(
            AuditLog(
                actor_id=None, action="user.make_admin", target_type="user",
                target_id=login_id, details={"by": "create_admin command"},
            )
        )  # fmt: skip
        await db.commit()
    return created


async def main() -> None:
    parser = argparse.ArgumentParser(description="Create a CineVerse administrator")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    args = parser.parse_args()
    try:
        email = validate_email(args.email, check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise SystemExit(str(exc)) from exc
    print("If this email already has a login, its password stays the same.")
    password = getpass.getpass("Password for a new login (hidden while you type): ")
    created = await make_admin(email, args.name, password or None)
    print(f"{email} is now an administrator ({'new' if created else 'existing'} login).")
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
