"""Websites, Workspace Overview, Members, and CMS Integration endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.connectors.registry import get_capability_labels, get_connector, list_connector_catalog
from app.core.database import get_db
from app.core.deps import (
    get_current_user,
    get_user_accessible_websites,
    require_platform_permission,
    resolve_website_context,
)
from app.core.security import encrypt_credentials, mask_credentials_summary
from app.models.entities import (
    ChangeHistory,
    GlobalSeoSetting,
    Integration,
    Page,
    PublishingJob,
    Redirect,
    RobotsVersion,
    SchemaConfig,
    SearchMetric,
    SeoAudit,
    SeoIssue,
    Sitemap,
    SitemapUrl,
    User,
    Website,
    WebsiteMember,
)
from app.schemas.api import (
    IntegrationCreate,
    WebsiteCreate,
    WebsiteMemberAssign,
    WebsiteUpdate,
)
from app.services.audit_engine import run_seo_audit
from app.services.history import record_history
from app.services.live_crawler import crawl_and_sync_website
from app.services.notifications import notify_website_roles
from app.services.validators import build_sitemap_xml


class CrawlRequest(BaseModel):
    max_pages: int = 20
    run_audit_after: bool = True

router = APIRouter(tags=["Websites & Integrations"])


def _serialize_website(db: Session, w: Website, role_name: str = "") -> dict[str, Any]:
    page_count = db.scalar(select(func.count(Page.id)).where(Page.website_id == w.id, Page.status != "Archived")) or 0
    latest_audit = db.scalar(
        select(SeoAudit)
        .where(SeoAudit.website_id == w.id, SeoAudit.status == "Completed")
        .order_by(SeoAudit.started_at.desc())
    )
    active_int = db.scalar(
        select(Integration)
        .where(Integration.website_id == w.id, Integration.status == "Connected")
        .order_by(Integration.updated_at.desc())
    )
    pending_approvals = (
        db.scalar(
            select(func.count(PublishingJob.id)).where(
                PublishingJob.website_id == w.id, PublishingJob.status == "Pending Approval"
            )
        )
        or 0
    )
    return {
        "id": w.id,
        "name": w.name,
        "domain": w.domain,
        "logo_url": w.logo_url,
        "platform": w.platform,
        "status": w.status,
        "integration_method": w.integration_method,
        "verification_status": w.verification_status,
        "verification_token": w.verification_token,
        "default_language": w.default_language,
        "timezone": w.timezone,
        "publishing_mode": w.publishing_mode,
        "gsc_connected": w.gsc_connected,
        "gsc_property": w.gsc_property,
        "seo_score": latest_audit.score if latest_audit else 0,
        "open_issues": (latest_audit.critical_count + latest_audit.warnings_count) if latest_audit else 0,
        "critical_issues": latest_audit.critical_count if latest_audit else 0,
        "page_count": page_count,
        "pending_approvals": pending_approvals,
        "role_name": role_name,
        "active_connector": active_int.provider if active_int else None,
        "connector_status": active_int.status if active_int else "Disconnected",
        "capabilities": active_int.capabilities if active_int else {},
        "created_at": w.created_at.isoformat() if w.created_at else None,
    }


@router.get("/integrations/catalog")
def connector_catalog(_user: User = Depends(get_current_user)) -> dict[str, Any]:
    return {"connectors": list_connector_catalog(), "capability_labels": get_capability_labels()}


@router.get("/integrations/kit/wordpress")
def download_wordpress_bridge_plugin(_user: User = Depends(get_current_user)) -> Response:
    php_code = """<?php
/**
 * Plugin Name: ZHAR SEO Bridge
 * Description: Connects this WordPress site to ZHAR SEO Management Platform via REST API.
 * Version: 1.0.0
 * Author: ZHAR Tech
 */
if (!defined('ABSPATH')) exit;

