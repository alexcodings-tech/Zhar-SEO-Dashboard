"""SEO Auditing & Comparison Engine (UPRD Sections 8 & 11)."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import (
    GlobalSeoSetting,
    Page,
    Redirect,
    RobotsVersion,
    SchemaConfig,
    SeoAudit,
    SeoIssue,
    Sitemap,
    Website,
)
from app.services.notifications import notify_website_roles
from app.services.seo_scoring import DEFAULT_SCORING_WEIGHTS, compute_weighted_audit_score
from app.services.validators import analyze_redirects, validate_robots_txt


def compute_next_run(frequency: str, run_time: str = "02:00") -> datetime:
    now = datetime.now(timezone.utc)
    hour, minute = 2, 0
    if ":" in run_time:
        try:
            h, m = run_time.split(":", 1)
            hour, minute = int(h), int(m)
        except ValueError:
            pass
    if frequency == "daily":
        return (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
    if frequency == "monthly":
        return (now + timedelta(days=30)).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return (now + timedelta(days=7)).replace(hour=hour, minute=minute, second=0, microsecond=0)


def run_seo_audit(
    db: Session,
    website: Website,
    *,
    audit_type: str = "full",
    trigger: str = "manual",
    page_ids: list[str] | None = None,
    scoring_weights: dict[str, int] | None = None,
) -> SeoAudit:
    """Execute deterministic technical & on-page SEO audit across website pages and configs."""
    now = datetime.now(timezone.utc)

    previous_audit = db.scalar(
        select(SeoAudit)
        .options(selectinload(SeoAudit.issues))
        .where(SeoAudit.website_id == website.id, SeoAudit.status == "Completed")
        .order_by(SeoAudit.started_at.desc())
    )
    prev_fingerprints: set[tuple[str, str]] = set()
    if previous_audit:
        for pi in previous_audit.issues:
            prev_fingerprints.add((pi.issue_type, pi.affected_url))

    pages_stmt = (
        select(Page)
        .options(selectinload(Page.seo), selectinload(Page.social), selectinload(Page.schemas))
        .where(Page.website_id == website.id, Page.status != "Archived")
    )
    if audit_type == "selected" and page_ids:
        pages_stmt = pages_stmt.where(Page.id.in_(page_ids))
    pages = db.scalars(pages_stmt).all()

    global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == website.id))
    robots = db.scalar(
        select(RobotsVersion)
        .where(RobotsVersion.website_id == website.id, RobotsVersion.is_active.is_(True))
        .order_by(RobotsVersion.version.desc())
    )
    sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == website.id))
    redirects = db.scalars(select(Redirect).where(Redirect.website_id == website.id)).all()

    audit = SeoAudit(
        website_id=website.id,
        audit_type=audit_type,
        trigger=trigger,
        status="Running",
        started_at=now,
    )
    db.add(audit)
    db.flush()

    issues_to_add: list[SeoIssue] = []
    pages_with_issues: set[str] = set()
    title_to_pages: dict[str, list[Page]] = defaultdict(list)

    def _add_issue(
        *,
        page: Page | None,
        category: str,
        issue_type: str,
        title: str,
        description: str,
        severity: str,
        evidence: str,
        recommendation: str,
        suggested_fix: str,
    ) -> None:
        affected_url = page.url if page else website.domain
        diff_status = "persistent" if (issue_type, affected_url) in prev_fingerprints else "new"
        if page:
            pages_with_issues.add(page.id)
        issues_to_add.append(
            SeoIssue(
                website_id=website.id,
                audit_id=audit.id,
                page_id=page.id if page else None,
                category=category,
                issue_type=issue_type,
                title=title,
                description=description,
                severity=severity,
                affected_url=affected_url,
                evidence=evidence,
                recommendation=recommendation,
                suggested_fix=suggested_fix,
                resolution_status="Persistent" if diff_status == "persistent" else "Open",
                diff_status=diff_status,
                detected_at=now,
                last_detected_at=now,
            )
        )

    cat_pass: dict[str, int] = defaultdict(int)
    cat_total: dict[str, int] = defaultdict(int)

    def _check(cat: str, passed: bool) -> None:
        cat_total[cat] += 1
        if passed:
            cat_pass[cat] += 1

    for page in pages:
        eff_title = (
            page.seo.meta_title
            if page.seo and page.seo.use_custom and page.seo.meta_title
            else (global_cfg.default_title if global_cfg else page.title)
        )
        eff_desc = (
            page.seo.meta_description
            if page.seo and page.seo.use_custom and page.seo.meta_description
            else (global_cfg.default_description if global_cfg else "")
        )
        eff_canonical = (
            page.seo.canonical_url
            if page.seo and page.seo.canonical_url
            else page.url
        )
        eff_index = page.seo.robots_index if page.seo else True
        if eff_title.strip():
            title_to_pages[eff_title.strip().lower()].append(page)

        # Metadata checks
        if not eff_desc.strip():
            _check("Metadata", False)
            _add_issue(
                page=page,
                category="Metadata",
                issue_type="missing_meta_description",
                title="Missing meta descriptions",
                description="Page does not have a meta description configured.",
                severity="Critical",
                evidence="meta[name='description'] is empty",
                recommendation="Add unique, relevant meta descriptions (120–160 characters).",
                suggested_fix=f"Write a compelling 140-character summary for {page.title}.",
            )
        elif len(eff_desc.strip()) < 90:
            _check("Metadata", False)
            _add_issue(
                page=page,
                category="Metadata",
                issue_type="short_meta_description",
                title="Short meta descriptions",
                description="Meta description is shorter than recommended length.",
                severity="Warning",
                evidence=f"Length: {len(eff_desc.strip())} chars",
                recommendation="Expand meta descriptions to 120–160 characters.",
                suggested_fix="Include value proposition and primary keyword.",
            )
        else:
            _check("Metadata", True)

        if len(eff_title.strip()) > 60:
            _check("Metadata", False)
            _add_issue(
                page=page,
                category="Metadata",
                issue_type="long_page_title",
                title="Long page titles",
                description="Page title exceeds 60 characters and may truncate in Google Search.",
                severity="Warning",
                evidence=f"Length: {len(eff_title.strip())} chars ('{eff_title[:70]}')",
                recommendation="Keep titles within 50–60 characters for better display in search results.",
                suggested_fix=eff_title[:57] + "...",
            )
        elif len(eff_title.strip()) < 30:
            _check("Metadata", False)
            _add_issue(
                page=page,
                category="Metadata",
                issue_type="short_page_title",
                title="Low title length",
                description="Page title is shorter than 30 characters.",
                severity="Warning",
                evidence=f"Length: {len(eff_title.strip())} chars ('{eff_title}')",
                recommendation="Expand title to 50–60 characters with target keyword and brand.",
                suggested_fix=f"{page.title} | {website.name}",
            )
        else:
            _check("Metadata", True)

        # Headings
        if page.h1_count == 0:
            _check("Headings", False)
            _add_issue(
                page=page,
                category="Headings",
                issue_type="missing_h1",
                title="Missing H1 heading",
                description="Page is missing a primary H1 heading tag.",
                severity="Warning",
                evidence="Found 0 <h1> elements",
                recommendation="Add a single descriptive H1 matching page intent.",
                suggested_fix=f"<h1>{page.title}</h1>",
            )
        else:
            _check("Headings", True)

        # Images
        if page.images_missing_alt > 0:
            _check("Images", False)
            _add_issue(
                page=page,
                category="Images",
                issue_type="missing_image_alt",
                title="Missing alt text for images",
                description=f"{page.images_missing_alt} image(s) missing alt attributes.",
                severity="Warning",
                evidence=f"{page.images_missing_alt} / {max(page.images_total, page.images_missing_alt)} images missing alt",
                recommendation="Add descriptive alt text for all images to improve accessibility and SEO.",
                suggested_fix="Update image alt attributes with concise, descriptive captions.",
            )
        else:
            _check("Images", True)

        # Links
        if page.broken_links_count > 0:
            _check("Links", False)
            _add_issue(
                page=page,
                category="Links",
                issue_type="broken_internal_links",
                title="Broken internal links (404)",
                description=f"Detected {page.broken_links_count} broken internal link(s).",
                severity="Critical",
                evidence=f"{page.broken_links_count} link(s) returning HTTP 404",
                recommendation="Update or remove the broken links.",
                suggested_fix="Point links to active destination URLs or create a 301 redirect.",
            )
        else:
            _check("Links", True)

        # Indexing & Canonical
        if not eff_index and page.page_type not in ("legal",):
            _check("Indexing & Canonical", False)
            _add_issue(
                page=page,
                category="Indexing & Canonical",
                issue_type="noindex_important_page",
                title="Pages with noindex tag",
                description="Important non-legal page is marked noindex.",
                severity="Critical",
                evidence="robots directive contains 'noindex'",
                recommendation="Remove noindex from important pages (e.g., category, product, service, blog).",
                suggested_fix="Change Robots Indexing to 'Index (Allow in search results)'.",
            )
        elif not eff_canonical:
            _check("Indexing & Canonical", False)
            _add_issue(
                page=page,
                category="Indexing & Canonical",
                issue_type="missing_canonical",
                title="Missing canonical URL",
                description="Canonical URL is not defined.",
                severity="Warning",
                evidence="link[rel='canonical'] absent",
                recommendation="Set a self-referencing canonical URL to avoid duplicate content issues.",
                suggested_fix=page.url,
            )
        else:
            _check("Indexing & Canonical", True)

        # Schema
        has_active_schema = any(s.mode != "disabled" and s.is_valid for s in page.schemas)
        has_default_schema = bool(global_cfg and global_cfg.default_schema_json)
        if not has_active_schema and not has_default_schema:
            _check("Structured Data", False)
            _add_issue(
                page=page,
                category="Structured Data",
                issue_type="missing_schema",
                title="Missing structured data (schema)",
                description="No valid JSON-LD structured data configured for this page.",
                severity="Warning",
                evidence="0 valid JSON-LD blocks detected",
                recommendation="Add relevant schema (e.g., Organization, Product, Service, Article).",
                suggested_fix="Apply a validated template in Schema Management.",
            )
        else:
            _check("Structured Data", True)

        # Social completeness (tracked as Warning, Metadata)
        social = page.social
        if social and social.use_custom and (not social.og_title or not social.og_description or not social.og_image):
            _add_issue(
                page=page,
                category="Metadata",
                issue_type="incomplete_open_graph",
                title="Incomplete Open Graph (OG) data",
                description="Custom social settings are missing title, description, or image.",
                severity="Warning",
                evidence="Incomplete og:title / og:description / og:image",
                recommendation="Add OG title, description, and 1200×630 image for better social sharing.",
                suggested_fix="Complete all Open Graph fields in Open Graph & Twitter.",
            )

        # Technical SEO
        if page.http_status >= 400 or not page.is_https:
            _check("Technical SEO", False)
            _add_issue(
                page=page,
                category="Technical SEO",
                issue_type="technical_http_error",
                title="HTTP / HTTPS technical issue",
                description=f"Page returned HTTP {page.http_status} or lacks HTTPS.",
                severity="Critical",
                evidence=f"status={page.http_status}, https={page.is_https}",
                recommendation="Ensure pages respond with HTTP 200 over HTTPS.",
                suggested_fix="Verify SSL certificate and route configuration.",
            )
        elif page.word_count < 300 and page.page_type not in ("legal",):
            _check("Technical SEO", False)
            _add_issue(
                page=page,
                category="Technical SEO",
                issue_type="thin_content",
                title="Low word count (thin content)",
                description=f"Page has only {page.word_count} words.",
                severity="Warning",
                evidence=f"word_count={page.word_count} (< 300 threshold)",
                recommendation="Add more helpful, relevant content (min. 300+ words).",
                suggested_fix="Expand sections covering user intent and FAQs.",
            )
        else:
            _check("Technical SEO", True)

        page.last_crawled_at = now

    # Duplicate titles (only flag when custom titles collide on >1 page)
    for title_key, dup_pages in title_to_pages.items():
        if len(dup_pages) > 1 and any(p.seo and p.seo.use_custom for p in dup_pages):
            for dp in dup_pages:
                if dp.seo and dp.seo.use_custom:
                    _add_issue(
                        page=dp,
                        category="Metadata",
                        issue_type="duplicate_page_title",
                        title="Duplicate page titles",
                        description="Multiple pages share the exact same meta title.",
                        severity="Warning",
                        evidence=f"Shared title: '{title_key[:60]}' ({len(dup_pages)} pages)",
                        recommendation="Give each page a unique, intent-specific meta title.",
                        suggested_fix=f"{dp.title} – Unique | {website.name}",
                    )

    # Sitemap & Robots checks
    if robots:
        rv = validate_robots_txt(robots.content)
        _check("Sitemap & Robots", rv["valid"] and not rv["has_dangerous_rules"])
        if not rv["valid"] or rv["has_dangerous_rules"]:
            _add_issue(
                page=None,
                category="Sitemap & Robots",
                issue_type="robots_misconfiguration",
                title="Robots.txt warning or syntax issue",
                description="Active robots.txt contains syntax errors or broad disallow rules.",
                severity="Critical" if rv["has_dangerous_rules"] else "Warning",
                evidence="; ".join(rv["errors"] + rv["warnings"])[:240],
                recommendation="Review and fix robots.txt directives before crawlers de-index pages.",
                suggested_fix="Open Robots.txt Editor and run Validate.",
            )
    else:
        _check("Sitemap & Robots", False)

    if sitemap and sitemap.xml_content:
        _check("Sitemap & Robots", True)
    else:
        _check("Sitemap & Robots", False)

    # Redirect loop / chain audit check
    if redirects:
        analysis = analyze_redirects(
            [{"source_url": r.source_url, "destination_url": r.destination_url, "is_active": r.is_active} for r in redirects]
        )
        if analysis["loops"]:
            _check("Links", False)
            _add_issue(
                page=None,
                category="Links",
                issue_type="redirect_loop",
                title="Redirect loop detected",
                description="One or more active redirects form an infinite loop.",
                severity="Critical",
                evidence=str(analysis["loops"][0]),
                recommendation="Break the redirect loop so URLs resolve cleanly with HTTP 200.",
                suggested_fix="Edit conflicting redirects in URL Redirects.",
            )

    category_ratios = {cat: (cat_pass[cat] / total) for cat, total in cat_total.items() if total > 0}
    score, category_scores = compute_weighted_audit_score(
        category_ratios, weights=scoring_weights or DEFAULT_SCORING_WEIGHTS
    )

    for issue in issues_to_add:
        db.add(issue)

    current_fingerprints = {(i.issue_type, i.affected_url) for i in issues_to_add}
    new_count = sum(1 for i in issues_to_add if i.diff_status == "new")
    persistent_count = sum(1 for i in issues_to_add if i.diff_status == "persistent")
    resolved_count = len(prev_fingerprints - current_fingerprints)
    score_delta = (score - previous_audit.score) if previous_audit else 0

    audit.status = "Completed"
    audit.score = score
    audit.category_scores = category_scores
    audit.total_pages = len(pages)
    audit.pages_no_issues = max(0, len(pages) - len(pages_with_issues))
    audit.critical_count = sum(1 for i in issues_to_add if i.severity == "Critical")
    audit.warnings_count = sum(1 for i in issues_to_add if i.severity == "Warning")
    audit.comparison = {
        "previous_audit_id": previous_audit.id if previous_audit else None,
        "previous_score": previous_audit.score if previous_audit else None,
        "score_delta": score_delta,
        "new_issues": new_count,
        "persistent_issues": persistent_count,
        "resolved_issues": resolved_count,
    }
    audit.completed_at = datetime.now(timezone.utc)

    notify_website_roles(
        db,
        website_id=website.id,
        category="audit",
        severity="critical" if audit.critical_count > 0 and score_delta < 0 else "success",
        title=f"SEO Audit completed — Score {score}/100",
        message=f"Found {audit.critical_count} critical issues and {audit.warnings_count} warnings across {audit.total_pages} pages.",
        link="/audit",
    )

    db.flush()
    return audit
