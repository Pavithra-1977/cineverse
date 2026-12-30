"""Fills the public site each time it starts on Render, where commands can't be typed.

Everything is optional and comes from the service's Environment page:

DEMO_PASSWORD                  demo logins, four theatres and shows for the coming week
ADMIN_EMAIL, ADMIN_PASSWORD    the first administrator

An existing login keeps its password. A problem here is logged and never stops the site.
"""

import asyncio
import os
import traceback

from sqlalchemy import select

from app.core.database import get_engine, get_session_factory
from app.models import Role, UserRole
from scripts.create_admin import make_admin
from scripts.seed import fill

SHORTEST = 8


async def add_first_admin(email: str, password: str) -> None:
    async with get_session_factory()() as db:
        if await db.scalar(select(UserRole.user_id).where(UserRole.role == Role.ADMIN).limit(1)):
            print("Administrator: ready")
            return
    await make_admin(email, "Administrator", password)
    print("Administrator: added")


async def main() -> None:
    demo = os.environ.get("DEMO_PASSWORD", "")
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin = os.environ.get("ADMIN_PASSWORD", "")
    try:
        if demo and len(demo) < SHORTEST:
            print("DEMO_PASSWORD is too short, so no demo logins were added. Use 8 or more.")
        await fill(demo if len(demo) >= SHORTEST else None)
        if email and len(admin) >= SHORTEST:
            await add_first_admin(email, admin)
        elif email or admin:
            print("Set both ADMIN_EMAIL and ADMIN_PASSWORD (8 or more) to add an administrator.")
    except (Exception, SystemExit):
        traceback.print_exc()
        print("The sample data was not finished. The site still runs and tries again next start.")
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
