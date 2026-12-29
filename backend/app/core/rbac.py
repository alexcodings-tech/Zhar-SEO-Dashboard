"""Configurable Role-Based Access Control (RBAC) constants and helpers."""
from __future__ import annotations

ALL_PERMISSIONS: list[dict[str, str]] = [
    {"key": "platform_settings", "label": "Platform settings", "category": "Platform"},
    {"key": "manage_users", "label": "Manage users", "category": "Platform"},
    {"key": "add_websites", "label": "Add websites", "category": "Websites"},
    {"key": "manage_integrations", "label": "Manage integrations", "category": "Websites"},
    {"key": "view_dashboard", "label": "View dashboard", "category": "SEO"},
    {"key": "edit_global_seo", "label": "Edit global SEO", "category": "SEO"},
    {"key": "edit_page_seo", "label": "Edit page SEO", "category": "SEO"},
    {"key": "run_audits", "label": "Run audits", "category": "Auditing"},
    {"key": "manage_redirects", "label": "Manage redirects", "category": "Technical SEO"},
    {"key": "edit_robots", "label": "Edit robots.txt", "category": "Technical SEO"},
    {"key": "manage_sitemap", "label": "Manage sitemap", "category": "Technical SEO"},
    {"key": "manage_schema", "label": "Manage schema", "category": "Technical SEO"},
    {"key": "approve_publishing", "label": "Approve publishing", "category": "Publishing"},
    {"key": "direct_publish", "label": "Direct publish", "category": "Publishing"},
    {"key": "view_history", "label": "View history", "category": "Governance"},
    {"key": "view_own_history", "label": "View own changes", "category": "Governance"},
]

ALL_PERMISSION_KEYS: set[str] = {p["key"] for p in ALL_PERMISSIONS}

DEFAULT_ROLE_PERMISSIONS: dict[str, list[str]] = {
    "Super Admin": sorted(ALL_PERMISSION_KEYS),
    "Admin": [
        "manage_users",
        "add_websites",
        "manage_integrations",
        "view_dashboard",
        "edit_global_seo",
        "edit_page_seo",
        "run_audits",
        "manage_redirects",
        "edit_robots",
        "manage_sitemap",
        "manage_schema",
        "approve_publishing",
        "direct_publish",
        "view_history",
        "view_own_history",
    ],
    "SEO Manager": [
        "view_dashboard",
        "edit_global_seo",
        "edit_page_seo",
        "run_audits",
        "manage_redirects",
        "edit_robots",
        "manage_sitemap",
        "manage_schema",
        "direct_publish",
        "view_history",
        "view_own_history",
    ],
    "Editor": [
        "view_dashboard",
        "edit_page_seo",
        "view_own_history",
    ],
    "Viewer": [
        "view_dashboard",
        "view_history",
    ],
}

ROLE_DESCRIPTIONS: dict[str, str] = {
    "Super Admin": "Full platform and all website access",
    "Admin": "Full management of assigned websites",
    "SEO Manager": "SEO editing, audits, recommendations and publishing",
    "Editor": "Assigned page metadata and social settings",
    "Viewer": "Read-only dashboard, reports and audit results",
}
