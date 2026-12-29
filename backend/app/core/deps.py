"""FastAPI authentication, RBAC, and strict website-isolation dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db, set_postgres_rls_context
from app.core.rbac import ALL_PERMISSION_KEYS
from app.core.security import decode_token
from app.models.entities import (
    Page,
    Role,
    RolePermission,
    User,
    UserRole,
    Website,
    WebsiteMember,
)

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class WebsiteContext:
    user: User
    website: Website
    role_name: str
    permissions: set[str]
    membership: WebsiteMember | None
    is_super_admin: bool


def _role_permissions(db: Session, role_id: str) -> set[str]:
    stmt = (
        select(RolePermission)
        .options(selectinload(RolePermission.permission))
        .where(RolePermission.role_id == role_id)
    )
    rows = db.scalars(stmt).all()
    return {r.permission.permission_key for r in rows if r.permission}


def get_user_global_roles(db: Session, user: User) -> list[Role]:
    stmt = select(UserRole).options(selectinload(UserRole.role)).where(UserRole.user_id == user.id)
    return [ur.role for ur in db.scalars(stmt).all() if ur.role]


def is_user_super_admin(db: Session, user: User) -> bool:
    return any(r.name == "Super Admin" for r in get_user_global_roles(db, user))


def get_user_global_permissions(db: Session, user: User) -> set[str]:
    roles = get_user_global_roles(db, user)
    if any(r.name == "Super Admin" for r in roles):
        return set(ALL_PERMISSION_KEYS)
    perms: set[str] = set()
    for role in roles:
        perms |= _role_permissions(db, role.id)
    return perms


def get_user_accessible_websites(db: Session, user: User) -> list[tuple[Website, str]]:
    if is_user_super_admin(db, user):
        sites = db.scalars(
            select(Website).where(Website.status != "Archived").order_by(Website.created_at.asc())
        ).all()
        return [(s, "Super Admin") for s in sites]
    stmt = (
        select(WebsiteMember)
        .options(selectinload(WebsiteMember.website), selectinload(WebsiteMember.role))
        .where(WebsiteMember.user_id == user.id)
    )
    memberships = db.scalars(stmt).all()
    result: list[tuple[Website, str]] = []
    for m in memberships:
        if m.website and m.website.status != "Archived":
            result.append((m.website, m.role.name if m.role else "Viewer"))
    return sorted(result, key=lambda pair: pair[0].created_at)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = db.get(User, user_id)
    if not user or user.status != "Active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or not found")

    set_postgres_rls_context(db, user.id, None, is_user_super_admin(db, user))
    return user


def resolve_website_context(
    db: Session,
    user: User,
    website_id: str,
    required_permission: str | None = None,
) -> WebsiteContext:
    website = db.get(Website, website_id)
    if not website or website.status == "Archived":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Website not found")

    super_admin = is_user_super_admin(db, user)
    if super_admin:
        set_postgres_rls_context(db, user.id, website.id, True)
        return WebsiteContext(
            user=user,
            website=website,
            role_name="Super Admin",
            permissions=set(ALL_PERMISSION_KEYS),
            membership=None,
            is_super_admin=True,
        )

    membership = db.scalar(
        select(WebsiteMember)
        .options(selectinload(WebsiteMember.role))
        .where(WebsiteMember.website_id == website_id, WebsiteMember.user_id == user.id)
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this website workspace",
        )

    perms = _role_permissions(db, membership.role_id)
    # Apply explicit per-member overrides (grant or revoke)
    if membership.permission_overrides:
        for key, allowed in membership.permission_overrides.items():
            if allowed:
                perms.add(key)
            else:
                perms.discard(key)

    if required_permission and required_permission not in perms:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission required: {required_permission}",
        )

    set_postgres_rls_context(db, user.id, website.id, False)
    return WebsiteContext(
        user=user,
        website=website,
        role_name=membership.role.name if membership.role else "Viewer",
        permissions=perms,
        membership=membership,
        is_super_admin=False,
    )


def require_page_access(
    db: Session,
    user: User,
    page_id: str,
    required_permission: str | None = None,
) -> tuple[Page, WebsiteContext]:
    page = db.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")
    ctx = resolve_website_context(db, user, page.website_id, required_permission)
    # Enforce optional Editor page-level scoping
    if (
        ctx.membership
        and ctx.membership.assigned_page_ids
        and len(ctx.membership.assigned_page_ids) > 0
        and page.id not in ctx.membership.assigned_page_ids
        and required_permission == "edit_page_seo"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to edit this specific page",
        )
    return page, ctx


def require_platform_permission(permission_key: str) -> Callable[..., User]:
    def _dependency(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
        perms = get_user_global_permissions(db, user)
        if permission_key not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Platform permission required: {permission_key}",
            )
        return user

    return _dependency
