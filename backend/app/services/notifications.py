"""In-app notification helper."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Notification, WebsiteMember, Role


def notify_website_roles(
    db: Session,
    *,
    website_id: str,
    category: str,
    severity: str,
    title: str,
    message: str,
    link: str = "",
    roles: tuple[str, ...] = ("Admin", "SEO Manager"),
) -> None:
    """Create in-app notifications scoped to website members with matching roles."""
    stmt = (
        select(WebsiteMember.user_id)
        .join(Role, WebsiteMember.role_id == Role.id)
        .where(WebsiteMember.website_id == website_id, Role.name.in_(roles))
    )
    user_ids = set(db.scalars(stmt).all())
    if not user_ids:
        # Platform-level fallback notice
        db.add(
            Notification(
                website_id=website_id,
                user_id=None,
                category=category,
                severity=severity,
                title=title,
                message=message,
                link=link,
            )
        )
        return
    for uid in user_ids:
        db.add(
            Notification(
                website_id=website_id,
                user_id=uid,
                category=category,
                severity=severity,
                title=title,
                message=message,
                link=link,
            )
        )
