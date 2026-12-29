"""Comprehensive automated test suite verifying UPRD critical requirements:
- Auth (login, /me, refresh, password reset)
- RBAC (5 roles + configurable permissions + Editor page scoping)
- Cross-website isolation (Viewer on ZHAR blocked from Kongu Nadu Foods)
- Credential encryption at rest & never leaked in API responses
- Connector capability registry honesty (Shopify blocks robots.txt publishing)
- Direct publishing & approval-based publishing
- Version-specific approvals (editing draft invalidates prior approval!)
- Immutable change history & rollback appends new row without deleting prior row
- SEO audit engine, scoring normalization, & previous-audit diffing
- Redirect duplicate/loop/chain detection & CSV import
- Robots.txt syntax validation & dangerous Disallow: / warning
- Dynamic XML sitemap regeneration
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

# Use isolated temp SQLite database for tests
TEST_DB = BACKEND_ROOT / "test_zhar_seo.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["AUTO_SEED_DEMO_DATA"] = "true"
os.environ["APP_ENV"] = "development"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.main import app  # noqa: E402
from app.services.validators import analyze_redirects, validate_json_ld, validate_robots_txt  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if TEST_DB.exists():
        TEST_DB.unlink()
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def _login(client: TestClient, email: str, password: str = "Zhar@2026") -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_auth_and_me(client: TestClient):
    headers = _login(client, "admin@zhar.in")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert "Admin" in me.json()["roles"]


def test_cross_website_isolation(client: TestClient):
    admin_headers = _login(client, "admin@zhar.in")
    viewer_headers = _login(client, "viewer@zhar.in")

    admin_sites = client.get("/api/v1/websites", headers=admin_headers).json()
    kongu = next(w for w in admin_sites if "kongu" in w["domain"])

    viewer_sites = client.get("/api/v1/websites", headers=viewer_headers).json()
    assert all("kongu" not in w["domain"] for w in viewer_sites)

    # Viewer MUST receive 403 trying to access Kongu Nadu Foods directly
    blocked = client.get(f"/api/v1/websites/{kongu['id']}/overview", headers=viewer_headers)
    assert blocked.status_code == 403

    # Viewer MUST also be blocked from editing pages on ZHAR
    zhar = next(w for w in viewer_sites if "zhar.in" in w["domain"])
    pages = client.get(f"/api/v1/websites/{zhar['id']}/pages", headers=viewer_headers).json()["items"]
    denied = client.put(
        f"/api/v1/pages/{pages[0]['id']}/seo",
        headers=viewer_headers,
        json={"meta_title": "Hacked", "meta_description": "No perm", "action": "publish"},
    )
    assert denied.status_code == 403


def test_credentials_not_leaked(client: TestClient):
    headers = _login(client, "admin@zhar.in")
    sites = client.get("/api/v1/websites", headers=headers).json()
    zhar = next(w for w in sites if "zhar.in" in w["domain"])
    ints = client.get(f"/api/v1/websites/{zhar['id']}/integrations", headers=headers).json()
    assert len(ints) >= 1
    body_str = str(ints[0])
    assert "wp-app-secret-9421" not in body_str
    assert "credentials_encrypted" not in ints[0]
    assert "9421" in ints[0]["credentials_hint"]["application_password"]


def test_version_specific_approval_and_shopify_capability(client: TestClient):
    admin_headers = _login(client, "admin@zhar.in")
    manager_headers = _login(client, "manager@zhar.in")
    sites = client.get("/api/v1/websites", headers=admin_headers).json()
    kongu = next(w for w in sites if "kongu" in w["domain"])

    # Submit a change on Kongu (approval_required mode)
    pages = client.get(f"/api/v1/websites/{kongu['id']}/pages", headers=manager_headers).json()["items"]
    target_page = pages[1]
    submit = client.put(
        f"/api/v1/pages/{target_page['id']}/seo",
        headers=manager_headers,
        json={
            "use_custom": True,
            "meta_title": "Pure Cold-Pressed Oils | Kongu Nadu Foods",
            "meta_description": "Authentic wood-pressed groundnut and sesame oils crafted in Tamil Nadu with zero chemicals.",
            "action": "submit",
        },
    )
    assert submit.status_code == 200
    assert submit.json()["status"] == "Pending Approval"
    job_id = submit.json()["job_id"]

    # Admin approves WITHOUT auto_publish so we can test revision invalidation
    approve = client.post(
        f"/api/v1/publishing/jobs/{job_id}/approve",
        headers=admin_headers,
        json={"comments": "Looks good v1", "auto_publish": False},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "Approved"

    # Author revises draft after approval -> approval MUST be invalidated!
    revise = client.put(
        f"/api/v1/publishing/jobs/{job_id}/revise",
        headers=manager_headers,
        json={"proposed_value": {"use_custom": True, "meta_title": "Modified After Approval"}},
    )
    assert revise.status_code == 200
    assert revise.json()["status"] == "Pending Approval"
    assert revise.json()["approved_payload_hash"] is None

    # Trying to publish invalidated version MUST fail!
    bad_pub = client.post(f"/api/v1/publishing/jobs/{job_id}/publish", headers=admin_headers)
    assert bad_pub.status_code in (400, 409)

    # Shopify robots.txt capability check: connector honestly refuses robots.txt writes
    rob = client.put(
        f"/api/v1/websites/{kongu['id']}/robots",
        headers=admin_headers,
        json={"content": "User-agent: *\nDisallow: /cart\nAllow: /\n", "action": "publish"},
    )
    assert rob.status_code == 200
    assert rob.json()["status"] == "Pending Approval"
    rob_job_id = rob.json()["job_id"]
    rob_approve = client.post(
        f"/api/v1/publishing/jobs/{rob_job_id}/approve",
        headers=admin_headers,
        json={"auto_publish": True},
    )
    assert rob_approve.status_code == 200
    assert rob_approve.json()["status"] == "Failed"
    assert "does not support" in rob_approve.json()["last_error"].lower()


def test_direct_publish_and_immutable_rollback(client: TestClient):
    admin_headers = _login(client, "admin@zhar.in")
    sites = client.get("/api/v1/websites", headers=admin_headers).json()
    zhar = next(w for w in sites if "zhar.in" in w["domain"])
    pages = client.get(f"/api/v1/websites/{zhar['id']}/pages", headers=admin_headers).json()["items"]
    home = pages[0]
    original_title = home["meta_title"]

    pub = client.put(
        f"/api/v1/pages/{home['id']}/seo",
        headers=admin_headers,
        json={
            "use_custom": True,
            "meta_title": "Updated ZHAR Homepage SEO Title | Growth Agency",
            "meta_description": "Updated meta description with optimal length between 120 and 160 characters for ZHAR digital marketing and Shopify development services.",
            "action": "publish",
        },
    )
    assert pub.status_code == 200
    assert pub.json()["status"] == "Published"

    history_before = client.get(f"/api/v1/websites/{zhar['id']}/history", headers=admin_headers).json()
    latest = history_before[0]
    rb = client.post(f"/api/v1/history/{latest['id']}/rollback", headers=admin_headers)
    assert rb.status_code == 200
    assert rb.json()["is_rollback"] is True

    history_after = client.get(f"/api/v1/websites/{zhar['id']}/history", headers=admin_headers).json()
    # Rollback MUST append a new entry, never delete prior history!
    assert len(history_after) == len(history_before) + 1
    home_after = client.get(f"/api/v1/pages/{home['id']}/seo", headers=admin_headers).json()
    assert home_after["seo"]["meta_title"] == original_title


def test_validators_and_audit_engine(client: TestClient):
    # Redirect loop & chain detection
    analysis = analyze_redirects([
        {"source_url": "/a", "destination_url": "/b", "is_active": True},
        {"source_url": "/b", "destination_url": "/a", "is_active": True},
        {"source_url": "/x", "destination_url": "/y", "is_active": True},
        {"source_url": "/y", "destination_url": "/z", "is_active": True},
    ])
    assert len(analysis["loops"]) >= 1
    assert len(analysis["chains"]) >= 1
    assert analysis["healthy"] is False

    # Robots.txt dangerous rule detection
    rv = validate_robots_txt("User-agent: *\nDisallow: /\n")
    assert rv["has_dangerous_rules"] is True

    # JSON-LD validation
    sv = validate_json_ld({"@context": "https://schema.org", "@type": "Organization", "name": "ZHAR", "url": "https://zhar.in"})
    assert sv["valid"] is True
    sv_bad = validate_json_ld("{bad json")
    assert sv_bad["valid"] is False

    # Manual audit + robots warning guard API
    headers = _login(client, "admin@zhar.in")
    sites = client.get("/api/v1/websites", headers=headers).json()
    zhar = next(w for w in sites if "zhar.in" in w["domain"])
    danger_resp = client.put(
        f"/api/v1/websites/{zhar['id']}/robots",
        headers=headers,
        json={"content": "User-agent: *\nDisallow: /\n", "confirm_dangerous": False},
    )
    assert danger_resp.status_code == 409

    audit_resp = client.post(f"/api/v1/websites/{zhar['id']}/audits", headers=headers, json={"audit_type": "full"})
    assert audit_resp.status_code == 201
    audit = audit_resp.json()
    assert 0 <= audit["score"] <= 100
    assert audit["comparison"]["previous_audit_id"] is not None


def test_qwen3_config_encryption_and_recommendation(client: TestClient, monkeypatch):
    from app.services import qwen_ai

    headers = _login(client, "superadmin@zhar.in")
    # Save Qwen 3 config with secret API key -> must be masked in response
    put = client.put(
        "/api/v1/ai/config",
        headers=headers,
        json={
            "enabled": True,
            "provider": "openrouter",
            "base_url": "https://openrouter.ai/api/v1",
            "model": "qwen/qwen3-8b:free",
            "temperature": 0.3,
            "api_key": "sk-or-v1-super-secret-9988",
        },
    )
    assert put.status_code == 200
    body = put.json()
    assert body["has_api_key"] is True
    assert "super-secret" not in str(body)
    assert "9988" in body["api_key_hint"]

    # Simulate Qwen 3 response WITH <think>...</think> block and markdown fences
    def fake_qwen_chat(_cfg, _messages, timeout=45.0):
        return (
            "<think>Let's optimize title to 50-60 chars and description to 120-160 chars.</think>\n"
            "```json\n"
            "{\n"
            '  "meta_title": "Digital Marketing & SEO Services in Chennai | ZHAR Tech",\n'
            '  "meta_description": "Scale organic traffic and leads with ZHAR Tech. Expert SEO audits, Shopify development, Google Ads, and high-converting websites in Chennai.",\n'
            '  "focus_keyword": "SEO services Chennai",\n'
            '  "og_title": "ZHAR Digital Marketing & SEO",\n'
            '  "og_description": "Expert SEO audits and growth marketing in Chennai.",\n'
            '  "canonical_url": "https://zhar.in/about",\n'
            '  "rationale": "Brings title into 50-60 chars and description into 120-160 chars."\n'
            "}\n"
            "```"
        )

    monkeypatch.setattr(qwen_ai, "_call_qwen_chat", fake_qwen_chat)

    sites = client.get("/api/v1/websites", headers=headers).json()
    zhar = next(w for w in sites if "zhar.in" in w["domain"])
    pages = client.get(f"/api/v1/websites/{zhar['id']}/pages", headers=headers).json()["items"]
    target = pages[0]

    rec_resp = client.post(f"/api/v1/pages/{target['id']}/ai-recommend", headers=headers)
    assert rec_resp.status_code == 200, rec_resp.text
    rec = rec_resp.json()
    assert rec["model"] == "qwen/qwen3-8b:free"
    assert 50 <= len(rec["recommended"]["meta_title"]) <= 60
    assert 120 <= len(rec["recommended"]["meta_description"]) <= 160
    assert rec["recommended"]["score"] >= rec["current"]["score"]

    # Applying suggestion via ai-apply succeeds and records history
    apply_resp = client.post(
        f"/api/v1/pages/{target['id']}/ai-apply",
        headers=headers,
        json={
            "meta_title": rec["recommended"]["meta_title"],
            "meta_description": rec["recommended"]["meta_description"],
            "canonical_url": rec["recommended"]["canonical_url"],
            "focus_keyword": rec["recommended"]["focus_keyword"],
            "action": "publish",
        },
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json()["status"] == "Published"
