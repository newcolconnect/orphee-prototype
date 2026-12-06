"""ORPHÉE — application FastAPI : API + plateforme web servie depuis le même hôte."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import init_db
from .routers import auth, capsules, clients, notaries, public


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.demo_mode:
        from .db import SessionLocal
        from .seed import ensure_demo_accounts

        with SessionLocal() as db:
            ensure_demo_accounts(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="ORPHÉE",
        version="0.3.0",
        description=(
            "Capsule mémorielle scellée : budget de questions fini, réponses "
            "signées, certificat d'effacement vérifiable."
        ),
        docs_url="/docs" if settings.demo_mode else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.demo_mode else [],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @app.middleware("http")
    async def harden_responses(request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith(("/api", "/public")):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "connect-src 'self'; font-src 'self'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'; object-src 'none'"
        )
        return response

    app.include_router(auth.router)
    app.include_router(notaries.router)
    app.include_router(clients.router)
    app.include_router(capsules.router)
    app.include_router(public.router)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "demo": settings.demo_mode, "version": app.version}

    if settings.web_dir.exists():
        app.mount("/", StaticFiles(directory=str(settings.web_dir), html=True), name="web")

    return app


app = create_app()
