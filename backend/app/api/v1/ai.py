"""Qwen 3 AI SEO Recommendation & Configuration endpoints (/api/v1/ai/*)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_page_access, require_platform_permission, resolve_website_context
from app.models.entities import GlobalSeoSetting, Page, PageSeo, User
from app.services.publishing import submit_change_job
from app.services.qwen_ai import (
    get_ai_config_safe,
    recommend_seo_for_page,
    save_ai_config,
    test_qwen_connection,
)
from app.services.seo_scoring import compute_page_seo_score

router = APIRouter(tags=["AI Recommendations (Qwen 3)"])


class AiConfigUpdate(BaseModel):
    enabled: bool = True
    provider: str = "ollama"
    base_url: str = "http://localhost:11434/v1"
    model: str = "qwen3:8b"
    temperature: float = Field(default=0.4, ge=0.0, le=1.5)
    api_key: str | None = None


class BulkRecommendRequest(BaseModel):
    only_below_score: int = Field(default=100, ge=0, le=100)
    limit: int = Field(default=25, ge=1, le=50)


class ApplyAiSuggestionRequest(BaseModel):
    meta_title: str
    meta_description: str
    canonical_url: str = ""
    focus_keyword: str = ""
    robots_index: bool = True
    robots_follow: bool = True
    action: str = "publish"  # draft | submit | publish


@router.get("/ai/config")
def get_ai_config(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_ai_config_safe(db)


@router.put("/ai/config")
def update_ai_config(
    payload: AiConfigUpdate,
    _user: User = Depends(require_platform_permission("manage_integrations")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return save_ai_config(
        db,
        enabled=payload.enabled,
        provider=payload.provider,
        base_url=payload.base_url,
        model=payload.model,
        temperature=payload.temperature,
        api_key=payload.api_key,
    )


@router.post("/ai/test")
def test_ai_config(
    _user: User = Depends(require_platform_permission("manage_integrations")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return test_qwen_connection(db)


@router.post("/pages/{page_id}/ai-recommend")
def ai_recommend_page(
    page_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    page, ctx = require_page_access(db, user, page_id, "edit_page_seo")
    loaded = db.scalar(
        select(Page)
        .options(selectinload(Page.seo), selectinload(Page.schemas))
        .where(Page.id == page.id)
    )
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    try:
        return recommend_seo_for_page(db, ctx.website, loaded, global_cfg)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Qwen 3 recommendation error: {exc}")


@router.post("/websites/{website_id}/ai-recommend-all")
def ai_recommend_all_pages(
    website_id: str,
    payload: BulkRecommendRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "edit_page_seo")
    req = payload or BulkRecommendRequest()
    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == ctx.website.id))
    pages = db.scalars(
        select(Page)
        .options(selectinload(Page.seo), selectinload(Page.schemas))
        .where(Page.website_id == ctx.website.id, Page.status != "Archived")
        .order_by(Page.seo_score.asc())
        .limit(req.limit)
    ).all()

    recommendations: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for p in pages:
        if p.seo_score > req.only_below_score:
            continue
        try:
            rec = recommend_seo_for_page(db, ctx.website, p, global_cfg)
            recommendations.append(rec)
        except Exception as exc:
            errors.append({"page_id": p.id, "page_title": p.title, "error": str(exc)})
            # Stop immediately if the Qwen endpoint itself is unreachable
            if len(recommendations) == 0 and len(errors) >= 1 and "Could not reach Qwen 3" in str(exc):
                break

    return {
        "total_processed": len(recommendations),
        "total_errors": len(errors),
        "recommendations": recommendations,
        "errors": errors,
    }


@router.post("/pages/{page_id}/ai-apply")
def ai_apply_suggestion(
    page_id: str,
    payload: ApplyAiSuggestionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Apply a user-accepted Qwen 3 recommendation through the standard publishing/approval pipeline."""
    page, ctx = require_page_access(db, user, page_id, "edit_page_seo")
    seo = db.scalar(select(PageSeo).where(PageSeo.page_id == page.id))
    if not seo:
        seo = PageSeo(website_id=ctx.website.id, page_id=page.id)
        db.add(seo)
        db.flush()

    prev = {
        "use_custom": seo.use_custom,
        "meta_title": seo.meta_title,
        "meta_description": seo.meta_description,
        "canonical_url": seo.canonical_url,
        "robots_index": seo.robots_index,
        "robots_follow": seo.robots_follow,
        "focus_keyword": seo.focus_keyword,
    }
    proposed = {
        "use_custom": True,
        "meta_title": payload.meta_title.strip(),
        "meta_description": payload.meta_description.strip(),
        "canonical_url": payload.canonical_url.strip() or page.url,
        "robots_index": payload.robots_index,
        "robots_follow": payload.robots_follow,
        "focus_keyword": payload.focus_keyword.strip(),
    }

    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type="page_seo",
        entity_id=page.id,
        entity_label=page.title,
        field_summary=f'Applied Qwen 3 SEO suggestion for "{page.title}"',
        previous_value=prev,
        proposed_value=proposed,
        action=payload.action,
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
    return {"job_id": job.id, "status": job.status, "new_score": page.seo_score}
