"""Creates login accounts through Supabase. Used only by the setup commands."""

import uuid

import httpx

from app.core.config import get_settings


async def find_or_create_login(
    email: str, password: str | None, name: str
) -> tuple[uuid.UUID, bool]:
    """Returns the login id, and whether it was newly created."""
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=f"{settings.supabase_url}/auth/v1",
        headers={"apikey": settings.supabase_secret_key},
        timeout=30,
    ) as client:
        page = 1
        while True:
            reply = await client.get("/admin/users", params={"page": page, "per_page": 200})
            reply.raise_for_status()
            users = reply.json()["users"]
            for user in users:
                if user["email"].lower() == email.lower():
                    return uuid.UUID(user["id"]), False
            if len(users) < 200:
                break
            page += 1
        if not password:
            raise SystemExit(f"No login exists for {email}, so a password is needed.")
        reply = await client.post(
            "/admin/users",
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": name},
            },
        )
        if reply.status_code >= 400:
            raise SystemExit(f"Supabase refused the account: {reply.json().get('msg', reply.text)}")
        return uuid.UUID(reply.json()["id"]), True
