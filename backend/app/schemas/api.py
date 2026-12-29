"""Pydantic v2 request and response schemas for ZHAR SEO API v1."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


# --- Auth ---
class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=6)


class AcceptInviteRequest(BaseModel):
    token: str
    name: str
    password: str = Field(min_length=6)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    email: str
    status: str
    avatar_color: str
    roles: list[str] = []
    permissions: list[str] = []
    notification_preferences: dict[str, Any] = {}
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary


# --- Websites & Integrations ---
class WebsiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    domain: str = Field(min_length=3, max_length=255)
    logo_url: str = ""
    platform: str = "custom_api"
    integration_method: str = "API"
    default_language: str = "en-IN"
    timezone: str = "Asia/Kolkata"
    publishing_mode: str = "direct"


class WebsiteUpdate(BaseModel):
    name: str | None = None
    domain: str | None = None
    logo_url: str | None = None
    platform: str | None = None
    status: str | None = None
    integration_method: str | None = None
    default_language: str | None = None
    timezone: str | None = None
    publishing_mode: str | None = None
    gsc_connected: bool | None = None
    gsc_property: str | None = None


class WebsiteMemberAssign(BaseModel):
    user_id: str
    role_id: str
    assigned_page_ids: list[str] = []
    permission_overrides: dict[str, bool] = {}


class IntegrationCreate(BaseModel):
    provider: str
    display_name: str = ""
    endpoint_url: str = ""
    mode: str = "sandbox"
    credentials: dict[str, Any] = {}


# --- Team & RBAC ---
class InvitationCreate(BaseModel):
    email: str
    role_id: str
    website_ids: list[str] = []
    permission_overrides: dict[str, bool] = {}


class RolePermissionsUpdate(BaseModel):
    permission_keys: list[str]


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str = ""
    permission_keys: list[str] = []


# --- Pages, SEO, Social, Schema ---
class PageCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subtitle: str = ""
    slug: str = Field(min_length=1, max_length=500)
    page_type: str = "page"
    icon: str = "file"


class PageSeoUpdate(BaseModel):
    use_custom: bool = True
    meta_title: str = ""
    meta_description: str = ""
    canonical_url: str = ""
    robots_index: bool = True
    robots_follow: bool = True
    robots_advanced: str = ""
    focus_keyword: str = ""
    action: str = "publish"  # draft | submit | publish
    idempotency_key: str | None = None


class GlobalSeoUpdate(BaseModel):
    website_name: str | None = None
    favicon_url: str | None = None
    default_title: str | None = None
    default_description: str | None = None
    title_separator: str | None = None
    default_language: str | None = None
    default_canonical_url: str | None = None
    default_og_title: str | None = None
    default_og_description: str | None = None
    default_og_image: str | None = None
    default_og_type: str | None = None
    default_twitter_card: str | None = None
    default_twitter_handle: str | None = None
    default_schema_type: str | None = None
    default_schema_json: dict[str, Any] | None = None
    robots_default_index: bool | None = None
    robots_default_follow: bool | None = None
    hreflang_enabled: bool | None = None
    trailing_slash: bool | None = None
    action: str = "publish"


class SocialMetadataUpdate(BaseModel):
    use_custom: bool = True
    og_title: str = ""
    og_description: str = ""
    og_image: str = ""
    og_image_filename: str = ""
    og_image_width: int = 1200
    og_image_height: int = 630
    og_image_size_kb: int = 256
    og_type: str = "website"
    og_url: str = ""
    twitter_card: str = "summary_large_image"
    twitter_title: str = ""
    twitter_description: str = ""
    twitter_image: str = ""
    action: str = "publish"


class SchemaCreateUpdate(BaseModel):
    page_id: str | None = None
    mode: str = "custom"  # default | custom | disabled
    schema_type: str = "Organization"
    json_ld: dict[str, Any] = {}
    action: str = "publish"


class SchemaValidateRequest(BaseModel):
    raw_json: str | None = None
    json_ld: dict[str, Any] | None = None


class BulkPageAction(BaseModel):
    page_ids: list[str]
    action: str  # set_index | set_noindex | set_default | include_sitemap | exclude_sitemap


# --- Technical SEO ---
class RedirectCreate(BaseModel):
    source_url: str
    destination_url: str
    status_code: int = 301
    is_active: bool = True


class RedirectUpdate(BaseModel):
    source_url: str | None = None
    destination_url: str | None = None
    status_code: int | None = None
    is_active: bool | None = None


class RedirectBulkDelete(BaseModel):
    ids: list[str]


class RedirectImportPayload(BaseModel):
    csv_text: str


class RobotsUpdate(BaseModel):
    content: str
    confirm_dangerous: bool = False
    action: str = "publish"


class SitemapSettingsUpdate(BaseModel):
    auto_generate: bool | None = None
    include_only_indexable: bool | None = None
    include_noindex: bool | None = None
    use_sitemap_index: bool | None = None


class SitemapUrlToggle(BaseModel):
    page_id: str
    included: bool
    changefreq: str | None = None
    priority: float | None = None


# --- Audits ---
class AuditStartRequest(BaseModel):
    audit_type: str = "full"
    page_ids: list[str] = []


class AuditScheduleCreate(BaseModel):
    audit_type: str = "full"
    frequency: str = "weekly"
    day_of_week: str = "Monday"
    run_time: str = "02:00"
    timezone: str = "Asia/Kolkata"
    cron_expression: str = "0 2 * * 1"
    categories: list[str] = []
    max_urls: int = 500
    notify_roles: list[str] = ["Admin", "SEO Manager"]
    auto_fix: bool = False
    enabled: bool = True


# --- Publishing ---
class PublishingSubmitRequest(BaseModel):
    website_id: str
    entity_type: str
    entity_id: str = ""
    entity_label: str = ""
    field_summary: str = ""
    previous_value: dict[str, Any] = {}
    proposed_value: dict[str, Any] = {}
    action: str = "submit"
    idempotency_key: str | None = None


class ApprovalDecisionRequest(BaseModel):
    comments: str = ""
    auto_publish: bool = True


class DraftRevisionRequest(BaseModel):
    proposed_value: dict[str, Any]


# --- Platform / Notification settings ---
class NotificationPrefsUpdate(BaseModel):
    preferences: dict[str, Any]


class ScoringWeightsUpdate(BaseModel):
    weights: dict[str, int]
