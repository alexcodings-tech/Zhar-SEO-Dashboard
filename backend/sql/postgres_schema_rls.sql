-- ============================================================================
-- ZHAR SEO Management Platform - Production PostgreSQL Schema & RLS Policies
-- ============================================================================
-- Run against PostgreSQL 15+ after database creation.
-- Every website-scoped table carries website_id and enforces Row-Level Security
-- keyed on app.current_user_id and app.is_super_admin set per transaction.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Helper function for RLS website access checks
CREATE OR REPLACE FUNCTION app_has_website_access(target_website_id VARCHAR(36))
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
  SELECT COALESCE(current_setting('app.is_super_admin', true), 'false') = 'true'
     OR EXISTS (
       SELECT 1
       FROM website_members wm
       WHERE wm.website_id = target_website_id
         AND wm.user_id = NULLIF(current_setting('app.current_user_id', true), '')
     );
$$;

-- Apply RLS to all multi-tenant website-scoped tables (created by Alembic migrations)
DO $$
DECLARE
  tbl TEXT;
  scoped_tables TEXT[] := ARRAY[
    'integrations',
    'global_seo_settings',
    'pages',
    'page_seo',
    'social_metadata',
    'schema_configs',
    'redirects',
    'robots_versions',
    'sitemaps',
    'seo_audits',
    'seo_issues',
    'audit_schedules',
    'publishing_jobs',
    'change_history',
    'search_metrics'
  ];
BEGIN
  FOREACH tbl IN ARRAY scoped_tables LOOP
    EXECUTE format('ALTER TABLE IF EXISTS %I ENABLE ROW LEVEL SECURITY;', tbl);
    EXECUTE format('ALTER TABLE IF EXISTS %I FORCE ROW LEVEL SECURITY;', tbl);
    EXECUTE format('DROP POLICY IF EXISTS %I_workspace_isolation ON %I;', tbl, tbl);
    EXECUTE format(
      'CREATE POLICY %I_workspace_isolation ON %I USING (app_has_website_access(website_id)) WITH CHECK (app_has_website_access(website_id));',
      tbl, tbl
    );
  END LOOP;
END $$;

-- Protect append-only change_history against UPDATE/DELETE (rollbacks insert new rows)
CREATE OR REPLACE FUNCTION prevent_change_history_mutation()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'change_history is immutable; rollbacks must be recorded as new rows.';
END;
$$;

DROP TRIGGER IF EXISTS trg_change_history_immutable ON change_history;
CREATE TRIGGER trg_change_history_immutable
  BEFORE UPDATE OR DELETE ON change_history
  FOR EACH ROW EXECUTE FUNCTION prevent_change_history_mutation();

-- Useful composite indexes for production scale
CREATE INDEX IF NOT EXISTS ix_pages_website_type ON pages (website_id, page_type);
CREATE INDEX IF NOT EXISTS ix_issues_website_severity ON seo_issues (website_id, severity, resolution_status);
CREATE INDEX IF NOT EXISTS ix_jobs_website_status ON publishing_jobs (website_id, status, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_history_website_created ON change_history (website_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_audits_website_started ON seo_audits (website_id, started_at DESC);
