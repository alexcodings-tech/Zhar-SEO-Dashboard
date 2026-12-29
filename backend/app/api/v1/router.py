"""Aggregated API v1 router."""
from fastapi import APIRouter

from app.api.v1 import ai, audits, auth, notifications, publishing, seo, team, technical, websites

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(websites.router)
api_router.include_router(team.router)
api_router.include_router(seo.router)
api_router.include_router(technical.router)
api_router.include_router(audits.router)
api_router.include_router(publishing.router)
api_router.include_router(notifications.router)
api_router.include_router(ai.router)
