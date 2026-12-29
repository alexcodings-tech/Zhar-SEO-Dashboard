"""SQLAlchemy 2.0 ORM models for the ZHAR SEO Management Platform.

Designed for PostgreSQL (with RLS policies in backend/sql/postgres_schema_rls.sql)
and portable to SQLite for local development and automated tests.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), default="")
    is_system: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    role_permissions: Mapped[list["RolePermission"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    permission_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), default="General")


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission_id: Mapped[str] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)

    role: Mapped["Role"] = relationship(back_populates="role_permissions")
    permission: Mapped["Permission"] = relationship()


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Active")  # Active, Invited, Suspended
    avatar_color: Mapped[str] = mapped_column(String(20), default="#6D3BF0")
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "in_app": True,
            "email": True,
            "webhook_url": "",
            "critical_issues": True,
            "audit_complete": True,
            "publishing": True,
            "approvals": True,
            "integration_errors": True,
        },
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user_roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    memberships: Mapped[list["WebsiteMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)

    user: Mapped["User"] = relationship(back_populates="user_roles")
    role: Mapped["Role"] = relationship()


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RefreshTokenRecord(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Website(Base):
    __tablename__ = "websites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    logo_url: Mapped[str] = mapped_column(String(500), default="")
    platform: Mapped[str] = mapped_column(String(50), default="custom_api")  # wordpress, shopify, custom_api, nextjs, laravel
    status: Mapped[str] = mapped_column(String(30), default="Active")  # Active, Inactive, Suspended, Archived
    integration_method: Mapped[str] = mapped_column(String(50), default="API")  # API, CMS plugin, custom connector
    verification_status: Mapped[str] = mapped_column(String(30), default="Pending")  # Pending, Verified, Failed
    verification_token: Mapped[str] = mapped_column(String(120), default=_uuid)
    default_language: Mapped[str] = mapped_column(String(30), default="en-IN")
    timezone: Mapped[str] = mapped_column(String(60), default="Asia/Kolkata")
    publishing_mode: Mapped[str] = mapped_column(String(30), default="direct")  # direct | approval_required
    gsc_connected: Mapped[bool] = mapped_column(Boolean, default=False)
    gsc_property: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    members: Mapped[list["WebsiteMember"]] = relationship(
        back_populates="website", cascade="all, delete-orphan"
    )
    global_settings: Mapped["GlobalSeoSetting | None"] = relationship(
        back_populates="website", uselist=False, cascade="all, delete-orphan"
    )
    integrations: Mapped[list["Integration"]] = relationship(
        back_populates="website", cascade="all, delete-orphan"
    )


class WebsiteMember(Base):
    __tablename__ = "website_members"
    __table_args__ = (UniqueConstraint("website_id", "user_id", name="uq_website_member"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False)
    # Optional page-level restriction for Editors (empty list = all pages in website)
    assigned_page_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Optional per-member permission overrides (grant/revoke specific keys)
    permission_overrides: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    website: Mapped["Website"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="memberships")
    role: Mapped["Role"] = relationship()


class Invitation(Base):
    __tablename__ = "invitations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    website_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    permission_overrides: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    invited_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Pending")  # Pending, Accepted, Revoked, Expired
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    role: Mapped["Role"] = relationship()


class Integration(Base):
    __tablename__ = "integrations"
    __table_args__ = (Index("ix_integrations_website_provider", "website_id", "provider"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # wordpress, shopify, custom_api, nextjs, laravel
    display_name: Mapped[str] = mapped_column(String(120), default="")
    endpoint_url: Mapped[str] = mapped_column(String(500), default="")
    credentials_encrypted: Mapped[str] = mapped_column(Text, default="")
    credentials_hint: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(30), default="Disconnected")  # Connected, Disconnected, Error, Expired
    mode: Mapped[str] = mapped_column(String(20), default="sandbox")  # sandbox | live
    capabilities: Mapped[dict[str, bool]] = mapped_column(JSON, default=dict)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    website: Mapped["Website"] = relationship(back_populates="integrations")


class GlobalSeoSetting(Base):
    __tablename__ = "global_seo_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    website_name: Mapped[str] = mapped_column(String(150), default="")
    favicon_url: Mapped[str] = mapped_column(String(500), default="")
    default_title: Mapped[str] = mapped_column(String(255), default="")
    default_description: Mapped[str] = mapped_column(Text, default="")
    title_separator: Mapped[str] = mapped_column(String(20), default="–")
    default_language: Mapped[str] = mapped_column(String(30), default="en-IN")
    default_canonical_url: Mapped[str] = mapped_column(String(500), default="")
    default_og_title: Mapped[str] = mapped_column(String(255), default="")
    default_og_description: Mapped[str] = mapped_column(Text, default="")
    default_og_image: Mapped[str] = mapped_column(String(500), default="")
    default_og_type: Mapped[str] = mapped_column(String(40), default="website")
    default_twitter_card: Mapped[str] = mapped_column(String(40), default="summary_large_image")
    default_twitter_handle: Mapped[str] = mapped_column(String(80), default="")
    default_schema_type: Mapped[str] = mapped_column(String(60), default="Organization")
    default_schema_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    robots_default_index: Mapped[bool] = mapped_column(Boolean, default=True)
    robots_default_follow: Mapped[bool] = mapped_column(Boolean, default=True)
    hreflang_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    trailing_slash: Mapped[bool] = mapped_column(Boolean, default=True)
    draft_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    published_version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    website: Mapped["Website"] = relationship(back_populates="global_settings")


class Page(Base):
    __tablename__ = "pages"
    __table_args__ = (UniqueConstraint("website_id", "slug", name="uq_website_page_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(255), default="")
    slug: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(String(700), nullable=False)
    page_type: Mapped[str] = mapped_column(String(50), default="page")  # home, service, product, blog, landing, legal, page
    icon: Mapped[str] = mapped_column(String(40), default="file")
    status: Mapped[str] = mapped_column(String(30), default="Active")  # Active, Draft, Archived
    word_count: Mapped[int] = mapped_column(Integer, default=650)
    h1_count: Mapped[int] = mapped_column(Integer, default=1)
    images_total: Mapped[int] = mapped_column(Integer, default=4)
    images_missing_alt: Mapped[int] = mapped_column(Integer, default=0)
    broken_links_count: Mapped[int] = mapped_column(Integer, default=0)
    http_status: Mapped[int] = mapped_column(Integer, default=200)
    is_https: Mapped[bool] = mapped_column(Boolean, default=True)
    indexed_status: Mapped[str] = mapped_column(String(30), default="Indexed")  # Indexed, Not Indexed, Excluded, Unknown
    indexing_source: Mapped[str] = mapped_column(String(30), default="crawler_estimate")  # gsc_verified | crawler_estimate
    seo_score: Mapped[int] = mapped_column(Integer, default=80)
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    seo: Mapped["PageSeo | None"] = relationship(
        back_populates="page", uselist=False, cascade="all, delete-orphan"
    )
    social: Mapped["SocialMetadata | None"] = relationship(
        back_populates="page", uselist=False, cascade="all, delete-orphan"
    )
    schemas: Mapped[list["SchemaConfig"]] = relationship(
        back_populates="page", cascade="all, delete-orphan"
    )


class PageSeo(Base):
    __tablename__ = "page_seo"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    use_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    meta_title: Mapped[str] = mapped_column(String(255), default="")
    meta_description: Mapped[str] = mapped_column(Text, default="")
    canonical_url: Mapped[str] = mapped_column(String(700), default="")
    robots_index: Mapped[bool] = mapped_column(Boolean, default=True)
    robots_follow: Mapped[bool] = mapped_column(Boolean, default=True)
    robots_advanced: Mapped[str] = mapped_column(String(120), default="")  # e.g., max-snippet:-1
    focus_keyword: Mapped[str] = mapped_column(String(120), default="")
    draft_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    published_version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    page: Mapped["Page"] = relationship(back_populates="seo")


class SocialMetadata(Base):
    __tablename__ = "social_metadata"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    use_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    og_title: Mapped[str] = mapped_column(String(255), default="")
    og_description: Mapped[str] = mapped_column(Text, default="")
    og_image: Mapped[str] = mapped_column(String(700), default="")
    og_image_filename: Mapped[str] = mapped_column(String(255), default="")
    og_image_width: Mapped[int] = mapped_column(Integer, default=1200)
    og_image_height: Mapped[int] = mapped_column(Integer, default=630)
    og_image_size_kb: Mapped[int] = mapped_column(Integer, default=256)
    og_type: Mapped[str] = mapped_column(String(40), default="website")
    og_url: Mapped[str] = mapped_column(String(700), default="")
    twitter_card: Mapped[str] = mapped_column(String(40), default="summary_large_image")
    twitter_title: Mapped[str] = mapped_column(String(255), default="")
    twitter_description: Mapped[str] = mapped_column(Text, default="")
    twitter_image: Mapped[str] = mapped_column(String(700), default="")
    draft_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    published_version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    page: Mapped["Page"] = relationship(back_populates="social")


class SchemaConfig(Base):
    __tablename__ = "schema_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[str | None] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), nullable=True, index=True)
    mode: Mapped[str] = mapped_column(String(20), default="default")  # default | custom | disabled
    schema_type: Mapped[str] = mapped_column(String(60), default="Organization")
    json_ld: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True)
    validation_errors: Mapped[list[str]] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    page: Mapped["Page | None"] = relationship(back_populates="schemas")


class Redirect(Base):
    __tablename__ = "redirects"
    __table_args__ = (UniqueConstraint("website_id", "source_url", name="uq_website_redirect_source"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(700), nullable=False)
    destination_url: Mapped[str] = mapped_column(String(700), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, default=301)  # 301, 302, 307, 308
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    publish_status: Mapped[str] = mapped_column(String(30), default="Published")  # Draft, Pending Approval, Published, Failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class RobotsVersion(Base):
    __tablename__ = "robots_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Sitemap(Base):
    __tablename__ = "sitemaps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    sitemap_url: Mapped[str] = mapped_column(String(700), default="")
    auto_generate: Mapped[bool] = mapped_column(Boolean, default=True)
    include_only_indexable: Mapped[bool] = mapped_column(Boolean, default=True)
    include_noindex: Mapped[bool] = mapped_column(Boolean, default=False)
    use_sitemap_index: Mapped[bool] = mapped_column(Boolean, default=False)
    xml_content: Mapped[str] = mapped_column(Text, default="")
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Active")
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    urls: Mapped[list["SitemapUrl"]] = relationship(
        back_populates="sitemap", cascade="all, delete-orphan"
    )


class SitemapUrl(Base):
    __tablename__ = "sitemap_urls"
    __table_args__ = (UniqueConstraint("sitemap_id", "page_id", name="uq_sitemap_page"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    sitemap_id: Mapped[str] = mapped_column(ForeignKey("sitemaps.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), nullable=False, index=True)
    included: Mapped[bool] = mapped_column(Boolean, default=True)
    changefreq: Mapped[str] = mapped_column(String(20), default="weekly")
    priority: Mapped[float] = mapped_column(Float, default=0.8)
    lastmod: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    sitemap: Mapped["Sitemap"] = relationship(back_populates="urls")
    page: Mapped["Page"] = relationship()


class SeoAudit(Base):
    __tablename__ = "seo_audits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    audit_type: Mapped[str] = mapped_column(String(30), default="full")  # full | selected
    trigger: Mapped[str] = mapped_column(String(30), default="manual")  # manual | scheduled
    status: Mapped[str] = mapped_column(String(30), default="Completed")  # Queued, Running, Completed, Failed
    score: Mapped[int] = mapped_column(Integer, default=0)
    category_scores: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    total_pages: Mapped[int] = mapped_column(Integer, default=0)
    pages_no_issues: Mapped[int] = mapped_column(Integer, default=0)
    warnings_count: Mapped[int] = mapped_column(Integer, default=0)
    critical_count: Mapped[int] = mapped_column(Integer, default=0)
    comparison: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    scoring_version: Mapped[str] = mapped_column(String(20), default="1.0")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    issues: Mapped[list["SeoIssue"]] = relationship(
        back_populates="audit", cascade="all, delete-orphan"
    )


class SeoIssue(Base):
    __tablename__ = "seo_issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    audit_id: Mapped[str] = mapped_column(ForeignKey("seo_audits.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[str | None] = mapped_column(ForeignKey("pages.id", ondelete="SET NULL"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    issue_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(20), default="Warning")  # Critical | Warning | Info
    affected_url: Mapped[str] = mapped_column(String(700), default="")
    evidence: Mapped[str] = mapped_column(Text, default="")
    recommendation: Mapped[str] = mapped_column(Text, default="")
    suggested_fix: Mapped[str] = mapped_column(Text, default="")
    resolution_status: Mapped[str] = mapped_column(String(30), default="Open")  # Open | Resolved | Ignored | Persistent
    diff_status: Mapped[str] = mapped_column(String(20), default="new")  # new | persistent | resolved
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    audit: Mapped["SeoAudit"] = relationship(back_populates="issues")


class AuditSchedule(Base):
    __tablename__ = "audit_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    audit_type: Mapped[str] = mapped_column(String(30), default="full")
    frequency: Mapped[str] = mapped_column(String(30), default="weekly")  # daily, weekly, monthly, custom
    day_of_week: Mapped[str] = mapped_column(String(20), default="Monday")
    run_time: Mapped[str] = mapped_column(String(10), default="02:00")
    timezone: Mapped[str] = mapped_column(String(60), default="Asia/Kolkata")
    cron_expression: Mapped[str] = mapped_column(String(80), default="0 2 * * 1")
    categories: Mapped[list[str]] = mapped_column(JSON, default=list)
    max_urls: Mapped[int] = mapped_column(Integer, default=500)
    notify_roles: Mapped[list[str]] = mapped_column(JSON, default=lambda: ["Admin", "SEO Manager"])
    auto_fix: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PublishingJob(Base):
    __tablename__ = "publishing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # page_seo, global_seo, social, schema, redirect, robots, sitemap
    entity_id: Mapped[str] = mapped_column(String(36), default="")
    entity_label: Mapped[str] = mapped_column(String(200), default="")
    field_summary: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(30), default="Draft", index=True)
    # Draft, Pending Approval, Approved, Rejected, Queued, Publishing, Published, Failed, Rolled Back
    mode: Mapped[str] = mapped_column(String(30), default="direct")  # direct | approval_required
    previous_value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    proposed_value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    payload_version: Mapped[int] = mapped_column(Integer, default=1)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    approved_payload_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    submitted_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    submitted_by_name: Mapped[str] = mapped_column(String(120), default="System")
    connector_provider: Mapped[str] = mapped_column(String(50), default="custom_api")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, default="")
    verification_result: Mapped[str] = mapped_column(String(255), default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    publishing_job_id: Mapped[str] = mapped_column(ForeignKey("publishing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_name: Mapped[str] = mapped_column(String(120), default="")
    decision: Mapped[str] = mapped_column(String(20), nullable=False)  # Approved | Rejected
    comments: Mapped[str] = mapped_column(Text, default="")
    approved_payload_version: Mapped[int] = mapped_column(Integer, default=1)
    approved_payload_hash: Mapped[str] = mapped_column(String(64), default="")
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    job: Mapped["PublishingJob"] = relationship(back_populates="approvals")


class ChangeHistory(Base):
    """Immutable append-only activity & version control log (rollbacks append new rows)."""

    __tablename__ = "change_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_name: Mapped[str] = mapped_column(String(120), default="System")
    action: Mapped[str] = mapped_column(String(180), nullable=False)
    detail: Mapped[str] = mapped_column(String(255), default="")
    entity_type: Mapped[str] = mapped_column(String(50), default="seo")
    entity_id: Mapped[str] = mapped_column(String(36), default="")
    entity_label: Mapped[str] = mapped_column(String(200), default="")
    old_value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    new_value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(40), default="Published")
    publishing_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_rollback: Mapped[bool] = mapped_column(Boolean, default=False)
    rolled_back_from_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    can_rollback: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class SearchMetric(Base):
    """Search Console performance time series (clearly tagged live vs illustrative sample)."""

    __tablename__ = "search_metrics"
    __table_args__ = (UniqueConstraint("website_id", "metric_date", name="uq_website_metric_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_date: Mapped[str] = mapped_column(String(20), nullable=False)  # YYYY-MM-DD
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    ctr: Mapped[float] = mapped_column(Float, default=0.0)
    avg_position: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(30), default="sample")  # gsc_live | sample


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    website_id: Mapped[str | None] = mapped_column(ForeignKey("websites.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(40), default="system")  # audit, publishing, approval, integration, security
    severity: Mapped[str] = mapped_column(String(20), default="info")  # info, success, warning, critical
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(255), default="")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class PlatformSetting(Base):
    __tablename__ = "platform_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
