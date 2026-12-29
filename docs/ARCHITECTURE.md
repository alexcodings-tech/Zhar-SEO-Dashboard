# ZHAR SEO Management Platform — Technical Architecture

## 1. System Topology

```
React 18 + TypeScript + Vite + Tailwind CSS + Recharts
                      │  (REST + JWT Bearer / Refresh)
                      ▼
            FastAPI Application (/api/v1)
  ├── Auth & RBAC Middleware (5 configurable roles + overrides)
  ├── Website Isolation Guard (strict website_id enforcement)
  ├── Domain Services
  │     ├── SEO Scoring Engine (8 weighted, normalized categories)
  │     ├── SEO Audit & Comparison Engine (new / persistent / resolved)
  │     ├── Validators (JSON-LD, Robots.txt, Redirect loops/chains, XML Sitemap)
  │     ├── Publishing & Version-Specific Approval Engine (SHA-256 payload hash)
  │     └── Immutable Change History & Rollback Service
  └── Integration Manager (BaseCMSConnector interface + capability registry)
        ├── WordPressConnector (P0 – REST API / ZHAR Bridge Plugin)
        ├── CustomAPIConnector (P0 – ZHAR SDK + HMAC-SHA256 signing)
        ├── ShopifyConnector   (P0 – Admin API; robots/sitemap flagged unsupported)
        ├── NextJSConnector    (P1 – ISR/Metadata revalidation)
        └── LaravelConnector   (P1 – Sanctum REST API)
                      │
                      ▼
  PostgreSQL 15+ (SQLAlchemy 2.0 + Alembic + RLS policies)
  (SQLite supported seamlessly for local zero-dependency development & tests)
```

## 2. Database Isolation & PostgreSQL RLS

Every website-scoped table carries `website_id` and is protected at **two layers**:
1. **Application layer** (`backend/app/core/deps.py`): `resolve_website_context()` checks membership, role permissions, per-member overrides, and optional Editor `assigned_page_ids` before any read or write.
2. **Database layer** (`backend/sql/postgres_schema_rls.sql`): Transaction-local PostgreSQL settings (`app.current_user_id`, `app.current_website_id`, `app.is_super_admin`) enforce Row-Level Security policies, plus a trigger preventing `UPDATE`/`DELETE` on `change_history`.

## 3. Version-Specific Approval Locking

In `approval_required` workspaces (e.g., `Kongu Nadu Foods`):
- Every `PublishingJob` computes a deterministic `payload_hash = sha256(canonical_json(proposed_value))`.
- Reviewer approval writes `approved_payload_hash = job.payload_hash`.
- Revising a draft (`PUT /api/v1/publishing/jobs/{id}/revise`) increments `payload_version`, recomputes `payload_hash`, clears `approved_payload_hash`, and forces status back to `Pending Approval`.
- Executing a publish job validates `approved_payload_hash == payload_hash` before contacting the connector.

## 4. Credential Security

CMS API credentials are encrypted at rest with **Fernet** symmetric encryption (`backend/app/core/security.py`). Raw secrets are never returned by API endpoints — only masked hints (`credentials_hint`) are sent to the UI.

## 5. Connector Capability Registry

Connectors declare an explicit boolean map across 11 capabilities (`fetch_pages`, `read_metadata`, `update_page_metadata`, `update_global_seo`, `manage_social`, `apply_schema`, `manage_redirects`, `update_robots`, `publish_sitemap`, `verify_publish`, `rollback`). The UI displays warnings when a workspace's active connector (e.g., Shopify) does not support an operation such as direct `robots.txt` writes, and the connector refuses unsupported publishes explicitly with `CAPABILITY_UNSUPPORTED`.

## 6. Scoring & Data Source Separation

The platform keeps three metrics clearly distinguished:
1. **Technical SEO Score**: Calculated deterministically by ZHAR's 8-category weighted audit engine (`Metadata: 20`, `Headings: 10`, `Images: 10`, `Links: 10`, `Indexing & Canonical: 15`, `Structured Data: 10`, `Sitemap & Robots: 10`, `Technical SEO: 15`).
2. **Search Performance**: Clicks, impressions, CTR, and average position from Search Console — explicitly tagged `Sample GSC Data` until live GSC is connected.
3. **Indexing Status**: Explicitly tagged `Crawler Estimate` vs `GSC Verified`.
