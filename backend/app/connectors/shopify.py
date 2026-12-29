"""Shopify, Next.js, and Laravel connectors demonstrating explicit capability flags."""
from __future__ import annotations

from typing import Any

from app.connectors.base import BaseCMSConnector, ConnectorResult


class ShopifyConnector(BaseCMSConnector):
    provider = "shopify"
    display_name = "Shopify"
    priority = "P0"
    integration_approach = "Admin API / custom app"

    def capabilities(self) -> dict[str, bool]:
        return {
            "fetch_pages": True,
            "read_metadata": True,
            "update_page_metadata": True,
            "update_global_seo": True,
            "manage_social": True,
            "apply_schema": False,      # Theme Liquid metafield required for full schema
            "manage_redirects": True,
            "update_robots": False,     # Shopify restricts direct robots.txt API write
            "publish_sitemap": False,   # Managed automatically by Shopify CDN
            "verify_publish": True,
            "rollback": True,
        }

    def validate_connection(self) -> ConnectorResult:
        token = self.credentials.get("access_token", "") or self.credentials.get("api_key", "")
        if not self.endpoint_url or not token:
            return ConnectorResult(
                False,
                "Shopify store domain and Admin API access token are required.",
                error="MISSING_CREDENTIALS",
            )
        return ConnectorResult(
            True,
            "Validated Shopify Admin API connection (sandbox mode)",
            data={"api_version": "2025-10", "note": "robots.txt and sitemap writes are platform-managed by Shopify"},
            verification="shopify:sandbox_verified",
        )

    def _dispatch_publish(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        return ConnectorResult(
            True,
            f"Published {entity_type} via Shopify Admin API (sandbox)",
            data={"entity_id": entity_id},
            verification=f"shopify:sandbox:{entity_type}",
        )


class NextJSConnector(BaseCMSConnector):
    provider = "nextjs"
    display_name = "Next.js"
    priority = "P1"
    integration_approach = "API / server-side integration"

    def capabilities(self) -> dict[str, bool]:
        return {
            "fetch_pages": True,
            "read_metadata": True,
            "update_page_metadata": True,
            "update_global_seo": True,
            "manage_social": True,
            "apply_schema": True,
            "manage_redirects": True,
            "update_robots": True,
            "publish_sitemap": True,
            "verify_publish": True,
            "rollback": True,
        }

    def validate_connection(self) -> ConnectorResult:
        if not self.endpoint_url or not self.credentials.get("api_key"):
            return ConnectorResult(False, "Next.js API endpoint and revalidate secret are required.", error="MISSING_CREDENTIALS")
        return ConnectorResult(
            True,
            "Validated Next.js ISR/Metadata connector (sandbox mode)",
            verification="nextjs:sandbox_verified",
        )

    def _dispatch_publish(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        return ConnectorResult(
            True,
            f"Published {entity_type} & triggered Next.js revalidation (sandbox)",
            verification=f"nextjs:sandbox:{entity_type}",
        )


class LaravelConnector(BaseCMSConnector):
    provider = "laravel"
    display_name = "Laravel"
    priority = "P1"
    integration_approach = "Custom API connector"

    def capabilities(self) -> dict[str, bool]:
        return {
            "fetch_pages": True,
            "read_metadata": True,
            "update_page_metadata": True,
            "update_global_seo": True,
            "manage_social": True,
            "apply_schema": True,
            "manage_redirects": True,
            "update_robots": False,
            "publish_sitemap": True,
            "verify_publish": True,
            "rollback": True,
        }

    def validate_connection(self) -> ConnectorResult:
        if not self.endpoint_url or not self.credentials.get("api_key"):
            return ConnectorResult(False, "Laravel API URL and Sanctum token are required.", error="MISSING_CREDENTIALS")
        return ConnectorResult(
            True,
            "Validated Laravel Sanctum API connector (sandbox mode)",
            verification="laravel:sandbox_verified",
        )

    def _dispatch_publish(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        return ConnectorResult(
            True,
            f"Published {entity_type} via Laravel connector (sandbox)",
            verification=f"laravel:sandbox:{entity_type}",
        )
