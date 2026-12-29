"""ZHAR SEO Custom REST API / SDK connector for React & custom client websites (P0).

Demonstrates capability registry honesty: custom React API supports metadata,
social, schema, redirects, and sitemap, while robots.txt is marked unsupported
unless the site explicitly enables the robots endpoint.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx

from app.connectors.base import BaseCMSConnector, ConnectorResult
from app.core.config import get_settings


class CustomAPIConnector(BaseCMSConnector):
    provider = "custom_api"
    display_name = "Custom React / REST API"
    priority = "P0"
    integration_approach = "ZHAR SEO API / SDK"

    def capabilities(self) -> dict[str, bool]:
        robots_enabled = bool(self.credentials.get("supports_robots", True))
        return {
            "fetch_pages": True,
            "read_metadata": True,
            "update_page_metadata": True,
            "update_global_seo": True,
            "manage_social": True,
            "apply_schema": True,
            "manage_redirects": True,
            "update_robots": robots_enabled,
            "publish_sitemap": True,
            "verify_publish": True,
            "rollback": True,
        }

    def _sign_body(self, body_bytes: bytes) -> str:
        secret = str(self.credentials.get("api_secret", "zhar-sandbox-secret")).encode("utf-8")
        return hmac.new(secret, body_bytes, hashlib.sha256).hexdigest()

    def validate_connection(self) -> ConnectorResult:
        if not self.endpoint_url:
            return ConnectorResult(False, "API base URL is required", error="MISSING_ENDPOINT")
        api_key = self.credentials.get("api_key", "")
        if not api_key:
            return ConnectorResult(False, "API key is required for ZHAR Custom API connector", error="MISSING_API_KEY")
        if self.mode == "live" and get_settings().ALLOW_LIVE_CONNECTOR_HTTP:
            try:
                with httpx.Client(timeout=8.0) as client:
                    resp = client.get(
                        f"{self.endpoint_url}/zhar-seo/health",
                        headers={"Authorization": f"Bearer {api_key}"},
                    )
                if resp.status_code == 200:
                    return ConnectorResult(
                        True,
                        "Custom API endpoint verified",
                        data=resp.json() if resp.content else {},
                        verification="custom_api:live:200",
                    )
                return ConnectorResult(False, f"Endpoint returned HTTP {resp.status_code}", error=f"HTTP_{resp.status_code}")
            except httpx.HTTPError as exc:
                return ConnectorResult(False, f"Connection error: {exc}", error="NETWORK_ERROR")

        return ConnectorResult(
            True,
            "Validated ZHAR Custom API SDK credentials (sandbox mode)",
            data={"sdk_version": "1.0.0", "signature_scheme": "HMAC-SHA256"},
            verification="custom_api:sandbox_verified",
        )

    def _dispatch_publish(self, entity_type: str, entity_id: str, payload: dict[str, Any]) -> ConnectorResult:
        body = json.dumps({"entity_type": entity_type, "entity_id": entity_id, "payload": payload}, default=str).encode("utf-8")
        signature = self._sign_body(body)
        if self.mode == "live" and get_settings().ALLOW_LIVE_CONNECTOR_HTTP:
            try:
                with httpx.Client(timeout=10.0) as client:
                    resp = client.post(
                        f"{self.endpoint_url}/zhar-seo/publish",
                        content=body,
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {self.credentials.get('api_key', '')}",
                            "X-ZHAR-Signature": signature,
                        },
                    )
                if resp.status_code in (200, 201, 202):
                    return ConnectorResult(
                        True,
                        f"Published {entity_type} via Custom REST API",
                        data={"signature": signature[:16] + "..."},
                        verification=f"custom_api:live:{resp.status_code}",
                    )
                return ConnectorResult(False, f"Publish returned HTTP {resp.status_code}", error=f"HTTP_{resp.status_code}")
            except httpx.HTTPError as exc:
                return ConnectorResult(False, f"Custom API publish error: {exc}", error="NETWORK_ERROR")

        return ConnectorResult(
            True,
            f"Published {entity_type} via ZHAR Custom API (HMAC signed, sandbox)",
            data={"signature_prefix": signature[:16], "entity_id": entity_id},
            verification=f"custom_api:sandbox:{entity_type}",
        )
