"""SEO Pages, Page SEO Editor, Global SEO Settings, Social Metadata, and Schema endpoints."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_page_access, resolve_website_context
from app.models.entities import (
    GlobalSeoSetting,
    Page,
    PageSeo,
    SchemaConfig,
    Sitemap,
    SitemapUrl,
    SocialMetadata,
    User,
)
from app.schemas.api import (
    BulkPageAction,
    GlobalSeoUpdate,
    PageCreate,
    PageSeoUpdate,
    SchemaCreateUpdate,
    SchemaValidateRequest,
    SocialMetadataUpdate,
)
from app.services.history import record_history
from app.services.publishing import submit_change_job
from app.services.seo_scoring import compute_page_seo_score
from app.services.validators import SCHEMA_TEMPLATES, validate_json_ld

router = APIRouter(tags=["SEO Management"])


def _serialize_page_row(page: Page, global_cfg: GlobalSeoSetting | None) -> dict[str, Any]:
    seo = page.seo
    use_custom = bool(seo and seo.use_custom)
    eff_title = (seo.meta_title if use_custom and seo and seo.meta_title else (global_cfg.default_title if global_cfg else page.title))
    eff_desc = (seo.meta_description if use_custom and seo and seo.meta_description else (global_cfg.default_description if global_cfg else ""))
    eff_canonical = (seo.canonical_url if seo and seo.canonical_url else page.url)
    eff_index = seo.robots_index if seo else True
    eff_follow = seo.robots_follow if seo else True
    has_schema = any(s.mode != "disabled" and s.is_valid for s in (page.schemas or [])) or bool(global_cfg and global_cfg.default_schema_json)
    score_info = compute_page_seo_score(
        eff_title,
        eff_desc,
        eff_canonical,
        eff_index,
        eff_follow,
        has_schema=has_schema,
        h1_count=page.h1_count,
        images_missing_alt=page.images_missing_alt,
        broken_links_count=page.broken_links_count,
        http_status=page.http_status,
        is_https=page.is_https,
    )
    needs_attention = score_info["score"] < 75 or not eff_desc.strip() or not eff_index
    return {
        "id": page.id,
        "website_id": page.website_id,
        "title": page.title,
        "subtitle": page.subtitle,
        "slug": page.slug,
        "url": page.url,
        "page_type": page.page_type,
        "icon": page.icon,
        "status": page.status,
        "use_custom": use_custom,
        "meta_title": eff_title,
        "meta_description": eff_desc,
        "title_length": len(eff_title),
        "description_length": len(eff_desc),
        "canonical_url": eff_canonical,
        "robots_index": eff_index,
        "robots_follow": eff_follow,
        "indexed_status": page.indexed_status,
        "seo_score": score_info["score"],
        "score_classification": score_info["classification"],
        "needs_attention": needs_attention,
        "has_draft": bool(seo and seo.draft_payload),
        "updated_at": page.updated_at.isoformat() if page.updated_at else None,
    }


@router.get("/websites/{website_id}/pages")
def list_pages(
    website_id: str,
    filter_tab: str = Query(default="all", alias="filter"),
    search: str = Query(default=""),
    page_type: str = Query(default=""),
    page_num: int = Query(default=1, ge=1),
    page_size: int = Query(default=8, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    pages = db.scalars(
        select(Page)
        .options(selectinload(Page.seo), selectinload(Page.schemas))
        .where(Page.website_id == ctx.website.id, Page.status != "Archived")
        .order_by(Page.created_at.asc())
    ).all()

    rows = [_serialize_page_row(p, global_cfg) for p in pages]
    counts = {
        "all": len(rows),
        "custom": sum(1 for r in rows if r["use_custom"]),
        "default": sum(1 for r in rows if not r["use_custom"]),
        "attention": sum(1 for r in rows if r["needs_attention"]),
    }

    if filter_tab == "custom":
        rows = [r for r in rows if r["use_custom"]]
    elif filter_tab == "default":
        rows = [r for r in rows if not r["use_custom"]]
    elif filter_tab == "attention":
        rows = [r for r in rows if r["needs_attention"]]

    if page_type:
        rows = [r for r in rows if r["page_type"] == page_type]
    if search.strip():
        q = search.strip().lower()
        rows = [r for r in rows if q in r["title"].lower() or q in r["slug"].lower() or q in r["url"].lower()]

    total = len(rows)
    start = (page_num - 1) * page_size
    end = start + page_size
    return {"items": rows[start:end], "total": total, "page_num": page_num, "page_size": page_size, "counts": counts}


@router.get("/websites/{website_id}/pages/export")
def export_pages_csv(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    pages = db.scalars(
        select(Page).options(selectinload(Page.seo), selectinload(Page.schemas)).where(Page.website_id == ctx.website.id)
    ).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Title", "Slug", "URL", "Type", "Mode", "Meta Title", "Title Len", "Meta Description", "Desc Len", "Index", "Score"])
    for p in pages:
        r = _serialize_page_row(p, global_cfg)
        writer.writerow([
            r["title"], r["slug"], r["url"], r["page_type"],
            "Custom" if r["use_custom"] else "Default",
            r["meta_title"], r["title_length"], r["meta_description"], r["description_length"],
            "Index" if r["robots_index"] else "Noindex", r["seo_score"],
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{ctx.website.name.lower().replace(" ", "_")}_pages_seo.csv"'},
    )


@router.post("/websites/{website_id}/pages", status_code=status.HTTP_201_CREATED)
def add_page(
    website_id: str,
    payload: PageCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "edit_page_seo")
    slug = payload.slug.strip()
    if not slug.startswith("/"):
        slug = "/" + slug
    existing = db.scalar(select(Page).where(Page.website_id == ctx.website.id, Page.slug == slug))
    if existing:
        raise HTTPException(status_code=409, detail="A page with this slug already exists")
    full_url = ctx.website.domain.rstrip("/") + (slug if slug != "/" else "/")
    page = Page(
        website_id=ctx.website.id,
        title=payload.title.strip(),
        subtitle=payload.subtitle.strip(),
        slug=slug,
        url=full_url,
        page_type=payload.page_type,
        icon=payload.icon,
        seo_score=78,
        indexed_status="Indexed",
    )
    db.add(page)
    db.flush()
    db.add(PageSeo(website_id=ctx.website.id, page_id=page.id, use_custom=False, canonical_url=full_url))
    db.add(SocialMetadata(website_id=ctx.website.id, page_id=page.id, use_custom=False, og_url=full_url))
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == ctx.website.id))
    if sitemap:
        db.add(SitemapUrl(sitemap_id=sitemap.id, page_id=page.id, included=True))
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Added page '{page.title}'",
        detail=slug,
        entity_type="page",
        entity_id=page.id,
        entity_label=page.title,
        can_rollback=False,
    )
    db.commit()
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    loaded = db.scalar(
        select(Page).options(selectinload(Page.seo), selectinload(Page.schemas)).where(Page.id == page.id)
    )
    return _serialize_page_row(loaded, global_cfg)


@router.post("/websites/{website_id}/pages/bulk")
def bulk_page_action(
    website_id: str,
    payload: BulkPageAction,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "edit_page_seo")
    pages = db.scalars(
        select(Page).options(selectinload(Page.seo)).where(Page.website_id == ctx.website.id, Page.id.in_(payload.page_ids))
    ).all()
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == ctx.website.id))
    for p in pages:
        if payload.action == "set_index" and p.seo:
            p.seo.robots_index = True
            p.indexed_status = "Indexed"
        elif payload.action == "set_noindex" and p.seo:
            p.seo.robots_index = False
            p.indexed_status = "Excluded"
        elif payload.action == "set_default" and p.seo:
            p.seo.use_custom = False
        elif payload.action in ("include_sitemap", "exclude_sitemap") and sitemap:
            entry = db.scalar(select(SitemapUrl).where(SitemapUrl.sitemap_id == sitemap.id, SitemapUrl.page_id == p.id))
            if entry:
                entry.included = payload.action == "include_sitemap"
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Bulk page action: {payload.action}",
        detail=f"{len(pages)} pages updated",
        entity_type="page_seo",
        entity_label=f"{len(pages)} pages",
        can_rollback=False,
    )
    db.commit()
    return {"updated": len(pages)}


@router.get("/pages/{page_id}/seo")
def get_page_seo(
    page_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    page, ctx = require_page_access(db, user, page_id, "view_dashboard")
    seo = db.scalar(select(PageSeo).where(PageSeo.page_id == page.id))
    if not seo:
        seo = PageSeo(website_id=ctx.website.id, page_id=page.id, use_custom=False, canonical_url=page.url)
        db.add(seo)
        db.commit()
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    eff_title = seo.meta_title if seo.use_custom and seo.meta_title else (global_cfg.default_title if global_cfg else page.title)
    eff_desc = seo.meta_description if seo.use_custom and seo.meta_description else (global_cfg.default_description if global_cfg else "")
    has_schema = db.scalar(
        select(SchemaConfig).where(SchemaConfig.page_id == page.id, SchemaConfig.mode != "disabled")
    ) is not None or bool(global_cfg and global_cfg.default_schema_json)
    score_info = compute_page_seo_score(
        eff_title, eff_desc, seo.canonical_url or page.url, seo.robots_index, seo.robots_follow,
        has_schema=has_schema, h1_count=page.h1_count, images_missing_alt=page.images_missing_alt,
        broken_links_count=page.broken_links_count, http_status=page.http_status, is_https=page.is_https,
    )
    return {
        "page": {
            "id": page.id,
            "website_id": page.website_id,
            "title": page.title,
            "subtitle": page.subtitle,
            "slug": page.slug,
            "url": page.url,
            "icon": page.icon,
            "page_type": page.page_type,
        },
        "seo": {
            "use_custom": seo.use_custom,
            "meta_title": seo.meta_title or eff_title,
            "meta_description": seo.meta_description or eff_desc,
            "canonical_url": seo.canonical_url or page.url,
            "robots_index": seo.robots_index,
            "robots_follow": seo.robots_follow,
            "robots_advanced": seo.robots_advanced,
            "focus_keyword": seo.focus_keyword,
            "draft_payload": seo.draft_payload,
            "published_version": seo.published_version,
            "updated_at": seo.updated_at.isoformat() if seo.updated_at else None,
        },
        "global_defaults": {
            "default_title": global_cfg.default_title if global_cfg else "",
            "default_description": global_cfg.default_description if global_cfg else "",
            "website_name": global_cfg.website_name if global_cfg else ctx.website.name,
        },
        "score": score_info,
        "publishing_mode": ctx.website.publishing_mode,
        "can_direct_publish": "direct_publish" in ctx.permissions,
    }


@router.put("/pages/{page_id}/seo")
def update_page_seo(
    page_id: str,
    payload: PageSeoUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    page, ctx = require_page_access(db, user, page_id, "edit_page_seo")
    seo = db.scalar(select(PageSeo).where(PageSeo.page_id == page.id))
    if not seo:
        seo = PageSeo(website_id=ctx.website.id, page_id=page.id)
        db.add(seo)
        db.flush()

    prev_snapshot = {
        "use_custom": seo.use_custom,
        "meta_title": seo.meta_title,
        "meta_description": seo.meta_description,
        "canonical_url": seo.canonical_url,
        "robots_index": seo.robots_index,
        "robots_follow": seo.robots_follow,
        "robots_advanced": seo.robots_advanced,
        "focus_keyword": seo.focus_keyword,
    }
    proposed = {
        "use_custom": payload.use_custom,
        "meta_title": payload.meta_title.strip(),
        "meta_description": payload.meta_description.strip(),
        "canonical_url": payload.canonical_url.strip() or page.url,
        "robots_index": payload.robots_index,
        "robots_follow": payload.robots_follow,
        "robots_advanced": payload.robots_advanced.strip(),
        "focus_keyword": payload.focus_keyword.strip(),
    }

    if payload.action == "draft":
        seo.draft_payload = proposed
    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type="page_seo",
        entity_id=page.id,
        entity_label=page.title,
        field_summary=f'SEO updated for "{page.title}"',
        previous_value=prev_snapshot,
        proposed_value=proposed,
        action=payload.action,
        idempotency_key=payload.idempotency_key,
        can_direct_publish="direct_publish" in ctx.permissions,
    )
    if job.status == "Published":
        score_info = compute_page_seo_score(
            proposed["meta_title"], proposed["meta_description"], proposed["canonical_url"],
            proposed["robots_index"], proposed["robots_follow"],
        )
        page.seo_score = score_info["score"]
        page.indexed_status = "Indexed" if proposed["robots_index"] else "Excluded"
    db.commit()
    return {"job_id": job.id, "status": job.status, "mode": job.mode, "payload_version": job.payload_version}


@router.get("/websites/{website_id}/settings")
def get_global_seo(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    if not cfg:
        cfg = GlobalSeoSetting(website_id=ctx.website.id, website_name=ctx.website.name)
        db.add(cfg)
        db.commit()
    return {
        "website_id": cfg.website_id,
        "website_name": cfg.website_name,
        "favicon_url": cfg.favicon_url,
        "default_title": cfg.default_title,
        "default_description": cfg.default_description,
        "title_separator": cfg.title_separator,
        "default_language": cfg.default_language,
        "default_canonical_url": cfg.default_canonical_url,
        "default_og_title": cfg.default_og_title,
        "default_og_description": cfg.default_og_description,
        "default_og_image": cfg.default_og_image,
        "default_og_type": cfg.default_og_type,
        "default_twitter_card": cfg.default_twitter_card,
        "default_twitter_handle": cfg.default_twitter_handle,
        "default_schema_type": cfg.default_schema_type,
        "default_schema_json": cfg.default_schema_json or {},
        "robots_default_index": cfg.robots_default_index,
        "robots_default_follow": cfg.robots_default_follow,
        "hreflang_enabled": cfg.hreflang_enabled,
        "trailing_slash": cfg.trailing_slash,
        "published_version": cfg.published_version,
        "has_draft": bool(cfg.draft_payload),
        "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
    }


@router.put("/websites/{website_id}/settings")
def update_global_seo(
    website_id: str,
    payload: GlobalSeoUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "edit_global_seo")
    cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    if not cfg:
        cfg = GlobalSeoSetting(website_id=ctx.website.id)
        db.add(cfg)
        db.flush()

    fields = payload.model_dump(exclude_unset=True, exclude={"action"})
    prev = {k: getattr(cfg, k) for k in fields.keys() if hasattr(cfg, k)}
    if payload.action == "draft":
        cfg.draft_payload = fields
    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type="global_seo",
        entity_id=cfg.id,
        entity_label=ctx.website.name,
        field_summary="Global SEO settings updated",
        previous_value=prev,
        proposed_value=fields,
        action=payload.action,
        can_direct_publish="direct_publish" in ctx.permissions,
    )
    db.commit()
    return {"job_id": job.id, "status": job.status, "mode": job.mode, "published_version": cfg.published_version}


@router.get("/pages/{page_id}/social")
def get_page_social(
    page_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    page, ctx = require_page_access(db, user, page_id, "view_dashboard")
    social = db.scalar(select(SocialMetadata).where(SocialMetadata.page_id == page.id))
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    if not social:
        social = SocialMetadata(
            website_id=ctx.website.id,
            page_id=page.id,
            use_custom=False,
            og_title=page.title,
            og_url=page.url,
        )
        db.add(social)
        db.commit()
    return {
        "page": {"id": page.id, "title": page.title, "url": page.url, "slug": page.slug, "icon": page.icon},
        "social": {
            "use_custom": social.use_custom,
            "og_title": social.og_title or (global_cfg.default_og_title if global_cfg else page.title),
            "og_description": social.og_description or (global_cfg.default_og_description if global_cfg else ""),
            "og_image": social.og_image or (global_cfg.default_og_image if global_cfg else ""),
            "og_image_filename": social.og_image_filename or "og-preview.jpg",
            "og_image_width": social.og_image_width,
            "og_image_height": social.og_image_height,
            "og_image_size_kb": social.og_image_size_kb,
            "og_type": social.og_type or "website",
            "og_url": social.og_url or page.url,
            "twitter_card": social.twitter_card or "summary_large_image",
            "twitter_title": social.twitter_title or social.og_title or page.title,
            "twitter_description": social.twitter_description or social.og_description or "",
            "twitter_image": social.twitter_image or social.og_image or "",
            "published_version": social.published_version,
            "updated_at": social.updated_at.isoformat() if social.updated_at else None,
        },
        "domain": ctx.website.domain,
        "publishing_mode": ctx.website.publishing_mode,
    }


@router.put("/pages/{page_id}/social")
def update_page_social(
    page_id: str,
    payload: SocialMetadataUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    page, ctx = require_page_access(db, user, page_id, "edit_page_seo")
    social = db.scalar(select(SocialMetadata).where(SocialMetadata.page_id == page.id))
    if not social:
        social = SocialMetadata(website_id=ctx.website.id, page_id=page.id)
        db.add(social)
        db.flush()

    proposed = payload.model_dump(exclude={"action"})
    prev = {k: getattr(social, k) for k in proposed.keys() if hasattr(social, k)}
    if payload.action == "draft":
        social.draft_payload = proposed
    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type="social",
        entity_id=page.id,
        entity_label=page.title,
        field_summary=f'Social metadata updated for "{page.title}"',
        previous_value=prev,
        proposed_value=proposed,
        action=payload.action,
        can_direct_publish="direct_publish" in ctx.permissions,
    )
    db.commit()
    return {"job_id": job.id, "status": job.status, "mode": job.mode}


@router.get("/schemas/templates")
def get_schema_templates(_user: User = Depends(get_current_user)) -> dict[str, Any]:
    return {"templates": SCHEMA_TEMPLATES}


@router.post("/schemas/validate")
def validate_schema_endpoint(
    payload: SchemaValidateRequest,
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    target = payload.raw_json if payload.raw_json is not None else (payload.json_ld or {})
    return validate_json_ld(target)


@router.get("/websites/{website_id}/schemas")
def list_schemas(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    rows = db.scalars(
        select(SchemaConfig)
        .options(selectinload(SchemaConfig.page))
        .where(SchemaConfig.website_id == ctx.website.id)
        .order_by(SchemaConfig.page_id.is_not(None), SchemaConfig.updated_at.desc())
    ).all()
    return [
        {
            "id": s.id,
            "website_id": s.website_id,
            "page_id": s.page_id,
            "page_title": s.page.title if s.page else "Global Default",
            "page_url": s.page.url if s.page else ctx.website.domain,
            "mode": s.mode,
            "schema_type": s.schema_type,
            "json_ld": s.json_ld or {},
            "is_valid": s.is_valid,
            "validation_errors": s.validation_errors or [],
            "version": s.version,
            "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        }
        for s in rows
    ]


@router.post("/websites/{website_id}/schemas", status_code=status.HTTP_201_CREATED)
def create_schema(
    website_id: str,
    payload: SchemaCreateUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "manage_schema")
    val = validate_json_ld(payload.json_ld) if payload.mode != "disabled" else {"valid": True, "errors": []}
    schema = SchemaConfig(
        website_id=ctx.website.id,
        page_id=payload.page_id,
        mode=payload.mode,
        schema_type=payload.schema_type,
        json_ld=payload.json_ld,
        is_valid=val["valid"],
        validation_errors=val["errors"],
    )
    db.add(schema)
    db.flush()
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Added {payload.schema_type} Schema",
        detail="Applied to page" if payload.page_id else "Applied to entire website",
        entity_type="schema",
        entity_id=schema.id,
        entity_label=payload.schema_type,
        new_value={"mode": payload.mode, "schema_type": payload.schema_type, "json_ld": payload.json_ld},
        can_rollback=False,
    )
    db.commit()
    return {"id": schema.id, "validation": val, "is_valid": schema.is_valid}


@router.put("/schemas/{schema_id}")
def update_schema(
    schema_id: str,
    payload: SchemaCreateUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    schema = db.get(SchemaConfig, schema_id)
    if not schema:
        raise HTTPException(status_code=404, detail="Schema configuration not found")
    ctx = resolve_website_context(db, user, schema.website_id, "manage_schema")
    val = validate_json_ld(payload.json_ld) if payload.mode != "disabled" else {"valid": True, "errors": []}
    prev = {"mode": schema.mode, "schema_type": schema.schema_type, "json_ld": schema.json_ld, "is_valid": schema.is_valid}
    proposed = {
        "mode": payload.mode,
        "schema_type": payload.schema_type,
        "json_ld": payload.json_ld,
        "is_valid": val["valid"],
        "validation_errors": val["errors"],
    }
    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type="schema",
        entity_id=schema.id,
        entity_label=f"{payload.schema_type} Schema",
        field_summary=f"Updated {payload.schema_type} Schema",
        previous_value=prev,
        proposed_value=proposed,
        action=payload.action,
        can_direct_publish="direct_publish" in ctx.permissions,
    )
    db.commit()
    return {"job_id": job.id, "status": job.status, "validation": val}
