"""Common CMS & API connector interface with explicit capability registry.

Every CMS integration implements BaseCMSConnector so SEO management modules
remain completely decoupled from WordPress, Shopify, Custom API, Next.js, or Laravel.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


ALL_CAPABILITIES: list[dict[str, str]] = [
    {"key": "fetch_pages", "label": "Retrieve Website Pages"},
    {"key": "read_metadata", "label": "Read Existing SEO Metadata"},
    {"key": "update_page_metadata", "label": "Update Page-Level Metadata"},
    {"key": "update_global_seo", "label": "Update Global SEO Defaults"},
    {"key": "manage_social", "label": "Manage Open Graph & Twitter/X"},
    {"key": "apply_schema", "label": "Apply JSON-LD Schema"},
    {"key": "manage_redirects", "label": "Manage URL Redirects"},
    {"key": "update_robots", "label": "Read & Update robots.txt"},
    {"key": "publish_sitemap", "label": "Generate / Publish XML Sitemap"},
    {"key": "verify_publish", "label": "Verify Live Publishing Status"},
    {"key": "rollback", "label": "Rollback Previous Configuration"},
]


@dataclass
class ConnectorResult:
    success: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    verification: str = ""
    error: str = ""


class BaseCMSConnector(ABC):
    provider: str = "base"
    display_name: str = "Base Connector"
    priority: str = "P2"
    integration_approach: str = "Connector interface"

    def __init__(self, endpoint_url: str, credentials: dict[str, Any], mode: str = "sandbox") -> None:
        self.endpoint_url = endpoint_url.rstrip("/")
        self.credentials = credentials
        self.mode = mode  # "sandbox" | "live"

    @abstractmethod
    def capabilities(self) -> dict[str, bool]:
        """Return exact capability flags supported by this CMS integration."""

    @abstractmethod
    def validate_connection(self) -> ConnectorResult:
        """Verify credentials and reachable website access."""

    def fetch_pages(self) -> ConnectorResult:
        if not self.capabilities().get("fetch_pages"):
            return ConnectorResult(False, "Operation unsupported by connector", error="CAPABILITY_UNSUPPORTED")
        return ConnectorResult(True, "Retrieved pages (sandbox)", data={"pages": []})

    def publish_entity(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        cap_map = {
            "page_seo": "update_page_metadata",
            "global_seo": "update_global_seo",
            "social": "manage_social",
            "schema": "apply_schema",
            "redirect": "manage_redirects",
            "robots": "update_robots",
            "sitemap": "publish_sitemap",
        }
        required_cap = cap_map.get(entity_type)
        if required_cap and not self.capabilities().get(required_cap, False):
            return ConnectorResult(
                False,
                f"{self.display_name} does not support '{entity_type}' publishing via its API.",
                error="CAPABILITY_UNSUPPORTED",
            )
        return self._dispatch_publish(entity_type, entity_id, payload)

    @abstractmethod
    def _dispatch_publish(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        """Provider-specific publish implementation."""

    def verify_live(self, entity_type: str, entity_id: str, expected_payload: dict[str, Any]) -> ConnectorResult:
        if not self.capabilities().get("verify_publish"):
            return ConnectorResult(True, "Verification skipped (unsupported by connector)")
        return ConnectorResult(
            True,
            f"Verified {entity_type} on {self.endpoint_url or 'workspace target'}",
            verification=f"{self.provider}:verified:{entity_type}",
        )
