"""Immutable append-only activity & version history recorder."""
from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models.entities import ChangeHistory


def record_history(
    db: Session,
    *,
    website_id: str,
    user_id: str | None,
    user_name: str,
    action: str,
    detail: str = "",
    entity_type: str = "seo",
    entity_id: str = "",
    entity_label: str = "",
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    status: str = "Published",
    publishing_job_id: str | None = None,
    is_rollback: bool = False,
    rolled_back_from_id: str | None = None,
    can_rollback: bool = True,
) -> ChangeHistory:
    entry = ChangeHistory(
        website_id=website_id,
        user_id=user_id,
        user_name=user_name,
        action=action,
        detail=detail,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_label=entity_label,
        old_value=old_value or {},
        new_value=new_value or {},
        status=status,
        publishing_job_id=publishing_job_id,
        is_rollback=is_rollback,
        rolled_back_from_id=rolled_back_from_id,
        can_rollback=can_rollback,
    )
    db.add(entry)
    return entry
