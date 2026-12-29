"""Idempotent seed data creating realistic workspaces matching the ZHAR UI references & UPRD."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.registry import get_connector
from app.core.rbac import ALL_PERMISSIONS, DEFAULT_ROLE_PERMISSIONS, ROLE_DESCRIPTIONS
from app.core.security import (
    compute_payload_hash,
    encrypt_credentials,
    hash_password,
    mask_credentials_summary,
)
from app.models.entities import (
    AuditSchedule,
    ChangeHistory,
    GlobalSeoSetting,
    Integration,
    Notification,
    Page,
    PageSeo,
    Permission,
    PlatformSetting,
    PublishingJob,
    Redirect,
    RobotsVersion,
    Role,
    RolePermission,
    SchemaConfig,
    SearchMetric,
    Sitemap,
    SitemapUrl,
    SocialMetadata,
    User,
    UserRole,
    Website,
    WebsiteMember,
)
from app.services.audit_engine import compute_next_run, run_seo_audit
from app.services.seo_scoring import DEFAULT_SCORING_WEIGHTS, compute_page_seo_score
from app.services.validators import SCHEMA_TEMPLATES, build_sitemap_xml


def seed_core_rbac(db: Session) -> None:
    """Seed ONLY system roles, permissions, default scoring weights, and initial admin account (zero mocked websites or metrics)."""
    if db.scalar(select(Role).limit(1)) is None:
        perm_map: dict[str, Permission] = {}
        for p in ALL_PERMISSIONS:
            perm = Permission(permission_key=p["key"], label=p["label"], category=p["category"])
            db.add(perm)
            perm_map[p["key"]] = perm
        db.flush()

        for role_name, perm_keys in DEFAULT_ROLE_PERMISSIONS.items():
            role = Role(name=role_name, description=ROLE_DESCRIPTIONS.get(role_name, ""), is_system=True)
            db.add(role)
            db.flush()
            for pk in perm_keys:
                if pk in perm_map:
                    db.add(RolePermission(role_id=role.id, permission_id=perm_map[pk].id))

    if db.scalar(select(PlatformSetting).where(PlatformSetting.key == "scoring_weights")) is None:
        db.add(PlatformSetting(key="scoring_weights", value=DEFAULT_SCORING_WEIGHTS))

    if db.scalar(select(User).limit(1)) is None:
        sa_role = db.scalar(select(Role).where(Role.name == "Super Admin"))
        admin_user = User(
            name="Arjun Krishnan",
            email="superadmin@zhar.in",
            password_hash=hash_password("Zhar@2026"),
            status="Active",
            avatar_color="#6D3BF0",
        )
        db.add(admin_user)
        db.flush()
        if sa_role:
            db.add(UserRole(user_id=admin_user.id, role_id=sa_role.id))

    db.commit()


def seed_database(db: Session) -> None:
    """Seed demo/fixture websites strictly when AUTO_SEED_DEMO_DATA=true (e.g., automated tests)."""
    if db.scalar(select(Website).limit(1)) is not None:
        return

    seed_core_rbac(db)
    now = datetime.now(timezone.utc)

    # Load roles created by seed_core_rbac
    perm_map: dict[str, Permission] = {p.permission_key: p for p in db.scalars(select(Permission)).all()}
    role_map: dict[str, Role] = {r.name: r for r in db.scalars(select(Role)).all()}

    # Ensure demo users for all 5 roles exist
    demo_users_data = [
        ("Arjun Krishnan", "superadmin@zhar.in", "Super Admin", "#6D3BF0"),
        ("Priya Nair", "admin@zhar.in", "Admin", "#7C3AED"),
        ("Karthik Selvam", "manager@zhar.in", "SEO Manager", "#2563EB"),
        ("Meera Ravi", "editor@zhar.in", "Editor", "#059669"),
        ("Vikram Das", "viewer@zhar.in", "Viewer", "#64748B"),
    ]
    user_map: dict[str, User] = {}
    pw_hash = hash_password("Zhar@2026")
    for name, email, role_name, color in demo_users_data:
        existing_u = db.scalar(select(User).where(User.email == email))
        if existing_u:
            user_map[role_name] = existing_u
            continue
        u = User(name=name, email=email, password_hash=pw_hash, status="Active", avatar_color=color)
        db.add(u)
        db.flush()
        db.add(UserRole(user_id=u.id, role_id=role_map[role_name].id))
        user_map[role_name] = u

    # 3. Website A: ZHAR (https://zhar.in/) — Direct Publishing, Custom API / WordPress
    zhar = Website(
        name="ZHAR",
        domain="https://zhar.in/",
        platform="wordpress",
        status="Active",
        integration_method="REST API / custom plugin",
        verification_status="Verified",
        default_language="en-IN",
        timezone="Asia/Kolkata",
        publishing_mode="direct",
        gsc_connected=False,
        gsc_property="sc-domain:zhar.in",
    )
    # 4. Website B: Kongu Nadu Foods — Approval Required, Shopify connector (honest unsupported capabilities!)
    kongu = Website(
        name="Kongu Nadu Foods",
        domain="https://kongunadufoods.com/",
        platform="shopify",
        status="Active",
        integration_method="Admin API / custom app",
        verification_status="Verified",
        default_language="en-IN",
        timezone="Asia/Kolkata",
        publishing_mode="approval_required",
        gsc_connected=False,
        gsc_property="sc-domain:kongunadufoods.com",
    )
    db.add_all([zhar, kongu])
    db.flush()

    # Integrations (credentials encrypted with Fernet; never exposed raw)
    wp_conn = get_connector("wordpress", zhar.domain, {"username": "zhar_bot", "application_password": "xxxx-wp-app-password-9421"})
    db.add(
        Integration(
            website_id=zhar.id,
            provider="wordpress",
            display_name="WordPress (ZHAR Bridge)",
            endpoint_url="https://zhar.in",
            credentials_encrypted=encrypt_credentials({"username": "zhar_bot", "application_password": "wp-app-secret-9421"}),
            credentials_hint=mask_credentials_summary({"username": "zhar_bot", "application_password": "wp-app-secret-9421"}),
            status="Connected",
            mode="sandbox",
            capabilities=wp_conn.capabilities(),
            last_verified_at=now - timedelta(hours=2),
        )
    )
    shop_conn = get_connector("shopify", kongu.domain, {"access_token": "shpat_live_example_7832"})
    db.add(
        Integration(
            website_id=kongu.id,
            provider="shopify",
            display_name="Shopify Admin API",
            endpoint_url="https://kongunadufoods.myshopify.com",
            credentials_encrypted=encrypt_credentials({"access_token": "shpat_live_example_7832"}),
            credentials_hint=mask_credentials_summary({"access_token": "shpat_live_example_7832"}),
            status="Connected",
            mode="sandbox",
            capabilities=shop_conn.capabilities(),
            last_verified_at=now - timedelta(hours=5),
        )
    )

    # Website-scoped RBAC memberships (demonstrating strict isolation!)
    # Admin, SEO Manager, Editor, Viewer -> ZHAR
    db.add(WebsiteMember(website_id=zhar.id, user_id=user_map["Admin"].id, role_id=role_map["Admin"].id))
    db.add(WebsiteMember(website_id=zhar.id, user_id=user_map["SEO Manager"].id, role_id=role_map["SEO Manager"].id))
    db.add(WebsiteMember(website_id=zhar.id, user_id=user_map["Viewer"].id, role_id=role_map["Viewer"].id))
    # Only Admin + SEO Manager on Kongu Nadu Foods (Viewer is NOT on Kongu Nadu Foods — tests cross-site isolation!)
    db.add(WebsiteMember(website_id=kongu.id, user_id=user_map["Admin"].id, role_id=role_map["Admin"].id))
    db.add(WebsiteMember(website_id=kongu.id, user_id=user_map["SEO Manager"].id, role_id=role_map["SEO Manager"].id))

    # Global SEO Settings
    db.add(
        GlobalSeoSetting(
            website_id=zhar.id,
            website_name="ZHAR",
            default_title="ZHAR – Digital Marketing, Shopify & Website Development in Chennai",
            default_description="Grow your business with ZHAR. We offer Shopify development, business website development, SEO, Google Ads, Meta Ads and performance marketing services in Chennai.",
            title_separator="–",
            default_language="en-IN",
            default_canonical_url="https://zhar.in/",
            default_og_title="ZHAR – Digital Growth Partner in Chennai",
            default_og_description="Shopify development, SEO, Google Ads, Meta Ads and performance marketing.",
            default_og_image="https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=1200&h=630&q=80",
            default_schema_type="Organization",
            default_schema_json={
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": "ZHAR",
                "url": "https://zhar.in/",
                "logo": "https://zhar.in/assets/logo.png",
            },
        )
    )
    db.add(
        GlobalSeoSetting(
            website_id=kongu.id,
            website_name="Kongu Nadu Foods",
            default_title="Kongu Nadu Foods – Authentic Traditional Foods Online",
            default_description="Buy farm-fresh organic millets, cold-pressed oils, spice powders, and authentic Kongu Nadu traditional snacks delivered across India.",
            title_separator="–",
            default_language="en-IN",
            default_canonical_url="https://kongunadufoods.com/",
            default_og_title="Kongu Nadu Foods – Authentic Traditional Foods",
            default_og_description="Traditional South Indian foods crafted with pure, traceable ingredients.",
            default_og_image="https://images.unsplash.com/photo-1506368249639-73a05d6f6488?auto=format&fit=crop&w=1200&h=630&q=80",
            default_schema_type="Organization",
            default_schema_json={
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": "Kongu Nadu Foods",
                "url": "https://kongunadufoods.com/",
            },
        )
    )

    # 5. ZHAR pages (24 pages matching Screenshots 1, 2, 5, 6, 8, 10)
    zhar_pages_spec = [
        ("Home", "Main landing page", "/", "home", "home", True, "ZHAR – Digital Marketing & Shopify Agency Chennai | Growth", "Grow your business with ZHAR. We offer Shopify development, SEO, Google Ads, Meta Ads and high-converting websites in Chennai.", True, 0, 0, 920),
        ("Shopify eCommerce", "Shopify development services", "/shopify-ecommerce", "service", "shopping-cart", True, "Shopify eCommerce Development Services in Chennai | ZHAR", "Launch and scale your Shopify store with custom themes, CRO optimization, checkout integration and dedicated support from ZHAR Tech.", True, 0, 0, 860),
        ("Business Website Development", "Website design and development", "/business-website-development", "service", "monitor", False, "", "", True, 1, 0, 740),
        ("Digital Marketing", "Performance marketing services", "/digital-marketing", "service", "megaphone", True, "Digital Marketing Services in Chennai | ZHAR", "Grow your business with result-driven digital marketing services in Chennai. ZHAR offers SEO, Google Ads, Meta Ads, social media marketing and performance campaigns.", True, 0, 0, 1180),
        ("SEO", "Search engine optimization", "/seo", "service", "search", False, "", "", True, 0, 0, 820),
        ("Google Ads", "Google Ads management", "/google-ads", "service", "target", True, "Google Ads Management Agency in Chennai | ZHAR", "Maximize ROAS with data-driven Search, Shopping and Performance Max campaigns managed by certified Google Ads specialists at ZHAR.", True, 0, 0, 690),
        ("Meta Ads", "Facebook & Instagram ads", "/meta-ads", "service", "share", False, "", "", True, 2, 0, 560),
        ("About", "About ZHAR", "/about", "page", "users", False, "", "", True, 0, 0, 480),
        ("Contact", "Get in touch with ZHAR", "/contact", "page", "mail", True, "Contact ZHAR Tech – Digital Marketing Agency in Chennai", "Request a free SEO audit or project consultation from ZHAR Tech in Chennai. Call or message our growth specialists today.", True, 0, 0, 320),
        ("Case Studies", "Client growth stories", "/case-studies", "landing", "award", True, "Client Case Studies & Proven Growth Results | ZHAR Tech", "Explore how ZHAR helped eCommerce and B2B brands scale organic traffic, conversions and revenue across India.", True, 0, 0, 940),
        ("Technical SEO Audit", "Deep crawl & indexing audit", "/services/technical-seo", "service", "wrench", True, "Technical SEO Audit & Core Web Vitals Fixes | ZHAR", "Uncover crawl traps, broken links, schema errors and indexing bottlenecks with our comprehensive technical SEO audits.", True, 0, 0, 790),
        ("Local SEO", "Google Business Profile growth", "/services/local-seo", "service", "map-pin", False, "", "", True, 1, 0, 510),
        ("Conversion Optimization", "Landing page & CRO services", "/services/cro", "service", "trending-up", False, "", "", True, 0, 0, 610),
        ("E-Commerce SEO", "Product & collection SEO", "/services/ecommerce-seo", "service", "bag", True, "eCommerce SEO Services for Shopify & WooCommerce | ZHAR", "Drive high-intent product discovery and organic revenue using structured data, faceted crawl control and category optimization.", True, 0, 0, 880),
        ("Content Marketing", "Editorial & SEO content", "/services/content-marketing", "service", "file-text", False, "", "", True, 0, 0, 640),
        ("UI/UX Design", "Product & web design", "/services/ui-ux-design", "service", "layout", False, "", "", True, 1, 0, 490),
        ("Blog", "SEO & growth insights", "/blog", "blog", "book", False, "", "", True, 0, 0, 710),
        ("Blog: Core Web Vitals 2026", "Performance ranking guide", "/blog/core-web-vitals-2026", "blog", "file-text", False, "", "", True, 0, 1, 1340),
        ("Blog: Shopify SEO Checklist", "Store optimization guide", "/blog/shopify-seo-checklist", "blog", "file-text", False, "", "", True, 0, 0, 1120),
        ("Blog: Schema Markup Guide", "Rich results handbook", "/blog/schema-markup-guide", "blog", "file-text", False, "", "", True, 0, 0, 990),
        ("Pricing", "Growth packages & retainers", "/pricing", "landing", "credit-card", False, "", "", True, 0, 0, 240),
        ("Careers", "Join the ZHAR team", "/careers", "page", "briefcase", False, "", "", True, 0, 0, 210),
        ("Privacy Policy", "Website policy page", "/privacy-policy", "legal", "shield", False, "", "", False, 0, 0, 680),
        ("Terms of Service", "Legal terms & conditions", "/terms-of-service", "legal", "shield", False, "", "", False, 0, 0, 730),
    ]

    zhar_pages: list[Page] = []
    editor_assigned_ids: list[str] = []
    dm_page: Page | None = None
    zhar_sitemap = Sitemap(website_id=zhar.id, sitemap_url="https://zhar.in/sitemap.xml", auto_generate=True, include_only_indexable=True)
    db.add(zhar_sitemap)
    db.flush()

    for idx, (title, sub, slug, ptype, icon, use_custom, mtitle, mdesc, ridx, miss_alt, broken, words) in enumerate(zhar_pages_spec):
        full_url = f"https://zhar.in{slug}" if slug != "/" else "https://zhar.in/"
        score_info = compute_page_seo_score(
            mtitle if use_custom else "ZHAR – Digital Marketing, Shopify & Website Development in Chennai",
            mdesc if use_custom else "Grow your business with ZHAR. We offer Shopify development, business website development, SEO, Google Ads, Meta Ads and performance marketing services in Chennai.",
            full_url, ridx, True, has_schema=True, h1_count=1,
            images_missing_alt=miss_alt, broken_links_count=broken,
        )
        p = Page(
            website_id=zhar.id,
            title=title,
            subtitle=sub,
            slug=slug,
            url=full_url,
            page_type=ptype,
            icon=icon,
            status="Active",
            word_count=words,
            h1_count=1,
            images_total=5,
            images_missing_alt=miss_alt,
            broken_links_count=broken,
            indexed_status="Indexed" if ridx and idx not in (21,) else ("Excluded" if not ridx else "Not Indexed"),
            indexing_source="crawler_estimate",
            seo_score=score_info["score"],
            last_crawled_at=now - timedelta(hours=3),
            created_at=now - timedelta(days=30 - idx),
        )
        db.add(p)
        db.flush()
        db.add(
            PageSeo(
                website_id=zhar.id,
                page_id=p.id,
                use_custom=use_custom,
                meta_title=mtitle,
                meta_description=mdesc,
                canonical_url=full_url,
                robots_index=ridx,
                robots_follow=True,
                focus_keyword=title.lower(),
            )
        )
        db.add(
            SocialMetadata(
                website_id=zhar.id,
                page_id=p.id,
                use_custom=(slug == "/digital-marketing"),
                og_title=mtitle or title,
                og_description=mdesc or sub,
                og_image="https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=1200&h=630&q=80",
                og_image_filename="digital-marketing-og.jpg" if slug == "/digital-marketing" else "zhar-og.jpg",
                og_image_width=1200,
                og_image_height=630,
                og_image_size_kb=256,
                og_type="website",
                og_url=full_url,
                twitter_card="summary_large_image",
                twitter_title=mtitle or title,
                twitter_description=mdesc or sub,
            )
        )
        db.add(SitemapUrl(sitemap_id=zhar_sitemap.id, page_id=p.id, included=ridx, changefreq="weekly", priority=1.0 if slug == "/" else 0.8))
        zhar_pages.append(p)
        if slug in ("/", "/digital-marketing", "/seo"):
            editor_assigned_ids.append(p.id)
        if slug == "/digital-marketing":
            dm_page = p

    # Editor scoped ONLY to 3 assigned pages of ZHAR (UPRD 3.1 example!)
    db.add(
        WebsiteMember(
            website_id=zhar.id,
            user_id=user_map["Editor"].id,
            role_id=role_map["Editor"].id,
            assigned_page_ids=editor_assigned_ids,
        )
    )

    # Schemas for ZHAR
    db.add(
        SchemaConfig(
            website_id=zhar.id,
            page_id=None,
            mode="default",
            schema_type="Organization",
            json_ld=SCHEMA_TEMPLATES["Organization"],
            is_valid=True,
        )
    )
    if dm_page:
        db.add(
            SchemaConfig(
                website_id=zhar.id,
                page_id=dm_page.id,
                mode="custom",
                schema_type="Service",
                json_ld=SCHEMA_TEMPLATES["Service"],
                is_valid=True,
            )
        )

    # Generate initial ZHAR sitemap XML
    zhar_xml = build_sitemap_xml(
        [{"loc": p.url, "lastmod": now.strftime("%Y-%m-%d"), "changefreq": "weekly", "priority": 1.0 if p.slug == "/" else 0.8}
         for p in zhar_pages if p.indexed_status != "Excluded"],
        domain=zhar.domain,
    )
    zhar_sitemap.xml_content = zhar_xml
    zhar_sitemap.file_size_bytes = len(zhar_xml.encode("utf-8"))
    zhar_sitemap.generated_at = now - timedelta(hours=2)

    # Robots.txt for ZHAR (matching Screenshot 9)
    zhar_robots = (
        "User-agent: *\n"
        "Disallow: /admin/\n"
        "Disallow: /cart/\n"
        "Disallow: /checkout/\n"
        "Disallow: /account/\n"
        "Disallow: /search/\n\n"
        "Allow: /\n\n"
        "Sitemap: https://zhar.in/sitemap.xml\n"
        "Sitemap: https://zhar.in/sitemap_index.xml\n"
    )
    db.add(RobotsVersion(website_id=zhar.id, content=zhar_robots, version=1, is_active=True, created_by_id=user_map["Admin"].id))

    # 12 Redirects for ZHAR (matching Screenshot 7)
    zhar_redirects = [
        ("/old-about", "/about-us", 301),
        ("/products/electric-brush", "/collections/electric-toothbrushes", 301),
        ("/blog/seo-tips", "/blog/seo-guide", 301),
        ("/summer-sale", "/offers/summer-sale", 302),
        ("/old-contact", "/contact", 301),
        ("/services/ppc", "/google-ads", 301),
        ("/services/fb-ads", "/meta-ads", 301),
        ("/shopify-dev", "/shopify-ecommerce", 301),
        ("/web-design", "/business-website-development", 301),
        ("/promo-2025", "/pricing", 302),
        ("/agency-info", "/about", 301),
        ("/audit-request", "/contact", 301),
    ]
    for i, (src, dst, code) in enumerate(zhar_redirects):
        db.add(
            Redirect(
                website_id=zhar.id,
                source_url=src,
                destination_url=dst,
                status_code=code,
                is_active=True,
                publish_status="Published",
                created_at=now - timedelta(days=i + 1),
            )
        )

    # 6. Website B: Kongu Nadu Foods (8 isolated pages)
    kongu_sitemap = Sitemap(website_id=kongu.id, sitemap_url="https://kongunadufoods.com/sitemap.xml", auto_generate=True)
    db.add(kongu_sitemap)
    db.flush()
    kongu_specs = [
        ("Home", "Organic & traditional food store", "/", "home", "home", True, "Organic Food Products | Kongu Nadu Foods", "Buy authentic Kongu Nadu traditional organic foods, millets, spice powders and cold-pressed oils online across India.", True),
        ("Cold-Pressed Oils", "Wood-pressed pure oils", "/collections/cold-pressed-oils", "product", "shopping-cart", True, "Cold-Pressed Chekku Oils Online | Kongu Nadu Foods", "Shop pure wood-pressed groundnut, sesame and coconut oils made traditionally without heat or chemicals.", True),
        ("Organic Millets", "Farm-sourced heritage grains", "/collections/organic-millets", "product", "bag", True, "Heritage Organic Millets & Grains | Kongu Nadu Foods", "Explore foxtail, little, barnyard and pearl millets directly sourced from Tamil Nadu farmers.", True),
        ("Traditional Snacks", "Handmade South Indian snacks", "/collections/snacks", "product", "shopping-cart", False, "", "", True),
        ("Masala & Spices", "Stone-ground spice blends", "/collections/spices", "product", "shopping-cart", True, "Kongu Traditional Masala Powders | Kongu Nadu Foods", "Aromatic stone-ground sambar, rasam, puliyogare and curry powders with zero preservatives.", True),
        ("About Our Farmers", "Direct sourcing story", "/pages/about", "page", "users", False, "", "", True),
        ("Recipes", "Traditional cooking blog", "/blogs/recipes", "blog", "book", False, "", "", True),
        ("Shipping Policy", "Delivery & returns info", "/policies/shipping", "legal", "shield", False, "", "", False),
    ]
    kongu_home: Page | None = None
    kongu_pages: list[Page] = []
    for idx, (title, sub, slug, ptype, icon, custom, mt, md, ridx) in enumerate(kongu_specs):
        url = f"https://kongunadufoods.com{slug}" if slug != "/" else "https://kongunadufoods.com/"
        p = Page(
            website_id=kongu.id,
            title=title,
            subtitle=sub,
            slug=slug,
            url=url,
            page_type=ptype,
            icon=icon,
            word_count=620,
            h1_count=1,
            images_total=4,
            images_missing_alt=1 if idx == 3 else 0,
            indexed_status="Indexed" if ridx else "Excluded",
            seo_score=90 if custom else 72,
        )
        db.add(p)
        db.flush()
        db.add(PageSeo(website_id=kongu.id, page_id=p.id, use_custom=custom, meta_title=mt, meta_description=md, canonical_url=url, robots_index=ridx, robots_follow=True))
        db.add(SocialMetadata(website_id=kongu.id, page_id=p.id, use_custom=False, og_url=url))
        db.add(SitemapUrl(sitemap_id=kongu_sitemap.id, page_id=p.id, included=ridx))
        kongu_pages.append(p)
        if slug == "/":
            kongu_home = p

    kongu_xml = build_sitemap_xml(
        [{"loc": p.url, "lastmod": now.strftime("%Y-%m-%d")} for p in kongu_pages if p.indexed_status != "Excluded"],
        domain=kongu.domain,
    )
    kongu_sitemap.xml_content = kongu_xml
    kongu_sitemap.file_size_bytes = len(kongu_xml.encode("utf-8"))
    kongu_sitemap.generated_at = now - timedelta(hours=5)
    db.add(RobotsVersion(website_id=kongu.id, content="User-agent: *\nDisallow: /cart\nDisallow: /checkout\nAllow: /\nSitemap: https://kongunadufoods.com/sitemap.xml\n", version=1, is_active=True))
    db.add(Redirect(website_id=kongu.id, source_url="/old-oils", destination_url="/collections/cold-pressed-oils", status_code=301))

    # Pending approval job on Kongu Nadu Foods matching UPRD 6.4 example!
    if kongu_home:
        proposed = {
            "use_custom": True,
            "meta_title": "Buy Organic Food Products Online | Kongu Nadu Foods",
            "meta_description": "Order pure organic millets, cold-pressed oils and authentic Kongu Nadu snacks online with fast India-wide delivery.",
            "canonical_url": "https://kongunadufoods.com/",
            "robots_index": True,
            "robots_follow": True,
        }
        db.add(
            PublishingJob(
                website_id=kongu.id,
                entity_type="page_seo",
                entity_id=kongu_home.id,
                entity_label="Homepage",
                field_summary="Meta title & description update",
                status="Pending Approval",
                mode="approval_required",
                previous_value={
                    "meta_title": "Organic Food Products | Kongu Nadu Foods",
                    "meta_description": "Buy authentic Kongu Nadu traditional organic foods, millets, spice powders and cold-pressed oils online across India.",
                },
                proposed_value=proposed,
                payload_version=2,
                payload_hash=compute_payload_hash(proposed),
                submitted_by_id=user_map["SEO Manager"].id,
                submitted_by_name=user_map["SEO Manager"].name,
                connector_provider="shopify",
            )
        )

    # 30-day illustrative Search Console performance series for both sites (clearly labeled source="sample")
    base_clicks = [1100, 1450, 1280, 1120, 1340, 1850, 1680, 1740, 1980, 2240, 2120, 2050, 2380, 2760, 2520, 2410, 2890, 3150, 3420, 3890]
    for i in range(20):
        day = (now - timedelta(days=19 - i)).strftime("%Y-%m-%d")
        c = base_clicks[i]
        imp = int(c * 2.42)
        db.add(SearchMetric(website_id=zhar.id, metric_date=day, clicks=c, impressions=imp, ctr=round(c / imp * 100, 2), avg_position=round(14.2 - i * 0.18, 1), source="sample"))
        kc = int(c * 0.58)
        kimp = int(kc * 2.65)
        db.add(SearchMetric(website_id=kongu.id, metric_date=day, clicks=kc, impressions=kimp, ctr=round(kc / kimp * 100, 2), avg_position=round(18.5 - i * 0.22, 1), source="sample"))

    # Change History matching Screenshot 1 & 3 (immutable snapshots with rollback support)
    history_seed = [
        (zhar.id, "SEO updated for \"Digital Marketing\"", "Changes on metadata & canonical", "page_seo", dm_page.id if dm_page else "", "Digital Marketing",
         {"meta_title": "Digital Marketing Agency | ZHAR", "meta_description": "Old summary text."},
         {"meta_title": "Digital Marketing Services in Chennai | ZHAR", "meta_description": "Grow your business with result-driven digital marketing services in Chennai."},
         "Published", 0),
        (zhar.id, "Sitemap regenerated (24 URLs)", "Auto-generated sitemap updated", "sitemap", zhar_sitemap.id, "sitemap.xml", {}, {}, "Published", 1),
        (zhar.id, "Added Organization Schema", "Applied to entire website", "schema", "", "Organization", {}, SCHEMA_TEMPLATES["Organization"], "Published", 2),
        (zhar.id, "Created 301 Redirect", "/old-about → /about-us", "redirect", "", "/old-about", {}, {"source_url": "/old-about", "destination_url": "/about-us"}, "Published", 3),
        (zhar.id, "Updated robots.txt", "Blocked /admin/, /cart/", "robots", "", "robots.txt",
         {"content": "User-agent: *\nAllow: /\n"},
         {"content": zhar_robots},
         "Published", 5),
        (zhar.id, "Global SEO settings updated", "Default title & schema configured", "global_seo", "", "ZHAR", {}, {}, "Published", 6),
        (kongu.id, "Submitted metadata draft for Homepage", "Awaiting Admin approval (v2)", "page_seo", kongu_home.id if kongu_home else "", "Homepage", {}, {}, "Pending Approval", 1),
    ]
    for wid, action, detail, etype, eid, elabel, old_v, new_v, st, days_ago in history_seed:
        db.add(
            ChangeHistory(
                website_id=wid,
                user_id=user_map["Admin"].id,
                user_name=user_map["Admin"].name,
                action=action,
                detail=detail,
                entity_type=etype,
                entity_id=eid,
                entity_label=elabel,
                old_value=old_v,
                new_value=new_v,
                status=st,
                can_rollback=bool(old_v),
                created_at=now - timedelta(days=days_ago, hours=2),
            )
        )

    # Audit Schedules
    db.add(
        AuditSchedule(
            website_id=zhar.id,
            audit_type="full",
            frequency="weekly",
            day_of_week="Monday",
            run_time="02:00",
            timezone="Asia/Kolkata",
            cron_expression="0 2 * * 1",
            categories=["Metadata", "Headings", "Images", "Links", "Indexing & Canonical", "Structured Data", "Sitemap & Robots", "Technical SEO"],
            max_urls=500,
            notify_roles=["Admin", "SEO Manager"],
            auto_fix=False,
            enabled=True,
            next_run_at=compute_next_run("weekly", "02:00"),
        )
    )
    db.add(
        AuditSchedule(
            website_id=kongu.id,
            audit_type="full",
            frequency="weekly",
            day_of_week="Monday",
            run_time="02:00",
            timezone="Asia/Kolkata",
            cron_expression="0 2 * * 1",
            categories=["Metadata", "Images", "Links", "Indexing & Canonical", "Technical SEO"],
            max_urls=500,
            notify_roles=["Admin", "SEO Manager"],
            auto_fix=False,
            enabled=True,
            next_run_at=compute_next_run("weekly", "02:00"),
        )
    )

    # Initial Notifications
    db.add_all([
        Notification(
            website_id=kongu.id,
            user_id=user_map["Admin"].id,
            category="approval",
            severity="warning",
            title="Pending Approval: Kongu Nadu Foods Homepage",
            message="Karthik Selvam submitted a meta title & description update (v2) awaiting your review.",
            link="/approvals",
        ),
        Notification(
            website_id=zhar.id,
            user_id=user_map["Admin"].id,
            category="audit",
            severity="info",
            title="ZHAR SEO Audit scheduled",
            message="Next automated weekly crawl runs Monday at 02:00 AM IST.",
            link="/audit",
        ),
    ])

    db.commit()

    # Run real initial audits so dashboard gauges, issues, and diffs reflect persisted engine output!
    run_seo_audit(db, zhar, audit_type="full", trigger="scheduled")
    run_seo_audit(db, kongu, audit_type="full", trigger="scheduled")
    db.commit()
