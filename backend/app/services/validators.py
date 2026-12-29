"""Validation & generation utilities for Schema JSON-LD, Robots.txt, Redirects, and XML Sitemaps."""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as xml_escape

SCHEMA_TEMPLATES: dict[str, dict[str, Any]] = {
    "Organization": {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "ZHAR",
        "url": "https://zhar.in/",
        "logo": "https://zhar.in/assets/logo.png",
        "sameAs": [
            "https://www.linkedin.com/company/zhar-tech",
            "https://x.com/zhartech",
        ],
    },
    "LocalBusiness": {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": "ZHAR Tech",
        "url": "https://zhar.in/",
        "telephone": "+91-44-4000-0000",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "Anna Salai",
            "addressLocality": "Chennai",
            "addressRegion": "TN",
            "postalCode": "600002",
            "addressCountry": "IN",
        },
    },
    "Service": {
        "@context": "https://schema.org",
        "@type": "Service",
        "name": "Digital Marketing Services",
        "description": "Result-driven digital marketing services including SEO, Google Ads, Meta Ads and social media marketing.",
        "provider": {
            "@type": "Organization",
            "name": "ZHAR",
            "url": "https://zhar.in/",
        },
        "areaServed": {"@type": "City", "name": "Chennai"},
    },
    "FAQPage": {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "How does ZHAR SEO Management work?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "ZHAR centralizes technical SEO, metadata, schema, sitemaps, and publishing across all connected websites.",
                },
            }
        ],
    },
    "Article": {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": "Complete Technical SEO Guide",
        "author": {"@type": "Organization", "name": "ZHAR"},
        "publisher": {"@type": "Organization", "name": "ZHAR"},
        "datePublished": "2026-12-20",
    },
    "BreadcrumbList": {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://zhar.in/"},
            {"@type": "ListItem", "position": 2, "name": "Services", "item": "https://zhar.in/digital-marketing"},
        ],
    },
    "WebSite": {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "ZHAR",
        "url": "https://zhar.in/",
    },
    "WebPage": {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "ZHAR Page",
        "url": "https://zhar.in/",
    },
    "Product": {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": "Sample Product",
        "description": "High-quality product description.",
        "offers": {
            "@type": "Offer",
            "priceCurrency": "INR",
            "price": "499",
            "availability": "https://schema.org/InStock",
        },
    },
}

REQUIRED_SCHEMA_FIELDS: dict[str, list[str]] = {
    "Organization": ["name", "url"],
    "LocalBusiness": ["name", "address"],
    "Service": ["name", "provider"],
    "FAQPage": ["mainEntity"],
    "Article": ["headline", "author"],
    "BreadcrumbList": ["itemListElement"],
    "Product": ["name", "offers"],
    "WebSite": ["name", "url"],
    "WebPage": ["name", "url"],
}


def validate_json_ld(payload: dict[str, Any] | str) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    detected_types: list[str] = []

    if isinstance(payload, str):
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            return {
                "valid": False,
                "errors": [f"Invalid JSON syntax at line {exc.lineno}, column {exc.colno}: {exc.msg}"],
                "warnings": [],
                "detected_types": [],
                "checks": [
                    {"label": "Valid JSON syntax", "passed": False},
                    {"label": "Schema.org context & type", "passed": False},
                    {"label": "Required properties present", "passed": False},
                ],
            }
    else:
        data = payload

    if not isinstance(data, dict) or not data:
        return {
            "valid": False,
            "errors": ["JSON-LD root must be a non-empty JSON object."],
            "warnings": [],
            "detected_types": [],
            "checks": [
                {"label": "Valid JSON syntax", "passed": True},
                {"label": "Schema.org context & type", "passed": False},
                {"label": "Required properties present", "passed": False},
            ],
        }

    ctx = str(data.get("@context", ""))
    if "schema.org" not in ctx.lower():
        errors.append("Missing or invalid '@context' (expected 'https://schema.org').")

    def _collect_types(node: Any) -> None:
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str) and t not in detected_types:
                detected_types.append(t)
            elif isinstance(t, list):
                for item in t:
                    if isinstance(item, str) and item not in detected_types:
                        detected_types.append(item)
            for v in node.values():
                _collect_types(v)
        elif isinstance(node, list):
            for elem in node:
                _collect_types(elem)

    _collect_types(data)

    root_type = data.get("@type")
    if not root_type:
        errors.append("Missing required '@type' property.")
    elif isinstance(root_type, str):
        for req in REQUIRED_SCHEMA_FIELDS.get(root_type, []):
            if req not in data or not data[req]:
                errors.append(f"Missing recommended/required property '{req}' for @type '{root_type}'.")
        if root_type == "FAQPage":
            warnings.append("Note: FAQPage rich result eligibility in Google Search is restricted to authoritative sites.")

    required_ok = not any("Missing recommended/required" in e for e in errors)
    type_ok = bool(root_type) and ("schema.org" in ctx.lower())

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "detected_types": detected_types,
        "checks": [
            {"label": "Valid JSON syntax", "passed": True},
            {
                "label": f"Schema.org types detected ({', '.join(detected_types) or 'None'})",
                "passed": type_ok,
            },
            {"label": "Required properties are present", "passed": required_ok},
        ],
    }


