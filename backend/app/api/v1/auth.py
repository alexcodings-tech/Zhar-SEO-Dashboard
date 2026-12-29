"""Authentication & session endpoints (/api/v1/auth/*)."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_user_global_permissions, get_user_global_roles
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.entities import (
    Invitation,
    PasswordResetToken,
    RefreshTokenRecord,
    User,
    UserRole,
    WebsiteMember,
)
from app.schemas.api import (
    AcceptInviteRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserSummary,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(db: Session, user: User) -> UserSummary:
    roles = [r.name for r in get_user_global_roles(db, user)]
    perms = sorted(get_user_global_permissions(db, user))
    return UserSummary(
        id=user.id,
        name=user.name,
        email=user.email,
        status=user.status,
        avatar_color=user.avatar_color,
        roles=roles,
        permissions=perms,
        notification_preferences=user.notification_preferences or {},
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if user.status != "Active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Account is {user.status.lower()}")

    user.last_login_at = datetime.now(timezone.utc)
    access = create_access_token(user.id)
    refresh = create_refresh_token(user.id)

    db.add(
        RefreshTokenRecord(
            user_id=user.id,
            token_hash=hash_token(refresh),
            expires_at=datetime.now(timezone.utc) + timedelta(days=get_settings().REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()
    return TokenResponse(access_token=access, refresh_token=refresh, user=_serialize_user(db, user))


@router.post("/logout")
def logout(
    payload: RefreshRequest | None = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if payload and payload.refresh_token:
        rec = db.scalar(
            select(RefreshTokenRecord).where(RefreshTokenRecord.token_hash == hash_token(payload.refresh_token))
        )
        if rec:
            rec.revoked = True
            db.commit()
    return {"message": "Logged out successfully"}


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    rec = db.scalar(
        select(RefreshTokenRecord).where(
            RefreshTokenRecord.token_hash == hash_token(payload.refresh_token),
            RefreshTokenRecord.revoked.is_(False),
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked")

    user = db.get(User, decoded.get("sub"))
    if not user or user.status != "Active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable")

    rec.revoked = True
    new_access = create_access_token(user.id)
    new_refresh = create_refresh_token(user.id)
    db.add(
        RefreshTokenRecord(
            user_id=user.id,
            token_hash=hash_token(new_refresh),
            expires_at=datetime.now(timezone.utc) + timedelta(days=get_settings().REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()
    return TokenResponse(access_token=new_access, refresh_token=new_refresh, user=_serialize_user(db, user))


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user:
        raw_token = secrets.token_urlsafe(24)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        db.commit()
        # In development mode return a preview token so UI recovery flow can be exercised end-to-end
        if get_settings().APP_ENV == "development":
            return {
                "message": "If that account exists, a password reset link has been sent.",
                "dev_reset_token": raw_token,
            }
    return {"message": "If that account exists, a password reset link has been sent."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    rec = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_token(payload.token),
            PasswordResetToken.used.is_(False),
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used reset token")
    exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token expired")
    user = db.get(User, rec.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.password_hash = hash_password(payload.new_password)
    rec.used = True
    db.commit()
    return {"message": "Password reset successfully"}


@router.post("/accept-invite", response_model=TokenResponse)
def accept_invite(payload: AcceptInviteRequest, db: Session = Depends(get_db)) -> TokenResponse:
    invite = db.scalar(
        select(Invitation).where(
            Invitation.token_hash == hash_token(payload.token),
            Invitation.status == "Pending",
        )
    )
    if not invite:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invitation invalid or already accepted")
    existing = db.scalar(select(User).where(User.email == invite.email.lower()))
    if existing:
        user = existing
        user.status = "Active"
    else:
        user = User(
            name=payload.name.strip(),
            email=invite.email.lower(),
            password_hash=hash_password(payload.password),
            status="Active",
            avatar_color="#6D3BF0",
        )
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=invite.role_id))
    for wid in invite.website_ids or []:
        exists_mem = db.scalar(
            select(WebsiteMember).where(WebsiteMember.website_id == wid, WebsiteMember.user_id == user.id)
        )
        if not exists_mem:
            db.add(
                WebsiteMember(
                    website_id=wid,
                    user_id=user.id,
                    role_id=invite.role_id,
                    permission_overrides=invite.permission_overrides or {},
                )
            )
    invite.status = "Accepted"
    access = create_access_token(user.id)
    refresh = create_refresh_token(user.id)
    db.commit()
    return TokenResponse(access_token=access, refresh_token=refresh, user=_serialize_user(db, user))


@router.get("/me", response_model=UserSummary)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserSummary:
    return _serialize_user(db, user)
