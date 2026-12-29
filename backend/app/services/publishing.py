"""Direct & approval-based publishing engine with version-specific approvals, retries, and rollback."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.registry import get_connector
from app.core.security import compute_payload_hash, decrypt_credentials
from app.models.entities import (
    Approval,
    ChangeHistory,
    GlobalSeoSetting,
    Integration,
    Page,
    PageSeo,
    PublishingJob,
    Redirect,
    RobotsVersion,
    SchemaConfig,
    Sitemap,
    SocialMetadata,
    User,
    Website,
)
from app.services.history import record_history
from app.services.notifications import notify_website_roles


def get_active_integration(db: Session, website_id: str) -> Integration | None:
    return db.scalar(
        select(Integration)
        .where(Integration.website_id == website_id, Integration.status == "Connected")
        .order_by(Integration.updated_at.desc())
    )


def apply_entity_payload(
    db: Session,
    website: Website,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
) -> None:
    """Persist approved/published SEO configuration to the canonical workspace table."""
    if entity_type == "page_seo" and entity_id:
        page_seo = db.scalar(select(PageSeo).where(PageSeo.page_id == entity_id, PageSeo.website_id == website.id))
        if page_seo:
            for field in (
                "use_custom",
                "meta_title",
                "meta_description",
                "canonical_url",
                "robots_index",
                "robots_follow",
                "robots_advanced",
                "focus_keyword",
            ):
                if field in payload:
                    setattr(page_seo, field, payload[field])
            page_seo.draft_payload = None
            page_seo.published_version += 1
    elif entity_type == "global_seo":
        cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == website.id))
        if cfg:
            for field in (
                "website_name",
                "favicon_url",
                "default_title",
                "default_description",
                "title_separator",
                "default_language",
                "default_canonical_url",
                "default_og_title",
                "default_og_description",
                "default_og_image",
                "default_og_type",
                "default_twitter_card",
                "default_twitter_handle",
                "default_schema_type",
                "default_schema_json",
                "robots_default_index",
                "robots_default_follow",
                "hreflang_enabled",
                "trailing_slash",
            ):
                if field in payload:
                    setattr(cfg, field, payload[field])
            cfg.draft_payload = None
            cfg.published_version += 1
    elif entity_type == "social" and entity_id:
        social = db.scalar(select(SocialMetadata).where(SocialMetadata.page_id == entity_id, SocialMetadata.website_id == website.id))
        if social:
            for field in (
                "use_custom",
                "og_title",
                "og_description",
                "og_image",
                "og_image_filename",
                "og_image_width",
                "og_image_height",
                "og_image_size_kb",
                "og_type",
                "og_url",
                "twitter_card",
                "twitter_title",
                "twitter_description",
                "twitter_image",
            ):
                if field in payload:
                    setattr(social, field, payload[field])
            social.draft_payload = None
            social.published_version += 1
    elif entity_type == "schema":
        schema = None
        if entity_id:
            schema = db.scalar(select(SchemaConfig).where(SchemaConfig.id == entity_id, SchemaConfig.website_id == website.id))
        if schema:
            for field in ("mode", "schema_type", "json_ld", "is_valid", "validation_errors"):
                if field in payload:
                    setattr(schema, field, payload[field])
            schema.version += 1
    elif entity_type == "robots":
        content = payload.get("content")
        if isinstance(content, str):
            existing = db.scalars(select(RobotsVersion).where(RobotsVersion.website_id == website.id)).all()
            next_ver = max((r.version for r in existing), default=0) + 1
            for r in existing:
                r.is_active = False
            db.add(
                RobotsVersion(
                    website_id=website.id,
                    content=content,
                    version=next_ver,
                    is_active=True,
                    warnings=payload.get("warnings", []),
                )
            )
    elif entity_type == "redirect" and entity_id:
        redir = db.scalar(select(Redirect).where(Redirect.id == entity_id, Redirect.website_id == website.id))
        if redir:
            for field in ("source_url", "destination_url", "status_code", "is_active"):
                if field in payload:
                    setattr(redir, field, payload[field])
            redir.publish_status = "Published"
    elif entity_type == "sitemap":
        sm = db.scalar(select(Sitemap).where(Sitemap.website_id == website.id))
        if sm and "xml_content" in payload:
            sm.xml_content = payload["xml_content"]
            sm.file_size_bytes = len(payload["xml_content"].encode("utf-8"))
            sm.generated_at = datetime.now(timezone.utc)


def execute_publishing_job(db: Session, website: Website, job: PublishingJob, actor: User | None) -> PublishingJob:
    """Dispatch publishing job through the website's active CMS connector."""
    # Enforce version-specific approval integrity for approval-required jobs
    if job.mode == "approval_required":
        if job.status not in ("Approved", "Queued", "Failed"):
            raise ValueError(f"Job must be Approved before publishing (current status: {job.status})")
        if not job.approved_payload_hash or job.approved_payload_hash != job.payload_hash:
            job.status = "Pending Approval"
            job.last_error = "Payload changed after approval; re-approval is required for this version."
            db.flush()
            raise ValueError(job.last_error)

    job.status = "Publishing"
    job.attempts += 1
    db.flush()

    integration = get_active_integration(db, website.id)
    provider = integration.provider if integration else website.platform
    endpoint = integration.endpoint_url if integration else website.domain
    creds = decrypt_credentials(integration.credentials_encrypted) if integration else {}
    mode = integration.mode if integration else "sandbox"
    job.connector_provider = provider

    connector = get_connector(provider, endpoint_url=endpoint, credentials=creds, mode=mode)
    result = connector.publish_entity(job.entity_type, job.entity_id, job.proposed_value)

    if not result.success:
        job.status = "Failed"
        job.last_error = result.message
        notify_website_roles(
            db,
            website_id=website.id,
            category="publishing",
            severity="critical",
            title=f"Publishing failed: {job.entity_label or job.entity_type}",
            message=result.message,
            link="/approvals",
        )
        record_history(
            db,
            website_id=website.id,
            user_id=actor.id if actor else None,
            user_name=actor.name if actor else job.submitted_by_name,
            action=f"Publishing failed ({job.entity_type})",
            detail=result.message,
            entity_type=job.entity_type,
            entity_id=job.entity_id,
            entity_label=job.entity_label,
            old_value=job.previous_value,
            new_value=job.proposed_value,
            status="Failed",
            publishing_job_id=job.id,
            can_rollback=False,
        )
        db.flush()
        return job

    verify = connector.verify_live(job.entity_type, job.entity_id, job.proposed_value)
    apply_entity_payload(db, website, job.entity_type, job.entity_id, job.proposed_value)

    job.status = "Published"
    job.last_error = ""
    job.verification_result = verify.verification or verify.message
    job.published_at = datetime.now(timezone.utc)

    record_history(
        db,
        website_id=website.id,
        user_id=actor.id if actor else None,
        user_name=actor.name if actor else job.submitted_by_name,
        action=job.field_summary or f"Updated {job.entity_type}",
        detail=job.entity_label or website.name,
        entity_type=job.entity_type,
        entity_id=job.entity_id,
        entity_label=job.entity_label,
        old_value=job.previous_value,
        new_value=job.proposed_value,
        status="Published",
        publishing_job_id=job.id,
        can_rollback=bool(job.previous_value),
    )

    notify_website_roles(
        db,
        website_id=website.id,
        category="publishing",
        severity="success",
        title=f"Published: {job.entity_label or job.entity_type}",
        message=result.message,
        link="/history",
    )
    db.flush()
    return job


