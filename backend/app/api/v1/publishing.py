"""Publishing Jobs, Version-Specific Approvals, Retries, and Immutable Change History endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, get_user_accessible_websites, resolve_website_context
from app.models.entities import ChangeHistory, PublishingJob, User
from app.schemas.api import (
    ApprovalDecisionRequest,
    DraftRevisionRequest,
    PublishingSubmitRequest,
)
from app.services.publishing import (
    approve_job,
    execute_publishing_job,
    reject_job,
    rollback_history_entry,
    submit_change_job,
    update_job_draft_payload,
)

router = APIRouter(tags=["Publishing & History"])


def _serialize_job(job: PublishingJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "website_id": job.website_id,
        "entity_type": job.entity_type,
        "entity_id": job.entity_id,
        "entity_label": job.entity_label,
        "field_summary": job.field_summary,
        "status": job.status,
        "mode": job.mode,
        "previous_value": job.previous_value or {},
        "proposed_value": job.proposed_value or {},
        "payload_version": job.payload_version,
        "payload_hash": job.payload_hash,
        "approved_payload_hash": job.approved_payload_hash,
        "submitted_by_name": job.submitted_by_name,
        "connector_provider": job.connector_provider,
        "attempts": job.attempts,
        "last_error": job.last_error,
        "verification_result": job.verification_result,
        "published_at": job.published_at.isoformat() if job.published_at else None,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "approvals": [
            {
                "id": a.id,
                "reviewer_name": a.reviewer_name,
                "decision": a.decision,
                "comments": a.comments,
                "approved_payload_version": a.approved_payload_version,
                "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            }
            for a in (job.approvals or [])
        ],
    }


@router.post("/publishing/submit", status_code=status.HTTP_201_CREATED)
def submit_publishing(
    payload: PublishingSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ctx = resolve_website_context(db, user, payload.website_id, "edit_page_seo")
    job = submit_change_job(
        db,
        website=ctx.website,
        user=user,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        entity_label=payload.entity_label,
        field_summary=payload.field_summary or f"Update {payload.entity_type}",
        previous_value=payload.previous_value,
        proposed_value=payload.proposed_value,
        action=payload.action,
        idempotency_key=payload.idempotency_key,
        can_direct_publish="direct_publish" in ctx.permissions,
    )
    db.commit()
    return _serialize_job(job)


@router.get("/publishing/jobs")
def list_publishing_jobs(
    website_id: str | None = Query(default=None),
    status_filter: str = Query(default="", alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    if website_id:
        ctx = resolve_website_context(db, user, website_id, "view_dashboard")
        allowed_ids = [ctx.website.id]
    else:
        allowed_ids = [w.id for w, _ in get_user_accessible_websites(db, user)]
    if not allowed_ids:
        return []
    stmt = (
        select(PublishingJob)
        .options(selectinload(PublishingJob.approvals))
        .where(PublishingJob.website_id.in_(allowed_ids))
        .order_by(PublishingJob.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(PublishingJob.status == status_filter)
    jobs = db.scalars(stmt).all()
    return [_serialize_job(j) for j in jobs]


@router.get("/publishing/jobs/{job_id}")
def get_publishing_job(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.scalar(select(PublishingJob).options(selectinload(PublishingJob.approvals)).where(PublishingJob.id == job_id))
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    resolve_website_context(db, user, job.website_id, "view_dashboard")
    return _serialize_job(job)


@router.put("/publishing/jobs/{job_id}/revise")
def revise_publishing_job(
    job_id: str,
    payload: DraftRevisionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Revise draft payload; invalidates any approval bound to the previous version hash."""
    job = db.scalar(select(PublishingJob).options(selectinload(PublishingJob.approvals)).where(PublishingJob.id == job_id))
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    resolve_website_context(db, user, job.website_id, "edit_page_seo")
    updated = update_job_draft_payload(db, job, payload.proposed_value)
    db.commit()
    return _serialize_job(updated)


