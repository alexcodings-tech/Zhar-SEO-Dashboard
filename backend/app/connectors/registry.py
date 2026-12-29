"""Connector factory and catalog registry."""
from __future__ import annotations

from typing import Any

from app.connectors.base import ALL_CAPABILITIES, BaseCMSConnector
from app.connectors.custom_api import CustomAPIConnector
from app.connectors.shopify import LaravelConnector, NextJSConnector, ShopifyConnector
from app.connectors.wordpress import WordPressConnector

CONNECTOR_CLASSES: dict[str, type[BaseCMSConnector]] = {
    "wordpress": WordPressConnector,
    "custom_api": CustomAPIConnector,
    "shopify": ShopifyConnector,
    "nextjs": NextJSConnector,
    "laravel": LaravelConnector,
}


def get_connector(
    provider: str,
    endpoint_url: str = "",
    credentials: dict[str, Any] | None = None,
    mode: str = "sandbox",
) -> BaseCMSConnector:
    cls = CONNECTOR_CLASSES.get(provider, CustomAPIConnector)
    return cls(endpoint_url=endpoint_url, credentials=credentials or {}, mode=mode)


def list_connector_catalog() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for key, cls in CONNECTOR_CLASSES.items():
        instance = cls(endpoint_url="", credentials={})
        items.append(
            {
                "provider": key,
                "display_name": cls.display_name,
                "priority": cls.priority,
                "integration_approach": cls.integration_approach,
                "capabilities": instance.capabilities(),
            }
        )
    return items


def get_capability_labels() -> list[dict[str, str]]:
    return ALL_CAPABILITIES