def submit_change_job(
    db: Session,
    *,
    website: Website,
    user: User,
    entity_type: str,
    entity_id: str,
    entity_label: str,
    field_summary: str,
    previous_value: dict[str, Any],
    proposed_value: dict[str, Any],
    action: str = "publish",  # "draft" | "submit" | "publish"
    idempotency_key: str | None = None,
    can_direct_publish: bool = True,
) -> PublishingJob:
    """Create (or return idempotent) publishing job respecting website publishing_mode."""
    if idempotency_key:
        existing = db.scalar(select(PublishingJob).where(PublishingJob.idempotency_key == idempotency_key))
        if existing:
            return existing

    # Determine version number
    prior_jobs = db.scalars(
        select(PublishingJob)
        .where(
            PublishingJob.website_id == website.id,
            PublishingJob.entity_type == entity_type,
            PublishingJob.entity_id == entity_id,
        )
        .order_by(PublishingJob.payload_version.desc())
    ).all()
    next_version = (prior_jobs[0].payload_version + 1) if prior_jobs else 1
    payload_hash = compute_payload_hash(proposed_value)

    effective_mode = (
        "approval_required"
        if website.publishing_mode == "approval_required" or not can_direct_publish
        else "direct"
    )

    if action == "draft":
        initial_status = "Draft"
    elif action == "submit" or (action == "publish" and effective_mode == "approval_required"):
        initial_status = "Pending Approval"
        effective_mode = "approval_required"
    else:
        initial_status = "Queued"

    job = PublishingJob(
        website_id=website.id,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_label=entity_label,
        field_summary=field_summary,
        status=initial_status,
        mode=effective_mode,
        previous_value=previous_value,
        proposed_value=proposed_value,
        payload_version=next_version,
        payload_hash=payload_hash,
        idempotency_key=idempotency_key,
        submitted_by_id=user.id,
        submitted_by_name=user.name,
        connector_provider=website.platform,
    )
    db.add(job)
    db.flush()

    if initial_status == "Pending Approval":
        notify_website_roles(
            db,
            website_id=website.id,
            category="approval",
            severity="warning",
            title=f"Approval needed: {entity_label or entity_type}",
            message=f"{user.name} submitted '{field_summary}' (v{next_version}) for review.",
            link="/approvals",
            roles=("Admin", "Super Admin"),
        )
        record_history(
            db,
            website_id=website.id,
            user_id=user.id,
            user_name=user.name,
            action=f"Submitted for approval: {field_summary}",
            detail=f"{entity_label} (v{next_version})",
            entity_type=entity_type,
            entity_id=entity_id,
            entity_label=entity_label,
            old_value=previous_value,
            new_value=proposed_value,
            status="Pending Approval",
            publishing_job_id=job.id,
            can_rollback=False,
        )
        return job

    if initial_status == "Draft":
        record_history(
            db,
            website_id=website.id,
            user_id=user.id,
            user_name=user.name,
            action=f"Saved draft: {field_summary}",
            detail=f"{entity_label} (v{next_version})",
            entity_type=entity_type,
            entity_id=entity_id,
            entity_label=entity_label,
            old_value=previous_value,
            new_value=proposed_value,
            status="Draft",
            publishing_job_id=job.id,
            can_rollback=False,
        )
        return job

    return execute_publishing_job(db, website, job, user)


