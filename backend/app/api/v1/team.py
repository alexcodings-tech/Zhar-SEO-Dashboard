"""Team, Invitations, Roles, and Configurable Permission Matrix endpoints."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_platform_permission
from app.core.security import hash_token
from app.models.entities import (
    Invitation,
    Permission,
    Role,
    RolePermission,
    User,
    UserRole,
    WebsiteMember,
)
from app.schemas.api import InvitationCreate, RoleCreate, RolePermissionsUpdate

router = APIRouter(prefix="/team", tags=["Team & RBAC"])


@router.get("/roles")
def list_roles(_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    permissions = db.scalars(select(Permission).order_by(Permission.category, Permission.label)).all()
    roles = db.scalars(
        select(Role).options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
    ).all()
    return {
        "permissions": [
            {"key": p.permission_key, "label": p.label, "category": p.category}
            for p in permissions
        ],
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "is_system": r.is_system,
                "permission_keys": sorted(
                    rp.permission.permission_key for rp in r.role_permissions if rp.permission
                ),
            }
            for r in roles
        ],
    }


@router.post("/roles", status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreate,
    _user: User = Depends(require_platform_permission("platform_settings")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if db.scalar(select(Role).where(Role.name == payload.name.strip())):
        raise HTTPException(status_code=409, detail="Role already exists")
    role = Role(name=payload.name.strip(), description=payload.description, is_system=False)
    db.add(role)
    db.flush()
    perms = db.scalars(select(Permission).where(Permission.permission_key.in_(payload.permission_keys))).all()
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))
    db.commit()
    return {"id": role.id, "name": role.name, "permission_keys": [p.permission_key for p in perms]}


@router.put("/roles/{role_id}/permissions")
def update_role_permissions(
    role_id: str,
    payload: RolePermissionsUpdate,
    _user: User = Depends(require_platform_permission("manage_users")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    role = db.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.name == "Super Admin":
        raise HTTPException(status_code=400, detail="Super Admin always retains all platform permissions")

    existing = db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all()
    for rp in existing:
        db.delete(rp)
    db.flush()

    perms = db.scalars(select(Permission).where(Permission.permission_key.in_(payload.permission_keys))).all()
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))
    db.commit()
    return {"role_id": role.id, "role_name": role.name, "permission_keys": sorted(p.permission_key for p in perms)}


@router.get("/users")
def list_users(
    _user: User = Depends(require_platform_permission("manage_users")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    users = db.scalars(
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role),
            selectinload(User.memberships).selectinload(WebsiteMember.website),
            selectinload(User.memberships).selectinload(WebsiteMember.role),
        )
        .order_by(User.created_at.asc())
    ).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "status": u.status,
            "avatar_color": u.avatar_color,
            "global_roles": [ur.role.name for ur in u.user_roles if ur.role],
            "websites": [
                {
                    "website_id": m.website_id,
                    "website_name": m.website.name if m.website else "",
                    "domain": m.website.domain if m.website else "",
                    "role_name": m.role.name if m.role else "",
                    "assigned_page_count": len(m.assigned_page_ids or []),
                }
                for m in u.memberships
            ],
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        }
        for u in users
    ]


@router.get("/invitations")
def list_invitations(
    _user: User = Depends(require_platform_permission("manage_users")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Invitation).options(selectinload(Invitation.role)).order_by(Invitation.created_at.desc())
    ).all()
    return [
        {
            "id": inv.id,
            "email": inv.email,
            "role_name": inv.role.name if inv.role else "",
            "website_ids": inv.website_ids or [],
            "status": inv.status,
            "expires_at": inv.expires_at.isoformat() if inv.expires_at else None,
            "created_at": inv.created_at.isoformat() if inv.created_at else None,
        }
        for inv in rows
    ]


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
def invite_user(
    payload: InvitationCreate,
    user: User = Depends(require_platform_permission("manage_users")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    role = db.get(Role, payload.role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    raw_token = secrets.token_urlsafe(24)
    invite = Invitation(
        email=payload.email.strip().lower(),
        role_id=role.id,
        website_ids=payload.website_ids,
        permission_overrides=payload.permission_overrides,
        token_hash=hash_token(raw_token),
        invited_by_id=user.id,
        status="Pending",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(invite)
    db.commit()
    return {
        "id": invite.id,
        "email": invite.email,
        "role_name": role.name,
        "website_ids": invite.website_ids,
        "status": invite.status,
        "invite_token_preview": raw_token,
    }


@router.delete("/invitations/{invitation_id}")
def revoke_invitation(
    invitation_id: str,
    _user: User = Depends(require_platform_permission("manage_users")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    inv = db.get(Invitation, invitation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Invitation not found")
    inv.status = "Revoked"
    db.commit()
    return {"message": "Invitation revoked"}