VALID_ROBOTS_DIRECTIVES = {
    "user-agent",
    "allow",
    "disallow",
    "sitemap",
    "crawl-delay",
    "host",
}


def validate_robots_txt(content: str) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    has_user_agent = False
    has_sitemap = False
    current_agent = ""
    blocks_all_root = False
    critical_paths_blocked: list[str] = []

    for idx, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            errors.append(f"Line {idx}: Invalid syntax '{raw_line.strip()}' (expected 'Directive: value').")
            continue
        key, val = line.split(":", 1)
        directive = key.strip().lower()
        value = val.strip()

        if directive not in VALID_ROBOTS_DIRECTIVES:
            warnings.append(f"Line {idx}: Non-standard directive '{key.strip()}'.")
            continue

        if directive == "user-agent":
            if not value:
                errors.append(f"Line {idx}: User-agent cannot be empty.")
            else:
                has_user_agent = True
                current_agent = value
        elif directive == "sitemap":
            has_sitemap = True
            if not re.match(r"^https?://", value, re.IGNORECASE):
                errors.append(f"Line {idx}: Sitemap URL must be absolute (start with http:// or https://).")
        elif directive == "disallow":
            if current_agent == "*" and value == "/":
                blocks_all_root = True
            elif current_agent == "*" and value in ("/products/", "/services/", "/blog/", "/collections/", "/pages/"):
                critical_paths_blocked.append(value)
            if not has_user_agent:
                errors.append(f"Line {idx}: 'Disallow' appeared before any 'User-agent' directive.")
        elif directive == "allow":
            if not has_user_agent:
                errors.append(f"Line {idx}: 'Allow' appeared before any 'User-agent' directive.")
        elif directive == "crawl-delay":
            try:
                float(value)
            except ValueError:
                errors.append(f"Line {idx}: Crawl-delay must be numeric.")

    if not has_user_agent:
        errors.append("Missing at least one 'User-agent' directive.")
    if blocks_all_root:
        warnings.append("DANGER: 'Disallow: /' under 'User-agent: *' will block ALL search engines from crawling your entire website!")
    if critical_paths_blocked:
        warnings.append(
            f"Warning: Disallowing {', '.join(critical_paths_blocked)} may block important public sections from search indexing."
        )
    if not has_sitemap:
        warnings.append("Tip: Include at least one 'Sitemap:' directive so crawlers can discover your XML sitemap.")

    return {
        "valid": len(errors) == 0,
        "has_dangerous_rules": blocks_all_root or len(critical_paths_blocked) > 0,
        "errors": errors,
        "warnings": warnings,
    }


def normalize_redirect_path(path: str) -> str:
    p = path.strip()
    if not p:
        return ""
    if re.match(r"^https?://", p, re.IGNORECASE):
        return p
    if not p.startswith("/"):
        p = "/" + p
    return p


