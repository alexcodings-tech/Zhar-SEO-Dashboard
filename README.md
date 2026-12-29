# ZHAR. SEO Management Platform

Unified multi-website technical and on-page SEO management platform built by **ZHAR Tech** using **FastAPI + SQLAlchemy 2.0 + PostgreSQL (with RLS)** and **React + TypeScript + Tailwind CSS + Recharts**.

## Project Structure

- `backend/` — FastAPI REST API v1, 24+ ORM models, configurable RBAC, Fernet credential vault, CMS connector architecture (`wordpress`, `custom_api`, `shopify`, `nextjs`, `laravel`), SEO audit & weighted scoring engine, version-specific approval & publishing pipeline, immutable change history, seed data, Alembic config, PostgreSQL RLS DDL, and pytest suite.
- `frontend/` — React + TypeScript + Vite + Tailwind app matching all 10 supplied UI/UX reference screens plus Approval Center, Websites Portfolio, CMS Integrations, Team & RBAC Permission Matrix, Change History, and Settings.
- `docs/` — Architecture blueprint & REST API contract reference.

## Quickstart (Local Development)

### 1. Start the Backend (FastAPI — port 8000)

```powershell
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

- Auto-initializes the clean local SQLite database (`backend/zhar_seo.db`) with **zero mocked websites, pages, or fake metrics** — only the 5 system roles, 16 permissions, configurable scoring weights, and the bootstrap Super Admin account (`superadmin@zhar.in` / `Zhar@2026`).
- Register your real website URL and click **Crawl Live** to extract real HTML metadata, `og:*` tags, JSON-LD schemas, `robots.txt`, and `sitemap.xml` directly from the live site.
- Download ready-to-install connector bridge kits (`zhar-seo-bridge.php` for WordPress or `zhar-seo-endpoint.js` for Custom React/Node APIs) from **Integrations** to publish SEO edits live.
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Start the Frontend (Vite — port 5173)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` *(or the next free port printed by Vite if `5173` is busy)*.

## Bootstrap Admin Account

- Email: **`superadmin@zhar.in`**
- Password: **`Zhar@2026`** *(change password via Settings / Forgot Password in production)*

*(Automated tests run with `AUTO_SEED_DEMO_DATA=true` on an isolated temporary SQLite file so the live app database stays 100% free of mocked data.)*

## Production PostgreSQL Setup

1. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/zhar_seo`, a strong `JWT_SECRET_KEY`, and a generated Fernet `CREDENTIALS_ENCRYPTION_KEY`.
2. Install `psycopg[binary]` and run migrations / create tables.
3. Apply `backend/sql/postgres_schema_rls.sql` to enable PostgreSQL Row-Level Security policies and the immutable `change_history` trigger.

## Automated Tests

```powershell
python -m pytest backend/tests/test_platform.py -v
```
