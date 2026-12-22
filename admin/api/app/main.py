"""YEGHNIK Admin API."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from . import leads as lead_rules
from .config import get_settings
from .db import SessionLocal
from .routers import admin, auth, catalogue, clients, leads, public, users

log = logging.getLogger("yeghnik")


async def _job_loop(interval: int) -> None:
    while True:
        try:
            with SessionLocal() as db:
                flagged = await asyncio.to_thread(lead_rules.check_unanswered, db)
            if flagged:
                log.info("Flagged unanswered leads: %s", flagged)
        except Exception:  # keep the loop alive; the next run retries
            log.exception("Lead check failed")
        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    task = asyncio.create_task(_job_loop(s.job_interval_seconds)) if s.run_jobs else None
    yield
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    s = get_settings()
    if s.env == "prod":
        weak = [n for n in ("secret_key", "content_token") if getattr(s, n).startswith("dev-")]
        if weak or not s.cookie_secure:
            raise RuntimeError(f"Refusing to start in prod: set YGH_SECRET_KEY, YGH_CONTENT_TOKEN, YGH_COOKIE_SECURE ({weak})")
    if not s.require_2fa:
        log.warning("Two-factor sign-in is OFF (YGH_REQUIRE_2FA=false). Spec 4.6 requires it before launch.")
    docs = s.env != "prod"
    app = FastAPI(
        title="YEGHNIK Admin API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    # Only the website's origins may call the public endpoints from a browser. The admin UI is served from the
    # same origin as the API, so it needs no CORS.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.public_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if request.url.path.startswith("/api/") and not request.url.path.startswith("/api/docs"):
            response.headers.setdefault("Cache-Control", "no-store")
        if s.cookie_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    for r in (auth, users, leads, clients, catalogue, admin, public):
        app.include_router(r.router)

    @app.get("/api/health")
    def health():
        return {"ok": True}

    return app


app = create_app()
