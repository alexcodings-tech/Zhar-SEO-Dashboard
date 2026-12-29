"""WordPress REST API & ZHAR WP Plugin connector (P0)."""
from __future__ import annotations

from typing import Any
import httpx

from app.connectors.base import BaseCMSConnector, ConnectorResult
from app.core.config import get_settings


class WordPressConnector(BaseCMSConnector):
    provider = "wordpress"
    display_name = "WordPress"
    priority = "P0"
    integration_approach = "REST API / custom plugin"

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
        if not self.endpoint_url:
            return ConnectorResult(False, "WordPress site URL is required", error="MISSING_ENDPOINT")
        username = self.credentials.get("username", "")
        app_password = self.credentials.get("application_password", "") or self.credentials.get("api_key", "")
        if self.mode == "live" and get_settings().ALLOW_LIVE_CONNECTOR_HTTP:
            try:
                url = f"{self.endpoint_url}/wp-json/wp/v2/users/me"
                auth = (username, app_password) if username and app_password else None
                with httpx.Client(timeout=8.0) as client:
                    resp = client.get(url, auth=auth)
                if resp.status_code == 200:
                    data = resp.json()
                    return ConnectorResult(
                        True,
                        "Connected to WordPress REST API",
                        data={"site_user": data.get("name", "WordPress User")},
                        verification="wp-rest-api:200",
                    )
                return ConnectorResult(False, f"WordPress returned HTTP {resp.status_code}", error=f"HTTP_{resp.status_code}")
            except httpx.HTTPError as exc:
                return ConnectorResult(False, f"WordPress connection error: {exc}", error="NETWORK_ERROR")
        # Sandbox mode validates credential shape without risking outbound calls
        if not (username or app_password or self.credentials.get("plugin_token")):
            return ConnectorResult(
                False,
                "Provide WordPress username + application password (or ZHAR plugin token).",
                error="MISSING_CREDENTIALS",
            )
        return ConnectorResult(
            True,
            "Validated WordPress connector credentials (sandbox mode)",
            data={"wp_version": "6.7", "plugin": "ZHAR SEO Bridge v1.2"},
            verification="wordpress:sandbox_verified",
        )

    def _dispatch_publish(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        if self.mode == "live" and get_settings().ALLOW_LIVE_CONNECTOR_HTTP:
            try:
                endpoint = f"{self.endpoint_url}/wp-json/zhar-seo/v1/{entity_type}/{entity_id or 'global'}"
                headers = {"X-ZHAR-Plugin-Token": str(self.credentials.get("plugin_token", ""))}
                username = self.credentials.get("username", "")
                app_password = self.credentials.get("application_password", "")
                auth = (username, app_password) if username and app_password else None
                with httpx.Client(timeout=10.0) as client:
                    resp = client.post(endpoint, json=payload, headers=headers, auth=auth)
                if resp.status_code in (200, 201):
                    return ConnectorResult(
                        True,
                        f"Published {entity_type} via WordPress ZHAR Bridge",
                        data=resp.json() if resp.content else {},
                        verification=f"wordpress:live:{resp.status_code}",
                    )
                return ConnectorResult(
                    False,
                    f"WordPress publish failed with HTTP {resp.status_code}",
                    error=f"HTTP_{resp.status_code}",
                )
            except httpx.HTTPError as exc:
                return ConnectorResult(False, f"WordPress publish error: {exc}", error="NETWORK_ERROR")

        return ConnectorResult(
            True,
            f"Published {entity_type} to WordPress REST bridge (sandbox)",
            data={"entity_id": entity_id, "endpoint": f"{self.endpoint_url}/wp-json/zhar-seo/v1/{entity_type}"},
            verification=f"wordpress:sandbox:{entity_type}",
        )