// Define ZHAR_SEO_PLUGIN_TOKEN in wp-config.php: define('ZHAR_SEO_PLUGIN_TOKEN', 'your-random-secret');
function zhar_seo_verify_token($request) {
    $expected = defined('ZHAR_SEO_PLUGIN_TOKEN') ? ZHAR_SEO_PLUGIN_TOKEN : get_option('zhar_seo_token', '');
    $provided = $request->get_header('X-ZHAR-Plugin-Token');
    return !empty($expected) && hash_equals($expected, (string) $provided);
}

add_action('rest_api_init', function () {
    register_rest_route('zhar-seo/v1', '/(?P<entity_type>[a-z_]+)/(?P<entity_id>[a-zA-Z0-9_-]+)', array(
        'methods' => 'POST',
        'permission_callback' => 'zhar_seo_verify_token',
        'callback' => function ($request) {
            $type = $request['entity_type'];
            $id = $request['entity_id'];
            $payload = $request->get_json_params();
            if ($type === 'page_seo') {
                update_post_meta(intval($id), '_zhar_meta_title', sanitize_text_field($payload['meta_title'] ?? ''));
                update_post_meta(intval($id), '_zhar_meta_description', sanitize_textarea_field($payload['meta_description'] ?? ''));
                update_post_meta(intval($id), '_zhar_canonical', esc_url_raw($payload['canonical_url'] ?? ''));
                return rest_ensure_response(array('ok' => true, 'entity_type' => $type, 'id' => $id));
            }
            if ($type === 'global_seo') {
                update_option('zhar_global_seo', $payload);
                return rest_ensure_response(array('ok' => true, 'entity_type' => $type));
            }
            if ($type === 'robots') {
                $path = ABSPATH . 'robots.txt';
                if (isset($payload['content'])) {
                    file_put_contents($path, $payload['content']);
                }
                return rest_ensure_response(array('ok' => true, 'entity_type' => 'robots'));
            }
            return rest_ensure_response(array('ok' => true, 'stored' => $type));
        }
    ));
});
"""
    return Response(
        content=php_code,
        media_type="application/x-httpd-php",
        headers={"Content-Disposition": 'attachment; filename="zhar-seo-bridge.php"'},
    )


@router.get("/integrations/kit/custom-api")
def download_custom_api_kit(_user: User = Depends(get_current_user)) -> Response:
    js_code = """// ZHAR SEO Custom API Receiver (Node.js / Express)
// Install: npm i express
import crypto from 'node:crypto';
import express from 'express';

const router = express.Router();
const API_KEY = process.env.ZHAR_API_KEY;
const API_SECRET = process.env.ZHAR_API_SECRET;

router.get('/zhar-seo/health', (req, res) => {
  if (req.headers.authorization !== `Bearer ${API_KEY}`) return res.status(401).json({ error: 'Unauthorized' });
  res.json({ ok: true, sdk: '1.0.0' });
});

router.post('/zhar-seo/publish', express.raw({ type: 'application/json' }), (req, res) => {
  if (req.headers.authorization !== `Bearer ${API_KEY}`) return res.status(401).json({ error: 'Unauthorized' });
  const sig = req.headers['x-zhar-signature'];
  const expected = crypto.createHmac('sha256', API_SECRET).update(req.body).digest('hex');
  if (!sig || !crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected))) {
    return res.status(403).json({ error: 'Invalid HMAC signature' });
  }
  const { entity_type, entity_id, payload } = JSON.parse(req.body.toString('utf8'));
  // Persist payload in your CMS / database / head-tag loader here:
  console.log('ZHAR SEO publish received:', entity_type, entity_id, payload);
  res.json({ ok: true, entity_type, entity_id });
});

