"""SEO Audits, Issues, Comparison, and Audit Schedules endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, resolve_website_context
from app.models.entities import AuditSchedule, PlatformSetting, SeoAudit, SeoIssue, User
from app.schemas.api import AuditScheduleCreate, AuditStartRequest
from app.services.audit_engine import compute_next_run, run_seo_audit
from app.services.history import record_history
from app.services.seo_scoring import DEFAULT_SCORING_WEIGHTS

router = APIRouter(tags=["SEO Audits"])


def _get_scoring_weights(db: Session) -> dict[str, int]:
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "scoring_weights"))
    if row and isinstance(row.value, dict) and row.value:
        return row.value
    return DEFAULT_SCORING_WEIGHTS


@router.post("/websites/{website_id}/audits", status_code=status.HTTP_201_CREATED)
def start_audit(
    website_id: str,
    payload: AuditStartRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "run_audits")
    req = payload or AuditStartRequest()
    audit = run_seo_audit(
        db,
        ctx.website,
        audit_type=req.audit_type,
        trigger="manual",
        page_ids=req.page_ids or None,
        scoring_weights=_get_scoring_weights(db),
    )
    record_history(
        db,
        website_id=ctx.website.id,
        user_id=user.id,
        user_name=user.name,
        action=f"Executed {req.audit_type} SEO Audit",
        detail=f"Score {audit.score}/100 ({audit.critical_count} critical, {audit.warnings_count} warnings)",
        entity_type="audit",
        entity_id=audit.id,
        entity_label="SEO Audit",
        status="Completed",
        can_rollback=False,
    )
    db.commit()
    return {
        "id": audit.id,
        "status": audit.status,
        "score": audit.score,
        "total_pages": audit.total_pages,
        "pages_no_issues": audit.pages_no_issues,
        "warnings_count": audit.warnings_count,
        "critical_count": audit.critical_count,
        "category_scores": audit.category_scores,
        "comparison": audit.comparison,
        "completed_at": audit.completed_at.isoformat() if audit.completed_at else None,
    }


@router.get("/websites/{website_id}/audits")
def list_audits(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    rows = db.scalars(
        select(SeoAudit).where(SeoAudit.website_id == ctx.website.id).order_by(SeoAudit.started_at.desc())
    ).all()
    return [
        {
            "id": a.id,
            "audit_type": a.audit_type,
            "trigger": a.trigger,
            "status": a.status,
            "score": a.score,
            "category_scores": a.category_scores or {},
            "total_pages": a.total_pages,
            "pages_no_issues": a.pages_no_issues,
            "warnings_count": a.warnings_count,
            "critical_count": a.critical_count,
            "comparison": a.comparison or {},
            "scoring_version": a.scoring_version,
            "started_at": a.started_at.isoformat() if a.started_at else None,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in rows
    ]


@router.get("/audits/{audit_id}")
def get_audit_detail(
    audit_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    audit = db.get(SeoAudit, audit_id)
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")
    resolve_website_context(db, user, audit.website_id, "view_dashboard")
    return {
        "id": audit.id,
        "website_id": audit.website_id,
        "audit_type": audit.audit_type,
        "trigger": audit.trigger,
        "status": audit.status,
        "score": audit.score,
        "category_scores": audit.category_scores or {},
        "total_pages": audit.total_pages,
        "pages_no_issues": audit.pages_no_issues,
        "warnings_count": audit.warnings_count,
        "critical_count": audit.critical_count,
        "comparison": audit.comparison or {},
        "started_at": audit.started_at.isoformat() if audit.started_at else None,
        "completed_at": audit.completed_at.isoformat() if audit.completed_at else None,
    }


@router.get("/audits/{audit_id}/issues")
def get_audit_issues(
    audit_id: str,
    severity: str = Query(default=""),
    category: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    audit = db.scalar(select(SeoAudit).options(selectinload(SeoAudit.issues)).where(SeoAudit.id == audit_id))
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")
    resolve_website_context(db, user, audit.website_id, "view_dashboard")

    raw_issues = audit.issues
    if severity:
        raw_issues = [i for i in raw_issues if i.severity.lower() == severity.lower()]
    if category:
        raw_issues = [i for i in raw_issues if i.category.lower() == category.lower()]

    # Grouped summary matching Screenshot 3 ("SEO Issues & Recommendations")
    grouped: dict[str, dict[str, Any]] = {}
    for iss in raw_issues:
        key = iss.issue_type
        if key not in grouped:
            grouped[key] = {
                "issue_type": key,
                "title": iss.title,
                "category": iss.category,
                "severity": iss.severity,
                "recommendation": iss.recommendation,
                "suggested_fix": iss.suggested_fix,
                "affected_count": 0,
                "pages": [],
            }
        grouped[key]["affected_count"] += 1
        grouped[key]["pages"].append(
            {
                "id": iss.id,
                "page_id": iss.page_id,
                "url": iss.affected_url,
                "evidence": iss.evidence,
                "diff_status": iss.diff_status,
                "resolution_status": iss.resolution_status,
                "last_detected_at": iss.last_detected_at.isoformat() if iss.last_detected_at else None,
            }
        )

    grouped_list = sorted(
        grouped.values(),
        key=lambda g: (0 if g["severity"] == "Critical" else 1 if g["severity"] == "Warning" else 2, -g["affected_count"]),
    )

    return {
        "audit_id": audit.id,
        "grouped": grouped_list,
        "items": [
            {
                "id": i.id,
                "page_id": i.page_id,
                "category": i.category,
                "issue_type": i.issue_type,
                "title": i.title,
                "description": i.description,
                "severity": i.severity,
                "affected_url": i.affected_url,
                "evidence": i.evidence,
                "recommendation": i.recommendation,
                "suggested_fix": i.suggested_fix,
                "resolution_status": i.resolution_status,
                "diff_status": i.diff_status,
                "detected_at": i.detected_at.isoformat() if i.detected_at else None,
            }
            for i in raw_issues
        ],
    }


@router.get("/websites/{website_id}/audit-schedules")
def list_schedules(
    website_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    rows = db.scalars(
        select(AuditSchedule).where(AuditSchedule.website_id == ctx.website.id).order_by(AuditSchedule.created_at.desc())
    ).all()
    return [
        {
            "id": s.id,
            "audit_type": s.audit_type,
            "frequency": s.frequency,
            "day_of_week": s.day_of_week,
            "run_time": s.run_time,
            "timezone": s.timezone,
            "cron_expression": s.cron_expression,
            "categories": s.categories or [],
            "max_urls": s.max_urls,
            "notify_roles": s.notify_roles or [],
            "auto_fix": s.auto_fix,
            "enabled": s.enabled,
            "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
            "next_run_at": s.next_run_at.isoformat() if s.next_run_at else None,
        }
        for s in rows
    ]


@router.post("/websites/{website_id}/audit-schedules", status_code=status.HTTP_201_CREATED)
def create_schedule(
    website_id: str,
    payload: AuditScheduleCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, website_id, "run_audits")
    sched = AuditSchedule(
        website_id=ctx.website.id,
        audit_type=payload.audit_type,
        frequency=payload.frequency,
        day_of_week=payload.day_of_week,
        run_time=payload.run_time,
        timezone=payload.timezone,
        cron_expression=payload.cron_expression,
        categories=payload.categories,
        max_urls=payload.max_urls,
        notify_roles=payload.notify_roles,
        auto_fix=payload.auto_fix,
        enabled=payload.enabled,
        next_run_at=compute_next_run(payload.frequency, payload.run_time),
    )
    db.add(sched)
    db.commit()
    return {"id": sched.id, "next_run_at": sched.next_run_at.isoformat() if sched.next_run_at else None}


@router.put("/audit-schedules/{schedule_id}")
def update_schedule(
    schedule_id: str,
    payload: AuditScheduleCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    sched = db.get(AuditSchedule, schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    resolve_website_context(db, user, sched.website_id, "run_audits")
    for field, val in payload.model_dump().items():
        setattr(sched, field, val)
    sched.next_run_at = compute_next_run(payload.frequency, payload.run_time)
    db.commit()
    return {"id": sched.id, "enabled": sched.enabled, "next_run_at": sched.next_run_at.isoformat()}


@router.delete("/audit-schedules/{schedule_id}")
def delete_schedule(
    schedule_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    sched = db.get(AuditSchedule, schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    resolve_website_context(db, user, sched.website_id, "run_audits")
    db.delete(sched)
    db.commit()
    return {"message": "Schedule deleted"}
