"""Technical SEO endpoints: Redirects (CRUD, CSV import/export, loop/chain), Robots.txt, and Dynamic XML Sitemap."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, resolve_website_context
from app.models.entities import (
    Page,
    PageSeo,
    Redirect,
    RobotsVersion,
    Sitemap,
    SitemapUrl,
    User,
)
from app.schemas.api import (
    RedirectBulkDelete,
    RedirectCreate,
    RedirectImportPayload,
    RedirectUpdate,
    RobotsUpdate,
    SitemapSettingsUpdate,
    SitemapUrlToggle,
)
from app.services.history import record_history
from app.services.publishing import submit_change_job
from app.services.validators import (
    analyze_redirects,
    build_sitemap_xml,
    normalize_redirect_path,
    parse_redirects_csv,
    validate_robots_txt,
)

router = APIRouter(tags=["Technical SEO"])


def _regenerate_sitemap(db: Session, website_id: str, domain: str) -> Sitemap:
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == website_id))
    if not sitemap:
        sitemap = Sitemap(website_id=website_id, sitemap_url=f"{domain.rstrip('/')}/sitemap.xml")
        db.add(sitemap)
        db.flush()

    pages = db.scalars(
        select(Page).options(selectinload(Page.seo)).where(Page.website_id == website_id, Page.status != "Archived")
    ).all()
    existing_map = {
        su.page_id: su
        for su in db.scalars(select(SitemapUrl).where(SitemapUrl.sitemap_id == sitemap.id)).all()
    }
    entries: list[dict[str, Any]] = []
    for p in pages:
        su = existing_map.get(p.id)
        is_indexable = p.seo.robots_index if p.seo else True
        if not su:
            su = SitemapUrl(
                sitemap_id=sitemap.id,
                page_id=p.id,
                included=is_indexable,
                changefreq="weekly",
                priority=1.0 if p.slug == "/" else 0.8,
                lastmod=p.updated_at or datetime.now(timezone.utc),
            )
            db.add(su)
        include = su.included
        if sitemap.include_only_indexable and not sitemap.include_noindex and not is_indexable:
            include = False
        if sitemap.include_noindex and not is_indexable:
            include = su.included
        if include:
            entries.append(
                {
                    "loc": p.url,
                    "lastmod": (su.lastmod or p.updated_at or datetime.now(timezone.utc)).strftime("%Y-%m-%d"),
                    "changefreq": su.changefreq,
                    "priority": su.priority,
                }
            )
    xml = build_sitemap_xml(entries, domain=domain, use_index=sitemap.use_sitemap_index)
    sitemap.xml_content = xml
    sitemap.file_size_bytes = len(xml.encode("utf-8"))
    sitemap.status = "Active"
    sitemap.generated_at = datetime.now(timezone.utc)
    db.flush()
    return sitemap


# --- Redirects ---
@router.get("/websites/{website_id}/redirects")
def list_redirects(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    rows = db.scalars(
        select(Redirect).where(Redirect.website_id == ctx.website.id).order_by(Redirect.created_at.desc())
    ).all()
    items = [
        {
            "id": r.id,
            "source_url": r.source_url,
            "destination_url": r.destination_url,
            "status_code": r.status_code,
            "is_active": r.is_active,
            "publish_status": r.publish_status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    analysis = analyze_redirects(items)
    counts = {
        "total": len(items),
        "r301": sum(1 for r in items if r["status_code"] == 301),
        "r302": sum(1 for r in items if r["status_code"] == 302),
        "r307": sum(1 for r in items if r["status_code"] == 307),
        "r308": sum(1 for r in items if r["status_code"] == 308),
        "active": sum(1 for r in items if r["is_active"]),
    }
    return {"items": items, "counts": counts, "analysis": analysis}


@router.post("/websites/{website_id}/redirects", status_code=status.HTTP_201_CREATED)
def create_redirect(
    website_id: str,
    payload: RedirectCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_redirects")
    if payload.status_code not in (301, 302, 307, 308):
        raise HTTPException(status_code=400, detail="Redirect status code must be 301, 302, 307, or 308")
    src = normalize_redirect_path(payload.source_url)
    dst = normalize_redirect_path(payload.destination_url)
    if not src or not dst:
        raise HTTPException(status_code=400, detail="Both source and destination URLs are required")
    if src == dst:
        raise HTTPException(status_code=400, detail="Redirect loop detected: source and destination cannot match")
    dup = db.scalar(select(Redirect).where(Redirect.website_id == ctx.website.id, Redirect.source_url == src))
    if dup:
        raise HTTPException(status_code=409, detail=f"A redirect from '{src}' already exists")

    # Check if this introduces a loop
    existing = db.scalars(select(Redirect).where(Redirect.website_id == ctx.website.id)).all()
    test_list = [
        {"source_url": r.source_url, "destination_url": r.destination_url, "is_active": r.is_active}
        for r in existing
    ] + [{"source_url": src, "destination_url": dst, "is_active": payload.is_active}]
    analysis = analyze_redirects(test_list)

    redir = Redirect(
        website_id=ctx.website.id,
        source_url=src,
        destination_url=dst,
        status_code=payload.status_code,
        is_active=payload.is_active,
        publish_status="Published",
    )
    db.add(redir)
    db.flush()
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Created {payload.status_code} Redirect",
        detail=f"{src} → {dst}",
        entity_type="redirect",
        entity_id=redir.id,
        entity_label=src,
        new_value={"source_url": src, "destination_url": dst, "status_code": payload.status_code},
        can_rollback=False,
    )
    db.commit()
    return {
        "id": redir.id,
        "source_url": redir.source_url,
        "destination_url": redir.destination_url,
        "status_code": redir.status_code,
        "is_active": redir.is_active,
        "warnings": analysis,
    }


@router.patch("/redirects/{redirect_id}")
def update_redirect(
    redirect_id: str,
    payload: RedirectUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    redir = db.get(Redirect, redirect_id)
    if not redir:
        raise HTTPException(status_code=404, detail="Redirect not found")
    ctx = resolve_website_context(db, user, redir.website_id, "manage_redirects")
    old = {"source_url": redir.source_url, "destination_url": redir.destination_url, "status_code": redir.status_code, "is_active": redir.is_active}
    if payload.source_url is not None:
        redir.source_url = normalize_redirect_path(payload.source_url)
    if payload.destination_url is not None:
        redir.destination_url = normalize_redirect_path(payload.destination_url)
    if payload.status_code is not None:
        if payload.status_code not in (301, 302, 307, 308):
            raise HTTPException(status_code=400, detail="Unsupported redirect status code")
        redir.status_code = payload.status_code
    if payload.is_active is not None:
        redir.is_active = payload.is_active
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Updated {redir.status_code} Redirect",
        detail=f"{redir.source_url} → {redir.destination_url}",
        entity_type="redirect",
        entity_id=redir.id,
        entity_label=redir.source_url,
        old_value=old,
        new_value={"source_url": redir.source_url, "destination_url": redir.destination_url, "status_code": redir.status_code, "is_active": redir.is_active},
    )
    db.commit()
    return {"id": redir.id, "source_url": redir.source_url, "destination_url": redir.destination_url, "status_code": redir.status_code, "is_active": redir.is_active}


@router.delete("/redirects/{redirect_id}")
def delete_redirect(
    redirect_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    redir = db.get(Redirect, redirect_id)
    if not redir:
        raise HTTPException(status_code=404, detail="Redirect not found")
    ctx = resolve_website_context(db, user, redir.website_id, "manage_redirects")
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Deleted redirect {redir.source_url}",
        detail=f"Previously → {redir.destination_url}",
        entity_type="redirect",
        entity_label=redir.source_url,
        can_rollback=False,
    )
    db.delete(redir)
    db.commit()
    return {"message": "Redirect deleted"}


@router.post("/websites/{website_id}/redirects/bulk-delete")
def bulk_delete_redirects(
    website_id: str,
    payload: RedirectBulkDelete,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    ctx = resolve_website_context(db, user, website_id, "manage_redirects")
    rows = db.scalars(
        select(Redirect).where(Redirect.website_id == ctx.website.id, Redirect.id.in_(payload.ids))
    ).all()
    for r in rows:
        db.delete(r)
    db.commit()
    return {"deleted": len(rows)}


@router.post("/websites/{website_id}/redirects/import")
def import_redirects_csv(
    website_id: str,
    payload: RedirectImportPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_redirects")
    parsed, errors = parse_redirects_csv(payload.csv_text)
    created = 0
    skipped = 0
    for item in parsed:
        exists = db.scalar(
            select(Redirect).where(Redirect.website_id == ctx.website.id, Redirect.source_url == item["source_url"])
        )
        if exists:
            skipped += 1
            continue
        db.add(
            Redirect(
                website_id=ctx.website.id,
                source_url=item["source_url"],
                destination_url=item["destination_url"],
                status_code=item["status_code"],
                is_active=True,
                publish_status="Published",
            )
        )
        created += 1
    if created:
        record_history(
            db,
            website_id=ctx.website.id,
            user_id=user.id,
            user_name=user.name,
            action=f"Imported {created} redirects via CSV",
            detail=f"{skipped} duplicates skipped",
            entity_type="redirect",
            entity_label="Bulk CSV Import",
            can_rollback=False,
        )
    db.commit()
    return {"created": created, "skipped": skipped, "errors": errors}


@router.get("/websites/{website_id}/redirects/export")
def export_redirects_csv(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    rows = db.scalars(select(Redirect).where(Redirect.website_id == ctx.website.id)).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["from_url", "to_url", "type", "active"])
    for r in rows:
        writer.writerow([r.source_url, r.destination_url, r.status_code, "true" if r.is_active else "false"])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="redirects.csv"'},
    )


# --- Robots.txt ---
@router.get("/websites/{website_id}/robots")
def get_robots(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    versions = db.scalars(
        select(RobotsVersion)
        .where(RobotsVersion.website_id == ctx.website.id)
        .order_by(RobotsVersion.version.desc())
    ).all()
    active = next((v for v in versions if v.is_active), versions[0] if versions else None)
    content = active.content if active else f"User-agent: *\nAllow: /\nSitemap: {ctx.website.domain}sitemap.xml\n"
    validation = validate_robots_txt(content)
    return {
        "content": content,
        "version": active.version if active else 0,
        "validation": validation,
        "updated_at": active.created_at.isoformat() if active and active.created_at else None,
        "versions": [
            {
                "id": v.id,
                "version": v.version,
                "is_active": v.is_active,
                "content": v.content,
                "warnings": v.warnings or [],
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions[:15]
        ],
    }


@router.post("/websites/{website_id}/robots/validate")
def validate_robots_endpoint(
    website_id: str,
    payload: RobotsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    resolve_website_context(db, user, website_id, "view_dashboard")
    return validate_robots_txt(payload.content)


@router.put("/websites/{website_id}/robots")
def update_robots(
    website_id: str,
    payload: RobotsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "edit_robots")
    validation = validate_robots_txt(payload.content)
    if not validation["valid"]:
        raise HTTPException(status_code=400, detail={"message": "Robots.txt has syntax errors", "errors": validation["errors"]})
    if validation["has_dangerous_rules"] and not payload.confirm_dangerous:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Dangerous disallow rule detected. Please confirm before publishing.",
                "warnings": validation["warnings"],
                "requires_confirmation": True,
            },
        )
    current = db.scalar(
        select(RobotsVersion)
        .where(RobotsVersion.website_id == ctx.website.id, RobotsVersion.is_active.is_(True))
        .order_by(RobotsVersion.version.desc())
    )
    prev = {"content": current.content} if current else {}
    proposed = {"content": payload.content, "warnings": validation["warnings"]}
    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type="robots",
        entity_id=current.id if current else "",
        entity_label="robots.txt",
        field_summary="Updated robots.txt",
        previous_value=prev,
        proposed_value=proposed,
        action=payload.action,
        can_direct_publish="direct_publish" in ctx.permissions,
    )
    db.commit()
    return {"job_id": job.id, "status": job.status, "validation": validation}


# --- Sitemap ---
@router.get("/websites/{website_id}/sitemap")
def get_sitemap(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == ctx.website.id))
    if not sitemap:
        sitemap = _regenerate_sitemap(db, ctx.website.id, ctx.website.domain)
        db.commit()

    url_rows = db.scalars(
        select(SitemapUrl)
        .options(selectinload(SitemapUrl.page).selectinload(Page.seo))
        .where(SitemapUrl.sitemap_id == sitemap.id)
    ).all()
    items = [
        {
            "id": su.id,
            "page_id": su.page_id,
            "title": su.page.title if su.page else "",
            "subtitle": su.page.subtitle if su.page else "",
            "slug": su.page.slug if su.page else "",
            "url": su.page.url if su.page else "",
            "icon": su.page.icon if su.page else "file",
            "page_type": su.page.page_type if su.page else "page",
            "index_status": "Index" if (su.page and su.page.seo and su.page.seo.robots_index) else "Noindex",
            "included": su.included,
            "changefreq": su.changefreq,
            "priority": su.priority,
            "lastmod": su.lastmod.isoformat() if su.lastmod else None,
        }
        for su in url_rows
        if su.page
    ]
    included_count = sum(1 for i in items if i["included"])
    excluded_count = len(items) - included_count
    return {
        "id": sitemap.id,
        "sitemap_url": sitemap.sitemap_url or f"{ctx.website.domain}sitemap.xml",
        "auto_generate": sitemap.auto_generate,
        "include_only_indexable": sitemap.include_only_indexable,
        "include_noindex": sitemap.include_noindex,
        "use_sitemap_index": sitemap.use_sitemap_index,
        "status": sitemap.status,
        "xml_content": sitemap.xml_content,
        "file_size_bytes": sitemap.file_size_bytes,
        "generated_at": sitemap.generated_at.isoformat() if sitemap.generated_at else None,
        "counts": {"total": len(items), "included": included_count, "excluded": excluded_count},
        "urls": items,
    }


@router.put("/websites/{website_id}/sitemap/settings")
def update_sitemap_settings(
    website_id: str,
    payload: SitemapSettingsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_sitemap")
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == ctx.website.id))
    if not sitemap:
        sitemap = Sitemap(website_id=ctx.website.id, sitemap_url=f"{ctx.website.domain}sitemap.xml")
        db.add(sitemap)
        db.flush()
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(sitemap, field, val)
    _regenerate_sitemap(db, ctx.website.id, ctx.website.domain)
    db.commit()
    return {"status": "updated", "generated_at": sitemap.generated_at.isoformat() if sitemap.generated_at else None}


@router.put("/websites/{website_id}/sitemap/urls")
def toggle_sitemap_url(
    website_id: str,
    payload: SitemapUrlToggle,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_sitemap")
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == ctx.website.id))
    if not sitemap:
        sitemap = _regenerate_sitemap(db, ctx.website.id, ctx.website.domain)
    su = db.scalar(
        select(SitemapUrl).where(SitemapUrl.sitemap_id == sitemap.id, SitemapUrl.page_id == payload.page_id)
    )
    if not su:
        su = SitemapUrl(sitemap_id=sitemap.id, page_id=payload.page_id, included=payload.included)
        db.add(su)
    else:
        su.included = payload.included
        if payload.changefreq:
            su.changefreq = payload.changefreq
        if payload.priority is not None:
            su.priority = payload.priority
    db.flush()
    _regenerate_sitemap(db, ctx.website.id, ctx.website.domain)
    db.commit()
    return {"page_id": payload.page_id, "included": su.included}


@router.post("/websites/{website_id}/sitemap/generate")
def generate_sitemap_endpoint(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_sitemap")
    sitemap = _regenerate_sitemap(db, ctx.website.id, ctx.website.domain)
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action="Sitemap regenerated",
        detail=f"{sitemap.file_size_bytes} bytes generated",
        entity_type="sitemap",
        entity_id=sitemap.id,
        entity_label="sitemap.xml",
        can_rollback=False,
    )
    db.commit()
    return {
        "status": sitemap.status,
        "file_size_bytes": sitemap.file_size_bytes,
        "generated_at": sitemap.generated_at.isoformat() if sitemap.generated_at else None,
        "xml_content": sitemap.xml_content,
    }