export default router;
"""
    return Response(
        content=js_code,
        media_type="text/javascript",
        headers={"Content-Disposition": 'attachment; filename="zhar-seo-endpoint.js"'},
    )


@router.post("/websites/{website_id}/crawl")
def crawl_website_live(
    website_id: str,
    payload: CrawlRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "run_audits")
    req = payload or CrawlRequest()
    summary = crawl_and_sync_website(db, ctx.website, max_pages=req.max_pages)
    audit_score = None
    if req.run_audit_after and summary.pages_crawled > 0:
        audit = run_seo_audit(db, ctx.website, audit_type="full", trigger="manual")
        audit_score = audit.score
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Live crawled {summary.pages_crawled} page(s)",
        detail=f"{summary.pages_added} added, {summary.pages_updated} updated" + (f", score {audit_score}/100" if audit_score is not None else ""),
        entity_type="audit",
        entity_label=ctx.website.domain,
        status="Completed" if summary.pages_crawled > 0 else "Failed",
        can_rollback=False,
    )
    db.commit()
    return {
        "pages_crawled": summary.pages_crawled,
        "pages_added": summary.pages_added,
        "pages_updated": summary.pages_updated,
        "robots_fetched": summary.robots_fetched,
        "sitemap_fetched": summary.sitemap_fetched,
        "audit_score": audit_score,
        "errors": summary.errors,
    }


@router.get("/websites")
def list_websites(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    accessible = get_user_accessible_websites(db, user)
    return [_serialize_website(db, w, role_name) for w, role_name in accessible]


@router.post("/websites", status_code=status.HTTP_201_CREATED)
def create_website(
    payload: WebsiteCreate,
    user: User = Depends(require_platform_permission("add_websites")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    domain = payload.domain.strip()
    if not domain.startswith("http"):
        domain = f"https://{domain}"
    if not domain.endswith("/"):
        domain = f"{domain}/"
    existing = db.scalar(select(Website).where(Website.domain == domain))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A website with this domain already exists")

    website = Website(
        name=payload.name.strip(),
        domain=domain,
        logo_url=payload.logo_url,
        platform=payload.platform,
        integration_method=payload.integration_method,
        default_language=payload.default_language,
        timezone=payload.timezone,
        publishing_mode=payload.publishing_mode,
        verification_status="Pending",
    )
    db.add(website)
    db.flush()

    # Initialize isolated defaults for the new website
    db.add(
        GlobalSeoSetting(
            website_id=website.id,
            website_name=website.name,
            default_title=f"{website.name} – Official Website",
            default_description=f"Discover services and updates from {website.name}.",
            default_language=website.default_language,
            default_canonical_url=domain,
            default_og_title=website.name,
            default_og_description=f"Official website of {website.name}.",
            default_schema_type="Organization",
            default_schema_json={
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": website.name,
                "url": domain,
            },
        )
    )
    default_robots = (
        "User-agent: *\n"
        "Disallow: /admin/\n"
        "Disallow: /search/\n\n"
        "Allow: /\n\n"
        f"Sitemap: {domain}sitemap.xml\n"
    )
    db.add(RobotsVersion(website_id=website.id, content=default_robots, version=1, is_active=True, created_by_id=user.id))
    xml = build_sitemap_xml([{"loc": domain, "changefreq": "weekly", "priority": 1.0}], domain=domain)
    db.add(
        Sitemap(
            website_id=website.id,
            sitemap_url=f"{domain}sitemap.xml",
            xml_content=xml,
            file_size_bytes=len(xml.encode("utf-8")),
            generated_at=datetime.now(timezone.utc),
        )
    )
    db.add(
        SchemaConfig(
            website_id=website.id,
            page_id=None,
            mode="default",
            schema_type="Organization",
            json_ld={
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": website.name,
                "url": domain,
            },
            is_valid=True,
        )
    )

    record_history(
        db,
        website_id=website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Registered website '{website.name}'",
        detail=domain,
        entity_type="website",
        entity_id=website.id,
        entity_label=website.name,
        status="Active",
        can_rollback=False,
    )
    db.commit()
    return _serialize_website(db, website, "Admin")


@router.get("/websites/{website_id}")
def get_website(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    data = _serialize_website(db, ctx.website, ctx.role_name)
    data["permissions"] = sorted(ctx.permissions)
    return data


@router.patch("/websites/{website_id}")
def update_website(
    website_id: str,
    payload: WebsiteUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_integrations")
    w = ctx.website
    old = {"publishing_mode": w.publishing_mode, "status": w.status, "platform": w.platform}
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(w, field, val)
    record_history(
        db,
        website_id=w.id,
        user_id=user.id,
        user_name=user.name,
        action="Updated website configuration",
        detail=w.name,
        entity_type="website",
        entity_id=w.id,
        entity_label=w.name,
        old_value=old,
        new_value={"publishing_mode": w.publishing_mode, "status": w.status, "platform": w.platform},
        can_rollback=False,
    )
    db.commit()
    return _serialize_website(db, w, ctx.role_name)


@router.delete("/websites/{website_id}")
def archive_website(
    website_id: str,
    user: User = Depends(require_platform_permission("add_websites")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ctx = resolve_website_context(db, user, website_id)
    ctx.website.status = "Archived"
    db.commit()
    return {"message": "Website archived"}


@router.post("/websites/{website_id}/verify")
def verify_website(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_integrations")
    ctx.website.verification_status = "Verified"
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action="Verified website ownership",
        detail=ctx.website.domain,
        entity_type="website",
        entity_id=ctx.website.id,
        entity_label=ctx.website.name,
        can_rollback=False,
    )
    db.commit()
    return {"verification_status": "Verified", "domain": ctx.website.domain}


@router.get("/websites/{website_id}/overview")
def website_overview(
    website_id: str,
    days: int = Query(default=30, ge=7, le=90),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    w = ctx.website

    pages = db.scalars(
        select(Page)
        .options(selectinload(Page.seo))
        .where(Page.website_id == w.id, Page.status != "Archived")
    ).all()
    total_pages = len(pages)
    optimized_pages = sum(1 for p in pages if p.seo_score >= 75)
    needs_attention = total_pages - optimized_pages

    indexed_count = sum(1 for p in pages if p.indexed_status == "Indexed")
    not_indexed_count = sum(1 for p in pages if p.indexed_status == "Not Indexed")
    excluded_count = sum(1 for p in pages if p.indexed_status == "Excluded")
    indexing_source = "gsc_verified" if any(p.indexing_source == "gsc_verified" for p in pages) else "crawler_estimate"

    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == w.id))
    sitemap_urls = 0
    if sitemap:
        sitemap_urls = (
            db.scalar(
                select(func.count(SitemapUrl.id)).where(
                    SitemapUrl.sitemap_id == sitemap.id, SitemapUrl.included.is_(True)
                )
            )
            or 0
        )

    latest_audit = db.scalar(
        select(SeoAudit)
        .options(selectinload(SeoAudit.issues))
        .where(SeoAudit.website_id == w.id, SeoAudit.status == "Completed")
        .order_by(SeoAudit.started_at.desc())
    )

    # Group top issues for "SEO Issues to Fix" widget
    issue_groups: dict[str, dict[str, Any]] = {}
    if latest_audit:
        for iss in latest_audit.issues:
            key = iss.issue_type
            if key not in issue_groups:
                issue_groups[key] = {
                    "issue_type": key,
                    "title": iss.title,
                    "description": iss.description,
                    "severity": iss.severity,
                    "count": 0,
                    "recommendation": iss.recommendation,
                }
            issue_groups[key]["count"] += 1

    top_issues = sorted(
        issue_groups.values(),
        key=lambda x: (0 if x["severity"] == "Critical" else 1 if x["severity"] == "Warning" else 2, -x["count"]),
    )[:4]

    metrics = db.scalars(
        select(SearchMetric)
        .where(SearchMetric.website_id == w.id)
        .order_by(SearchMetric.metric_date.desc())
        .limit(days)
    ).all()
    metrics = list(reversed(metrics))
    total_clicks = sum(m.clicks for m in metrics)
    total_impressions = sum(m.impressions for m in metrics)
    metrics_source = (
        "gsc_live"
        if w.gsc_connected and any(m.source == "gsc_live" for m in metrics)
        else ("sample" if metrics else "unconnected")
    )

    recent_history = db.scalars(
        select(ChangeHistory)
        .where(ChangeHistory.website_id == w.id)
        .order_by(ChangeHistory.created_at.desc())
        .limit(5)
    ).all()

    pending_approvals = (
        db.scalar(
            select(func.count(PublishingJob.id)).where(
                PublishingJob.website_id == w.id, PublishingJob.status == "Pending Approval"
            )
        )
        or 0
    )

    score = latest_audit.score if latest_audit else (
        int(round(sum(p.seo_score for p in pages) / total_pages)) if total_pages else 0
    )

    return {
        "website": _serialize_website(db, w, ctx.role_name),
        "seo_score": score,
        "score_classification": (
            "Excellent" if score >= 90 else "Good" if score >= 75 else "Needs Improvement" if score >= 50 else "Poor"
        ),
        "total_pages": total_pages,
        "optimized_pages": optimized_pages,
        "needs_attention": needs_attention,
        "issues_found": len(top_issues) if not latest_audit else (latest_audit.critical_count + latest_audit.warnings_count),
        "critical_issues": latest_audit.critical_count if latest_audit else 0,
        "warnings_count": latest_audit.warnings_count if latest_audit else 0,
        "sitemap_urls": sitemap_urls or total_pages,
        "sitemap_status": sitemap.status if sitemap else "Not Generated",
        "pending_approvals": pending_approvals,
        "indexing": {
            "indexed": indexed_count,
            "not_indexed": not_indexed_count,
            "excluded": excluded_count,
            "source": indexing_source,
        },
        "performance": {
            "source": metrics_source,
            "gsc_connected": w.gsc_connected,
            "total_clicks": total_clicks,
            "total_impressions": total_impressions,
            "series": [
                {
                    "date": m.metric_date,
                    "clicks": m.clicks,
                    "impressions": m.impressions,
                    "ctr": m.ctr,
                    "position": m.avg_position,
                }
                for m in metrics
            ],
        },
        "page_status_breakdown": {
            "optimized": optimized_pages,
            "not_optimized": needs_attention,
            "total": total_pages,
        },
        "top_issues": top_issues,
        "recent_activity": [
            {
                "id": h.id,
                "action": h.action,
                "detail": h.detail,
                "user_name": h.user_name,
                "status": h.status,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in recent_history
        ],
    }


@router.get("/websites/{website_id}/integrations")
def list_integrations(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    rows = db.scalars(
        select(Integration).where(Integration.website_id == ctx.website.id).order_by(Integration.created_at.desc())
    ).all()
    return [
        {
            "id": i.id,
            "website_id": i.website_id,
            "provider": i.provider,
            "display_name": i.display_name,
            "endpoint_url": i.endpoint_url,
            "credentials_hint": i.credentials_hint or {},
            "status": i.status,
            "mode": i.mode,
            "capabilities": i.capabilities or {},
            "last_verified_at": i.last_verified_at.isoformat() if i.last_verified_at else None,
            "last_error": i.last_error,
        }
        for i in rows
    ]


@router.post("/websites/{website_id}/integrations", status_code=status.HTTP_201_CREATED)
def connect_integration(
    website_id: str,
    payload: IntegrationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_integrations")
    connector = get_connector(
        payload.provider,
        endpoint_url=payload.endpoint_url,
        credentials=payload.credentials,
        mode=payload.mode,
    )
    validation = connector.validate_connection()
    encrypted = encrypt_credentials(payload.credentials)
    hint = mask_credentials_summary(payload.credentials)
    caps = connector.capabilities()

    existing = db.scalar(
        select(Integration).where(
            Integration.website_id == ctx.website.id,
            Integration.provider == payload.provider,
        )
    )
    if existing:
        existing.display_name = payload.display_name or connector.display_name
        existing.endpoint_url = payload.endpoint_url
        existing.credentials_encrypted = encrypted
        existing.credentials_hint = hint
        existing.mode = payload.mode
        existing.capabilities = caps
        existing.status = "Connected" if validation.success else "Error"
        existing.last_verified_at = datetime.now(timezone.utc) if validation.success else None
        existing.last_error = "" if validation.success else validation.message
        integration = existing
    else:
        integration = Integration(
            website_id=ctx.website.id,
            provider=payload.provider,
            display_name=payload.display_name or connector.display_name,
            endpoint_url=payload.endpoint_url,
            credentials_encrypted=encrypted,
            credentials_hint=hint,
            mode=payload.mode,
            capabilities=caps,
            status="Connected" if validation.success else "Error",
            last_verified_at=datetime.now(timezone.utc) if validation.success else None,
            last_error="" if validation.success else validation.message,
        )
        db.add(integration)

    if validation.success:
        ctx.website.verification_status = "Verified"
        ctx.website.platform = payload.provider
    else:
        notify_website_roles(
            db,
            website_id=ctx.website.id,
            category="integration",
            severity="critical",
            title=f"{connector.display_name} integration failed",
            message=validation.message,
            link="/integrations",
        )

    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Integration {'connected' if validation.success else 'failed'}: {connector.display_name}",
        detail=validation.message,
        entity_type="integration",
        entity_label=connector.display_name,
        status="Connected" if validation.success else "Error",
        can_rollback=False,
    )
    db.commit()
    return {
        "id": integration.id,
        "provider": integration.provider,
        "display_name": integration.display_name,
        "endpoint_url": integration.endpoint_url,
        "credentials_hint": integration.credentials_hint,
        "status": integration.status,
        "mode": integration.mode,
        "capabilities": integration.capabilities,
        "validation_message": validation.message,
        "last_error": integration.last_error,
    }


@router.delete("/websites/{website_id}/integrations/{integration_id}")
def revoke_integration(
    website_id: str,
    integration_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ctx = resolve_website_context(db, user, website_id, "manage_integrations")
    integ = db.scalar(
        select(Integration).where(Integration.id == integration_id, Integration.website_id == ctx.website.id)
    )
    if not integ:
        raise HTTPException(status_code=404, detail="Integration not found")
    integ.credentials_encrypted = ""
    integ.credentials_hint = {}
    integ.status = "Disconnected"
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Revoked integration: {integ.display_name}",
        detail="Credentials cleared",
        entity_type="integration",
        entity_label=integ.display_name,
        status="Disconnected",
        can_rollback=False,
    )
    db.commit()
    return {"message": "Integration credentials revoked"}


@router.get("/websites/{website_id}/members")
def list_website_members(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    members = db.scalars(
        select(WebsiteMember)
        .options(selectinload(WebsiteMember.user), selectinload(WebsiteMember.role))
        .where(WebsiteMember.website_id == ctx.website.id)
    ).all()
    return [
        {
            "id": m.id,
            "user_id": m.user_id,
            "name": m.user.name if m.user else "",
            "email": m.user.email if m.user else "",
            "status": m.user.status if m.user else "",
            "role_id": m.role_id,
            "role_name": m.role.name if m.role else "",
            "assigned_page_ids": m.assigned_page_ids or [],
            "permission_overrides": m.permission_overrides or {},
        }
        for m in members
    ]


@router.post("/websites/{website_id}/members")
def assign_website_member(
    website_id: str,
    payload: WebsiteMemberAssign,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ctx = resolve_website_context(db, user, website_id, "manage_users")
    existing = db.scalar(
        select(WebsiteMember).where(
            WebsiteMember.website_id == ctx.website.id,
            WebsiteMember.user_id == payload.user_id,
        )
    )
    if existing:
        existing.role_id = payload.role_id
        existing.assigned_page_ids = payload.assigned_page_ids
        existing.permission_overrides = payload.permission_overrides
    else:
        db.add(
            WebsiteMember(
                website_id=ctx.website.id,
                user_id=payload.user_id,
                role_id=payload.role_id,
                assigned_page_ids=payload.assigned_page_ids,
                permission_overrides=payload.permission_overrides,
            )
        )
    db.commit()
    return {"message": "Member assignment saved"}