def approve_job(db: Session, job: PublishingJob, reviewer: User, comments: str = "", auto_publish: bool = True) -> PublishingJob:
    if job.status not in ("Pending Approval", "Rejected"):
        raise ValueError(f"Cannot approve job in status '{job.status}'")
    # Bind approval strictly to current payload_hash!
    job.approved_payload_hash = job.payload_hash
    job.status = "Approved"
    db.add(
        Approval(
            publishing_job_id=job.id,
            reviewer_id=reviewer.id,
            reviewer_name=reviewer.name,
            decision="Approved",
            comments=comments,
            approved_payload_version=job.payload_version,
            approved_payload_hash=job.payload_hash,
        )
    )
    website = db.get(Website, job.website_id)
    if website and auto_publish:
        return execute_publishing_job(db, website, job, reviewer)
    db.flush()
    return job


def reject_job(db: Session, job: PublishingJob, reviewer: User, comments: str = "") -> PublishingJob:
    if job.status != "Pending Approval":
        raise ValueError(f"Cannot reject job in status '{job.status}'")
    job.status = "Rejected"
    job.approved_payload_hash = None
    job.last_error = comments or "Rejected by reviewer"
    db.add(
        Approval(
            publishing_job_id=job.id,
            reviewer_id=reviewer.id,
            reviewer_name=reviewer.name,
            decision="Rejected",
            comments=comments,
            approved_payload_version=job.payload_version,
            approved_payload_hash=job.payload_hash,
        )
    )
    record_history(
        db,
        website_id=job.website_id,
        user_id=reviewer.id,
        user_name=reviewer.name,
        action=f"Rejected: {job.field_summary}",
        detail=comments or "Returned to author with comments",
        entity_type=job.entity_type,
        entity_id=job.entity_id,
        entity_label=job.entity_label,
        old_value=job.previous_value,
        new_value=job.proposed_value,
        status="Rejected",
        publishing_job_id=job.id,
        can_rollback=False,
    )
    notify_website_roles(
        db,
        website_id=job.website_id,
        category="approval",
        severity="warning",
        title=f"Change rejected: {job.entity_label or job.entity_type}",
        message=comments or "Reviewer requested changes.",
        link="/approvals",
    )
    db.flush()
    return job


def update_job_draft_payload(db: Session, job: PublishingJob, new_payload: dict[str, Any]) -> PublishingJob:
    """Editing a submitted/approved draft invalidates prior version approval (UPRD 6.4)."""
    job.proposed_value = new_payload
    job.payload_version += 1
    job.payload_hash = compute_payload_hash(new_payload)
    # Invalidate any approval bound to the old payload hash!
    if job.approved_payload_hash and job.approved_payload_hash != job.payload_hash:
        job.approved_payload_hash = None
        if job.status in ("Approved", "Queued"):
            job.status = "Pending Approval"
    db.flush()
    return job


def rollback_history_entry(db: Session, website: Website, entry: ChangeHistory, actor: User) -> ChangeHistory:
    """Restore previous snapshot as a NEW immutable history record (never deletes original rows)."""
    if not entry.old_value:
        raise ValueError("This history record does not contain a restorable previous snapshot.")

    apply_entity_payload(db, website, entry.entity_type, entry.entity_id, entry.old_value)

    if entry.publishing_job_id:
        orig_job = db.get(PublishingJob, entry.publishing_job_id)
        if orig_job and orig_job.website_id == website.id:
            orig_job.status = "Rolled Back"

    rollback_record = record_history(
        db,
        website_id=website.id,
        user_id=actor.id,
        user_name=actor.name,
        action=f"Rolled back: {entry.action}",
        detail=f"Restored prior state of {entry.entity_label or entry.entity_type}",
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        entity_label=entry.entity_label,
        old_value=entry.new_value,
        new_value=entry.old_value,
        status="Rolled Back",
        publishing_job_id=entry.publishing_job_id,
        is_rollback=True,
        rolled_back_from_id=entry.id,
        can_rollback=True,
    )
    notify_website_roles(
        db,
        website_id=website.id,
        category="publishing",
        severity="info",
        title=f"Rollback executed: {entry.entity_label or entry.entity_type}",
        message=f"{actor.name} restored a previous configuration version.",
        link="/history",
    )
    db.flush()
    return rollback_record
