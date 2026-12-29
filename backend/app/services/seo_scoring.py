"""Transparent, weighted 8-category SEO scoring engine (UPRD Section 11)."""
from __future__ import annotations

from typing import Any

DEFAULT_SCORING_WEIGHTS: dict[str, int] = {
    "Metadata": 20,
    "Headings": 10,
    "Images": 10,
    "Links": 10,
    "Indexing & Canonical": 15,
    "Structured Data": 10,
    "Sitemap & Robots": 10,
    "Technical SEO": 15,
}


def classify_score(score: int) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Needs Improvement"
    return "Poor"


def compute_page_seo_score(
    meta_title: str,
    meta_description: str,
    canonical_url: str,
    robots_index: bool,
    robots_follow: bool,
    has_schema: bool = True,
    h1_count: int = 1,
    images_missing_alt: int = 0,
    broken_links_count: int = 0,
    http_status: int = 200,
    is_https: bool = True,
) -> dict[str, Any]:
    """Compute explainable per-page score and checklist matching Page SEO Editor UI."""
    title_len = len(meta_title.strip())
    desc_len = len(meta_description.strip())

    checks: list[dict[str, Any]] = []
    score = 0

    # Title (25 pts)
    if 50 <= title_len <= 60:
        score += 25
        checks.append({"label": f"Title length is optimal ({title_len}/60)", "passed": True, "severity": "ok"})
    elif 30 <= title_len <= 68:
        score += 18
        checks.append({"label": f"Title length acceptable ({title_len}/60, ideal 50–60)", "passed": True, "severity": "warn"})
    elif title_len > 0:
        score += 9
        checks.append({"label": f"Title length suboptimal ({title_len}/60 chars)", "passed": False, "severity": "warn"})
    else:
        checks.append({"label": "Missing meta title", "passed": False, "severity": "critical"})

    # Description (25 pts)
    if 120 <= desc_len <= 160:
        score += 25
        checks.append({"label": f"Meta description length is optimal ({desc_len}/160)", "passed": True, "severity": "ok"})
    elif 80 <= desc_len <= 175:
        score += 18
        checks.append({"label": f"Meta description acceptable ({desc_len}/160, ideal 120–160)", "passed": True, "severity": "warn"})
    elif desc_len > 0:
        score += 8
        checks.append({"label": f"Meta description too short/long ({desc_len}/160 chars)", "passed": False, "severity": "warn"})
    else:
        checks.append({"label": "Missing meta description", "passed": False, "severity": "critical"})

    # Canonical (15 pts)
    if canonical_url.strip():
        score += 15
        checks.append({"label": "Canonical URL is set", "passed": True, "severity": "ok"})
    else:
        checks.append({"label": "Canonical URL is missing", "passed": False, "severity": "warn"})

    # Robots index/follow (15 pts)
    if robots_index and robots_follow:
        score += 15
        checks.append({"label": "Page is indexable (index, follow)", "passed": True, "severity": "ok"})
    elif robots_index:
        score += 10
        checks.append({"label": "Page is indexable but nofollow", "passed": True, "severity": "warn"})
    else:
        checks.append({"label": "Page is marked noindex", "passed": False, "severity": "warn"})

    # Schema (8 pts)
    if has_schema:
        score += 8
    # Headings (4 pts)
    if h1_count == 1:
        score += 4
    # Images (4 pts)
    if images_missing_alt == 0:
        score += 4
    # Technical (4 pts)
    if broken_links_count == 0 and http_status == 200 and is_https:
        score += 4

    final_score = max(0, min(100, score))
    return {
        "score": final_score,
        "classification": classify_score(final_score),
        "checks": checks,
    }


def compute_weighted_audit_score(
    category_ratios: dict[str, float],
    weights: dict[str, int] | None = None,
) -> tuple[int, dict[str, float]]:
    """Normalize across applicable categories so unavailable checks never unfairly penalize score."""
    active_weights = weights or DEFAULT_SCORING_WEIGHTS
    applicable_weight = sum(active_weights.get(cat, 0) for cat in category_ratios.keys() if cat in active_weights)
    if applicable_weight <= 0:
        return 100, {}
    total = 0.0
    normalized_scores: dict[str, float] = {}
    for cat, ratio in category_ratios.items():
        if cat not in active_weights:
            continue
        clamped = max(0.0, min(1.0, ratio))
        normalized_scores[cat] = round(clamped * 100, 1)
        total += (active_weights[cat] / applicable_weight) * clamped * 100
    return int(round(total)), normalized_scores
