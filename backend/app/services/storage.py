"""File storage in Supabase. Only the backend holds the key.

Vendor documents are private. Posters are public, because every visitor sees them.
"""

import logging
from functools import lru_cache

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger("cineverse")


class SupabaseStorage:
    def __init__(self) -> None:
        settings = get_settings()
        self.base = f"{settings.supabase_url}/storage/v1"
        self.client = httpx.AsyncClient(
            headers={"apikey": settings.supabase_secret_key}, timeout=30
        )

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            response = await self.client.request(method, f"{self.base}{path}", **kwargs)
            response.raise_for_status()
            return response
        except httpx.HTTPError as exc:
            # The log gets the kind of failure only, never keys or file contents.
            status = getattr(getattr(exc, "response", None), "status_code", "no reply")
            logger.error("Storage %s failed (%s, %s)", method, type(exc).__name__, status)
            raise AppError(503, "STORAGE_UNAVAILABLE", "File storage is unavailable.") from exc

    async def ensure_buckets(self) -> list[str]:
        """Create or correct both storage areas. Returns the names that were created."""
        settings = get_settings()
        existing = {item["id"] for item in (await self._call("GET", "/bucket")).json()}
        images = ["image/jpeg", "image/png"]
        wanted = {
            settings.documents_bucket: {
                "public": False,
                "file_size_limit": settings.max_document_bytes,
                "allowed_mime_types": ["application/pdf", *images],
            },
            settings.posters_bucket: {
                "public": True,
                "file_size_limit": settings.max_poster_bytes,
                "allowed_mime_types": [*images, "image/webp"],
            },
        }
        for name, rules in wanted.items():
            if name in existing:
                await self._call("PUT", f"/bucket/{name}", json=rules)
            else:
                await self._call("POST", "/bucket", json={"id": name, "name": name, **rules})
        return [name for name in wanted if name not in existing]

    async def save(self, bucket: str, path: str, content: bytes, content_type: str) -> None:
        await self._call(
            "POST",
            f"/object/{bucket}/{path}",
            content=content,
            headers={"content-type": content_type, "cache-control": "max-age=31536000"},
        )

    async def remove(self, bucket: str, paths: list[str]) -> None:
        if paths:
            await self._call("DELETE", f"/object/{bucket}", json={"prefixes": paths})

    async def temporary_link(self, bucket: str, path: str, seconds: int) -> str:
        response = await self._call(
            "POST", f"/object/sign/{bucket}/{path}", json={"expiresIn": seconds}
        )
        return f"{self.base}{response.json()['signedURL']}"


def poster_url(path: str | None) -> str | None:
    if path is None:
        return None
    settings = get_settings()
    return f"{settings.supabase_url}/storage/v1/object/public/{settings.posters_bucket}/{path}"


@lru_cache
def get_storage() -> SupabaseStorage:
    return SupabaseStorage()
