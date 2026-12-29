"""ZHAR SEO Management Platform — FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.seed import seed_core_rbac, seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        # Always ensure core roles, permissions, scoring weights, and initial Super Admin exist (NO mocked sites/data!)
        seed_core_rbac(db)
        if settings.AUTO_SEED_DEMO_DATA:
            seed_database(db)
    yield


settings = get_settings()
app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Unified multi-website technical and on-page SEO management platform by ZHAR Tech.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.APP_NAME, "version": "1.0.0"}


app.include_router(api_router, prefix=settings.API_PREFIX)