@router.post("/publishing/jobs/{job_id}/approve")
def approve_publishing_job(
    job_id: str,
    payload: ApprovalDecisionRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.scalar(select(PublishingJob).options(selectinload(PublishingJob.approvals)).where(PublishingJob.id == job_id))
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    resolve_website_context(db, user, job.website_id, "approve_publishing")
    req = payload or ApprovalDecisionRequest()
    try:
        updated = approve_job(db, job, user, comments=req.comments, auto_publish=req.auto_publish)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    return _serialize_job(updated)


@router.post("/publishing/jobs/{job_id}/reject")
def reject_publishing_job(
    job_id: str,
    payload: ApprovalDecisionRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.scalar(select(PublishingJob).options(selectinload(PublishingJob.approvals)).where(PublishingJob.id == job_id))
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    resolve_website_context(db, user, job.website_id, "approve_publishing")
    req = payload or ApprovalDecisionRequest()
    try:
        updated = reject_job(db, job, user, comments=req.comments)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    return _serialize_job(updated)


@router.post("/publishing/jobs/{job_id}/publish")
def publish_approved_job(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.scalar(select(PublishingJob).options(selectinload(PublishingJob.approvals)).where(PublishingJob.id == job_id))
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    ctx = resolve_website_context(db, user, job.website_id, "approve_publishing")
    try:
        updated = execute_publishing_job(db, ctx.website, job, user)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    db.commit()
    return _serialize_job(updated)


@router.post("/publishing/jobs/{job_id}/retry")
def retry_failed_job(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.scalar(select(PublishingJob).options(selectinload(PublishingJob.approvals)).where(PublishingJob.id == job_id))
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    ctx = resolve_website_context(db, user, job.website_id, "direct_publish")
    try:
        updated = execute_publishing_job(db, ctx.website, job, user)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    db.commit()
    return _serialize_job(updated)


@router.post("/publishing/jobs/{job_id}/rollback")
def rollback_job_endpoint(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.get(PublishingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    ctx = resolve_website_context(db, user, job.website_id, "direct_publish")
    history_entry = db.scalar(
        select(ChangeHistory)
        .where(ChangeHistory.publishing_job_id == job.id, ChangeHistory.status == "Published")
        .order_by(ChangeHistory.created_at.desc())
    )
    if not history_entry:
        raise HTTPException(status_code=400, detail="No published snapshot found to roll back")
    try:
        rb = rollback_history_entry(db, ctx.website, history_entry, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    return {"rollback_history_id": rb.id, "status": "Rolled Back"}


# --- Change History ---
@router.get("/websites/{website_id}/history")
def list_history(
    website_id: str,
    entity_type: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    ctx = resolve_website_context(db, user, website_id, "view_dashboard")
    stmt = select(ChangeHistory).where(ChangeHistory.website_id == ctx.website.id)
    # Editors without global view_history see only their own changes (UPRD 3.1)
    if "view_history" not in ctx.permissions and "view_own_history" in ctx.permissions:
        stmt = stmt.where(ChangeHistory.user_id == user.id)
    if entity_type:
        stmt = stmt.where(ChangeHistory.entity_type == entity_type)
    rows = db.scalars(stmt.order_by(ChangeHistory.created_at.desc()).limit(100)).all()
    return [
        {
            "id": h.id,
            "user_name": h.user_name,
            "action": h.action,
            "detail": h.detail,
            "entity_type": h.entity_type,
            "entity_id": h.entity_id,
            "entity_label": h.entity_label,
            "old_value": h.old_value or {},
            "new_value": h.new_value or {},
            "status": h.status,
            "publishing_job_id": h.publishing_job_id,
            "is_rollback": h.is_rollback,
            "rolled_back_from_id": h.rolled_back_from_id,
            "can_rollback": h.can_rollback and bool(h.old_value),
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in rows
    ]


@router.post("/history/{history_id}/rollback")
def rollback_history_endpoint(
    history_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    entry = db.get(ChangeHistory, history_id)
    if not entry:
        raise HTTPException(status_code=404, detail="History entry not found")
    ctx = resolve_website_context(db, user, entry.website_id, "direct_publish")
    try:
        rb = rollback_history_entry(db, ctx.website, entry, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.commit()
    return {
        "id": rb.id,
        "action": rb.action,
        "status": rb.status,
        "is_rollback": rb.is_rollback,
        "rolled_back_from_id": rb.rolled_back_from_id,
    }