def analyze_redirects(redirects: list[dict[str, Any]]) -> dict[str, Any]:
    """Detect redirect loops (A->B->A or A->A), redirect chains (A->B->C), and duplicates."""
    active_map: dict[str, str] = {}
    duplicates: list[str] = []
    seen: set[str] = set()
    loops: list[dict[str, Any]] = []
    chains: list[dict[str, Any]] = []

    for r in redirects:
        src = normalize_redirect_path(r.get("source_url", ""))
        dst = normalize_redirect_path(r.get("destination_url", ""))
        if src in seen:
            duplicates.append(src)
        seen.add(src)
        if r.get("is_active", True):
            active_map[src] = dst

    for src, dst in active_map.items():
        if src == dst:
            loops.append({"source": src, "path": [src, dst]})
            continue
        visited = [src]
        curr = dst
        steps = 0
        while curr in active_map and steps < 20:
            if curr in visited:
                loops.append({"source": src, "path": visited + [curr]})
                break
            visited.append(curr)
            curr = active_map[curr]
            steps += 1
        else:
            if len(visited) >= 2:
                chains.append({"source": src, "path": visited + [curr]})

    return {
        "duplicates": sorted(set(duplicates)),
        "loops": loops,
        "chains": chains,
        "healthy": len(loops) == 0 and len(chains) == 0 and len(duplicates) == 0,
    }


def parse_redirects_csv(csv_text: str) -> tuple[list[dict[str, Any]], list[str]]:
    parsed: list[dict[str, Any]] = []
    errors: list[str] = []
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        return [], ["CSV file appears empty or missing header row."]
    normalized_headers = {h.strip().lower(): h for h in reader.fieldnames}
    src_col = normalized_headers.get("from_url") or normalized_headers.get("source_url") or normalized_headers.get("source")
    dst_col = normalized_headers.get("to_url") or normalized_headers.get("destination_url") or normalized_headers.get("destination")
    type_col = normalized_headers.get("type") or normalized_headers.get("status_code") or normalized_headers.get("code")
    if not src_col or not dst_col:
        return [], ["CSV must contain 'from_url' and 'to_url' columns (optional: 'type')."]

    for idx, row in enumerate(reader, start=2):
        src = normalize_redirect_path(row.get(src_col) or "")
        dst = normalize_redirect_path(row.get(dst_col) or "")
        code_raw = (row.get(type_col) or "301").strip() if type_col else "301"
        if not src or not dst:
            errors.append(f"Row {idx}: missing source or destination URL.")
            continue
        try:
            code = int(code_raw)
        except ValueError:
            code = 301
        if code not in (301, 302, 307, 308):
            errors.append(f"Row {idx}: unsupported redirect code '{code_raw}' (use 301, 302, 307, or 308).")
            continue
        parsed.append({"source_url": src, "destination_url": dst, "status_code": code})
    return parsed, errors


def build_sitemap_xml(entries: list[dict[str, Any]], domain: str = "", use_index: bool = False) -> str:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if use_index and domain:
        base = domain.rstrip("/")
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            "  <sitemap>\n"
            f"    <loc>{xml_escape(base + '/sitemap-pages.xml')}</loc>\n"
            f"    <lastmod>{now_iso}</lastmod>\n"
            "  </sitemap>\n"
            "  <sitemap>\n"
            f"    <loc>{xml_escape(base + '/sitemap-services.xml')}</loc>\n"
            f"    <lastmod>{now_iso}</lastmod>\n"
            "  </sitemap>\n"
            "</sitemapindex>"
        )

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for entry in entries:
        loc = xml_escape(str(entry["loc"]))
        lastmod = str(entry.get("lastmod") or now_iso)[:10]
        changefreq = xml_escape(str(entry.get("changefreq") or "weekly"))
        priority = f"{float(entry.get('priority', 0.8)):.1f}"
        lines.extend(
            [
                "  <url>",
                f"    <loc>{loc}</loc>",
                f"    <lastmod>{lastmod}</lastmod>",
                f"    <changefreq>{changefreq}</changefreq>",
                f"    <priority>{priority}</priority>",
                "  </url>",
            ]
        )
    lines.append("</urlset>")
    return "\n".join(lines)
