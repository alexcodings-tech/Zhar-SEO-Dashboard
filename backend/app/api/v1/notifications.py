"""Notifications & Platform Settings endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_platform_permission
from app.models.entities import Notification, PlatformSetting, User
from app.schemas.api import NotificationPrefsUpdate, ScoringWeightsUpdate
from app.services.seo_scoring import DEFAULT_SCORING_WEIGHTS

router = APIRouter(tags=["Notifications & Settings"])


@router.get("/notifications")
def list_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = db.scalars(
        select(Notification)
        .where(or_(Notification.user_id == user.id, Notification.user_id.is_(None)))
        .order_by(Notification.created_at.desc())
        .limit(40)
    ).all()
    return {
        "unread_count": sum(1 for n in rows if not n.is_read),
        "items": [
            {
                "id": n.id,
                "website_id": n.website_id,
                "category": n.category,
                "severity": n.severity,
                "title": n.title,
                "message": n.message,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in rows
        ],
    }


@router.post("/notifications/{notification_id}/read")
def mark_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    n = db.get(Notification, notification_id)
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"message": "Marked as read"}


@router.post("/notifications/read-all")
def mark_all_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    rows = db.scalars(
        select(Notification).where(
            or_(Notification.user_id == user.id, Notification.user_id.is_(None)),
            Notification.is_read.is_(False),
        )
    ).all()
    for n in rows:
        n.is_read = True
    db.commit()
    return {"message": "All notifications marked read"}


@router.put("/settings/notifications")
def update_notification_prefs(
    payload: NotificationPrefsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user.notification_preferences = {**(user.notification_preferences or {}), **payload.preferences}
    db.commit()
    return {"preferences": user.notification_preferences}


@router.get("/settings/scoring-weights")
def get_scoring_weights(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "scoring_weights"))
    return {"weights": row.value if row else DEFAULT_SCORING_WEIGHTS}


@router.put("/settings/scoring-weights")
def update_scoring_weights(
    payload: ScoringWeightsUpdate,
    _user: User = Depends(require_platform_permission("platform_settings")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    total = sum(payload.weights.values())
    if total <= 0:
        raise HTTPException(status_code=400, detail="Weights must sum to a positive number")
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "scoring_weights"))
    if row:
        row.value = payload.weights
    else:
        db.add(PlatformSetting(key="scoring_weights", value=payload.weights))
    db.commit()
    return {"weights": payload.weights, "total": total}
