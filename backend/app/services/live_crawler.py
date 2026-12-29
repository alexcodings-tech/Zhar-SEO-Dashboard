"""Real live HTTP website crawler & HTML SEO extractor.

Fetches real HTML, robots.txt, and sitemap.xml from a public website URL
using Python stdlib HTMLParser + httpx, with strict SSRF protection blocking
private/loopback/link-local/reserved IP addresses.
"""
from __future__ import annotations

import ipaddress
import json
import re
import socket
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    GlobalSeoSetting,
    Page,
    PageSeo,
    RobotsVersion,
    SchemaConfig,
    Sitemap,
    SitemapUrl,
    SocialMetadata,
    Website,
)
from app.services.seo_scoring import compute_page_seo_score
from app.services.validators import build_sitemap_xml, validate_json_ld, validate_robots_txt

CRAWLER_UA = "ZHAR-SEO-Crawler/1.0 (+https://zhar.in)"


def _is_safe_public_url(url: str) -> tuple[bool, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False, "Only http:// and https:// URLs are allowed."
    host = parsed.hostname
    if not host:
        return False, "Missing hostname."
    if host.lower() in ("localhost", "localhost.localdomain"):
        return False, "Crawling localhost is blocked for security."
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        return False, f"DNS lookup failed for '{host}': {exc}"
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False, f"Blocked non-public IP address ({ip_str}) for security."
    return True, ""


def _normalize_url(url: str) -> str:
    parsed = urlparse(url)
    clean_path = parsed.path or "/"
    return urlunparse((parsed.scheme, parsed.netloc.lower(), clean_path, "", "", ""))


class _SeoHtmlParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.in_title = False
        self.in_ld_json = False
        self.in_skip_text = 0
        self.title_parts: list[str] = []
        self.ld_json_parts: list[str] = []
        self.ld_json_blocks: list[dict[str, Any]] = []
        self.meta_description = ""
        self.meta_robots = ""
        self.canonical_url = ""
        self.og: dict[str, str] = {}
        self.twitter: dict[str, str] = {}
        self.h1_count = 0
        self.h1_text = ""
        self.in_h1 = False
        self.images_total = 0
        self.images_missing_alt = 0
        self.links: list[str] = []
        self.text_words = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr = {k.lower(): (v or "") for k, v in attrs}

        if t == "title":
            self.in_title = True
        elif t == "h1":
            self.h1_count += 1
            self.in_h1 = True
        elif t in ("script", "style", "noscript", "svg"):
            self.in_skip_text += 1
            if t == "script" and "ld+json" in attr.get("type", "").lower():
                self.in_ld_json = True
                self.ld_json_parts = []
        elif t == "meta":
            name = attr.get("name", "").lower()
            prop = attr.get("property", "").lower()
            content = attr.get("content", "").strip()
            if name == "description" and content:
                self.meta_description = content
            elif name == "robots" and content:
                self.meta_robots = content.lower()
            elif prop.startswith("og:") and content:
                self.og[prop] = content
            elif name.startswith("twitter:") and content:
                self.twitter[name] = content
        elif t == "link":
            rel = attr.get("rel", "").lower()
            href = attr.get("href", "").strip()
            if "canonical" in rel and href:
                self.canonical_url = urljoin(self.base_url, href)
        elif t == "img":
            self.images_total += 1
            alt = attr.get("alt")
            if alt is None or alt.strip() == "":
                self.images_missing_alt += 1
        elif t == "a":
            href = attr.get("href", "").strip()
            if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
                self.links.append(urljoin(self.base_url, href))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "h1":
            self.in_h1 = False
        elif t in ("script", "style", "noscript", "svg"):
            if self.in_ld_json and t == "script":
                raw = "".join(self.ld_json_parts).strip()
                if raw:
                    try:
                        parsed = json.loads(raw)
                        if isinstance(parsed, dict):
                            self.ld_json_blocks.append(parsed)
                        elif isinstance(parsed, list):
                            self.ld_json_blocks.extend([b for b in parsed if isinstance(b, dict)])
                    except json.JSONDecodeError:
                        pass
                self.in_ld_json = False
            if self.in_skip_text > 0:
                self.in_skip_text -= 1

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1 and not self.h1_text:
            clean = data.strip()
            if clean:
                self.h1_text = clean[:140]
        if self.in_ld_json:
            self.ld_json_parts.append(data)
        elif self.in_skip_text == 0:
            words = re.findall(r"\b\w+\b", data)
            self.text_words += len(words)


@dataclass
class CrawlSummary:
    pages_crawled: int = 0
    pages_added: int = 0
    pages_updated: int = 0
    robots_fetched: bool = False
    sitemap_fetched: bool = False
    errors: list[str] = field(default_factory=list)


def crawl_and_sync_website(db: Session, website: Website, max_pages: int = 20) -> CrawlSummary:
    """Perform a real HTTP crawl of the website and persist actual extracted SEO data."""
    summary = CrawlSummary()
    base_url = _normalize_url(website.domain)
    safe, reason = _is_safe_public_url(base_url)
    if not safe:
        summary.errors.append(reason)
        return summary

    parsed_base = urlparse(base_url)
    base_host = parsed_base.netloc.lower()
    now = datetime.now(timezone.utc)

    max_pages = max(1, min(max_pages, 100))
    queue: deque[str] = deque([base_url])
    visited: set[str] = set()
    robots_text = ""

    with httpx.Client(
        timeout=10.0,
        follow_redirects=True,
        headers={"User-Agent": CRAWLER_UA, "Accept": "text/html,application/xml,text/plain;q=0.9"},
    ) as client:
        # 1. Fetch real robots.txt
        try:
            robots_url = f"{parsed_base.scheme}://{base_host}/robots.txt"
            r_rob = client.get(robots_url)
            if r_rob.status_code == 200 and r_rob.text.strip():
                robots_text = r_rob.text
                summary.robots_fetched = True
                rv = validate_robots_txt(robots_text)
                existing_versions = db.scalars(
                    select(RobotsVersion).where(RobotsVersion.website_id == website.id)
                ).all()
                next_ver = max((v.version for v in existing_versions), default=0) + 1
                for v in existing_versions:
                    v.is_active = False
                db.add(
                    RobotsVersion(
                        website_id=website.id,
                        content=robots_text,
                        version=next_ver,
                        is_active=True,
                        warnings=rv["warnings"],
                    )
                )
                # Discover sitemap URLs declared in robots.txt
                for line in robots_text.splitlines():
                    if line.lower().startswith("sitemap:"):
                        sm_url = line.split(":", 1)[1].strip()
                        if sm_url:
                            try:
                                r_sm = client.get(sm_url)
                                if r_sm.status_code == 200 and "<loc>" in r_sm.text:
                                    summary.sitemap_fetched = True
                                    for loc in re.findall(r"<loc>(.*?)</loc>", r_sm.text, re.IGNORECASE)[:max_pages]:
                                        nloc = _normalize_url(loc.strip())
                                        if urlparse(nloc).netloc.lower() == base_host and nloc not in queue:
                                            queue.append(nloc)
                            except httpx.HTTPError:
                                pass
        except httpx.HTTPError as exc:
            summary.errors.append(f"Could not fetch robots.txt: {exc}")

        # 2. Try default /sitemap.xml if not found via robots.txt
        if not summary.sitemap_fetched:
            try:
                r_sm = client.get(f"{parsed_base.scheme}://{base_host}/sitemap.xml")
                if r_sm.status_code == 200 and "<loc>" in r_sm.text:
                    summary.sitemap_fetched = True
                    for loc in re.findall(r"<loc>(.*?)</loc>", r_sm.text, re.IGNORECASE)[:max_pages]:
                        nloc = _normalize_url(loc.strip())
                        if urlparse(nloc).netloc.lower() == base_host and nloc not in queue:
                            queue.append(nloc)
            except httpx.HTTPError:
                pass

        # 3. Crawl real HTML pages up to max_pages
        global_cfg = db.scalar(select(GlobalSeoSetting).where(GlobalSeoSetting.website_id == website.id))
        sitemap = db.scalar(select(Sitemap).where(Sitemap.website_id == website.id))
        if not sitemap:
            sitemap = Sitemap(website_id=website.id, sitemap_url=f"{parsed_base.scheme}://{base_host}/sitemap.xml")
            db.add(sitemap)
            db.flush()

        while queue and summary.pages_crawled < max_pages:
            target = queue.popleft()
            if target in visited:
                continue
            visited.add(target)

            # Skip obvious binary / asset extensions
            if re.search(r"\.(jpg|jpeg|png|gif|webp|svg|pdf|zip|css|js|ico|woff2?|mp4|xml|json)$", urlparse(target).path, re.I):
                continue

            ok, why = _is_safe_public_url(target)
            if not ok:
                summary.errors.append(f"{target}: {why}")
                continue

            try:
                resp = client.get(target)
            except httpx.HTTPError as exc:
                summary.errors.append(f"{target}: {exc}")
                continue

            ctype = resp.headers.get("content-type", "").lower()
            if "text/html" not in ctype and resp.status_code < 400:
                continue

            summary.pages_crawled += 1
            final_url = _normalize_url(str(resp.url))
            parsed_final = urlparse(final_url)
            slug = parsed_final.path or "/"
            is_https = parsed_final.scheme == "https"

            parser = _SeoHtmlParser(final_url)
            try:
                parser.feed(resp.text)
            except Exception:
                pass

            meta_title = " ".join(parser.title_parts).strip()
            meta_desc = parser.meta_description.strip()
            canonical = parser.canonical_url.strip() or final_url
            robots_index = "noindex" not in parser.meta_robots
            robots_follow = "nofollow" not in parser.meta_robots
            page_title = parser.h1_text or meta_title or slug.strip("/").replace("-", " ").title() or "Home"

            # Enqueue same-host internal links
            for link in parser.links:
                nlink = _normalize_url(link)
                lp = urlparse(nlink)
                if lp.netloc.lower() == base_host and nlink not in visited and len(queue) < max_pages * 3:
                    queue.append(nlink)

            # Populate Global SEO defaults from homepage on first crawl
            if slug == "/" and global_cfg and not global_cfg.default_title:
                global_cfg.default_title = meta_title[:255]
                global_cfg.default_description = meta_desc
                global_cfg.default_canonical_url = canonical
                global_cfg.default_og_title = parser.og.get("og:title", meta_title)[:255]
                global_cfg.default_og_description = parser.og.get("og:description", meta_desc)
                global_cfg.default_og_image = parser.og.get("og:image", "")
                if parser.ld_json_blocks:
                    global_cfg.default_schema_json = parser.ld_json_blocks[0]
                    global_cfg.default_schema_type = str(parser.ld_json_blocks[0].get("@type", "Organization"))

            has_schema = len(parser.ld_json_blocks) > 0
            score_info = compute_page_seo_score(
                meta_title=meta_title,
                meta_description=meta_desc,
                canonical_url=canonical,
                robots_index=robots_index,
                robots_follow=robots_follow,
                has_schema=has_schema,
                h1_count=parser.h1_count,
                images_missing_alt=parser.images_missing_alt,
                broken_links_count=0,
                http_status=resp.status_code,
                is_https=is_https,
            )

            existing_page = db.scalar(
                select(Page).where(Page.website_id == website.id, Page.slug == slug)
            )
            page_type = "home" if slug == "/" else ("blog" if "/blog" in slug else "legal" if any(k in slug for k in ("privacy", "terms", "policy")) else "page")
            if existing_page:
                existing_page.title = page_title[:200]
                existing_page.url = final_url
                existing_page.word_count = parser.text_words
                existing_page.h1_count = parser.h1_count
                existing_page.images_total = parser.images_total
                existing_page.images_missing_alt = parser.images_missing_alt
                existing_page.http_status = resp.status_code
                existing_page.is_https = is_https
                existing_page.seo_score = score_info["score"]
                existing_page.indexed_status = "Unknown" if not website.gsc_connected else existing_page.indexed_status
                existing_page.indexing_source = "crawler_estimate"
                existing_page.last_crawled_at = now
                page = existing_page
                summary.pages_updated += 1
            else:
                page = Page(
                    website_id=website.id,
                    title=page_title[:200],
                    subtitle=f"HTTP {resp.status_code} · {parser.text_words} words",
                    slug=slug,
                    url=final_url,
                    page_type=page_type,
                    icon="home" if slug == "/" else "file-text",
                    status="Active",
                    word_count=parser.text_words,
                    h1_count=parser.h1_count,
                    images_total=parser.images_total,
                    images_missing_alt=parser.images_missing_alt,
                    broken_links_count=0,
                    http_status=resp.status_code,
                    is_https=is_https,
                    indexed_status="Unknown",
                    indexing_source="crawler_estimate",
                    seo_score=score_info["score"],
                    last_crawled_at=now,
                )
                db.add(page)
                db.flush()
                summary.pages_added += 1

            # Upsert real PageSeo
            p_seo = db.scalar(select(PageSeo).where(PageSeo.page_id == page.id))
            if not p_seo:
                p_seo = PageSeo(website_id=website.id, page_id=page.id)
                db.add(p_seo)
            p_seo.use_custom = bool(meta_title or meta_desc)
            p_seo.meta_title = meta_title[:255]
            p_seo.meta_description = meta_desc
            p_seo.canonical_url = canonical
            p_seo.robots_index = robots_index
            p_seo.robots_follow = robots_follow

            # Upsert real SocialMetadata
            soc = db.scalar(select(SocialMetadata).where(SocialMetadata.page_id == page.id))
            if not soc:
                soc = SocialMetadata(website_id=website.id, page_id=page.id)
                db.add(soc)
            soc.use_custom = bool(parser.og or parser.twitter)
            soc.og_title = parser.og.get("og:title", meta_title)[:255]
            soc.og_description = parser.og.get("og:description", meta_desc)
            soc.og_image = parser.og.get("og:image", "")
            soc.og_type = parser.og.get("og:type", "website")
            soc.og_url = parser.og.get("og:url", final_url)
            soc.twitter_card = parser.twitter.get("twitter:card", "summary_large_image")
            soc.twitter_title = parser.twitter.get("twitter:title", soc.og_title)[:255]
            soc.twitter_description = parser.twitter.get("twitter:description", soc.og_description)
            soc.twitter_image = parser.twitter.get("twitter:image", soc.og_image)

            # Save first real JSON-LD block discovered
            if parser.ld_json_blocks:
                block = parser.ld_json_blocks[0]
                val = validate_json_ld(block)
                sc = db.scalar(select(SchemaConfig).where(SchemaConfig.page_id == page.id))
                if not sc:
                    sc = SchemaConfig(website_id=website.id, page_id=page.id)
                    db.add(sc)
                sc.mode = "custom"
                sc.schema_type = str(block.get("@type", "WebPage"))
                sc.json_ld = block
                sc.is_valid = val["valid"]
                sc.validation_errors = val["errors"]

            # Ensure sitemap URL row exists
            sm_row = db.scalar(
                select(SitemapUrl).where(SitemapUrl.sitemap_id == sitemap.id, SitemapUrl.page_id == page.id)
            )
            if not sm_row:
                db.add(SitemapUrl(sitemap_id=sitemap.id, page_id=page.id, included=robots_index, lastmod=now))

        # Regenerate sitemap XML from real crawled pages
        if summary.pages_crawled > 0:
            db.flush()
            all_pages = db.scalars(select(Page).where(Page.website_id == website.id, Page.status != "Archived")).all()
            entries = [{"loc": p.url, "lastmod": now.strftime("%Y-%m-%d"), "changefreq": "weekly", "priority": 1.0 if p.slug == "/" else 0.8} for p in all_pages]
            xml = build_sitemap_xml(entries, domain=website.domain)
            sitemap.xml_content = xml
            sitemap.file_size_bytes = len(xml.encode("utf-8"))
            sitemap.status = "Active"
            sitemap.generated_at = now
            website.verification_status = "Verified"

    db.flush()
    return summary
