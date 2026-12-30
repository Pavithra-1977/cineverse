"""CineVerse API. Clone Hackathon Build - Educational Project."""

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    admin,
    admin_monitoring,
    bookings,
    chat,
    discovery,
    issues,
    me,
    public,
    reviews,
    seats,
    suggestions,
    vendor,
    vendor_movies,
    vendor_sales,
    vendor_shows,
    vendor_theatres,
)
from app.core.config import get_settings
from app.core.database import get_engine
from app.core.errors import AppError, error_response, install_error_handlers
from app.core.rate_limit import client_address, enforce_limit, get_redis
from app.services.live import hub

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("cineverse")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    hub.start()
    yield
    await hub.stop()
    await get_engine().dispose()
    redis = get_redis()
    if redis is not None:
        await redis.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    production = settings.environment == "production"
    app = FastAPI(
        title="CineVerse API",
        description="Clone Hackathon Build - Educational Project.",
        version="0.8.0",
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )
    install_error_handlers(app)
    # We log each request ourselves, without the address details after "?", because those
    # can hold a visitor's position.
    logging.getLogger("uvicorn.access").disabled = True

    @app.middleware("http")
    async def limit_and_log(request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        try:
            if request.url.path != "/api/v1/health":
                await enforce_limit(
                    "all", client_address(request), settings.requests_per_minute, 60
                )
            response = await call_next(request)
        except AppError as exc:
            response = error_response(exc.status, exc.code, exc.message, headers=exc.headers)
        except Exception:
            # Full details go to the log. The visitor sees only a reference.
            logger.exception("Request %s failed", request_id)
            response = error_response(
                500, "SERVER_ERROR", f"Something went wrong. Reference: {request_id}"
            )
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        logger.info(
            "%s %s %s %.0fms",
            request.method, request.url.path, response.status_code,
            (time.perf_counter() - started) * 1000,
        )  # fmt: skip
        return response

    # Added last so it wraps everything, including error replies.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )

    api = APIRouter(prefix="/api/v1")
    for module in (
        public,
        discovery,
        reviews,
        seats,
        bookings,
        me,
        suggestions,
        chat,
        vendor,
        vendor_theatres,
        vendor_movies,
        vendor_shows,
        vendor_sales,
        issues,
        admin,
        admin_monitoring,
    ):
        api.include_router(module.router)
    app.include_router(api)
    return app


app = create_app()
