export interface UserSummary {
  id: string;
  name: string;
  email: string;
  status: string;
  avatar_color: string;
  roles: string[];
  permissions: string[];
  notification_preferences: Record<string, any>;
  last_login_at?: string | null;
}

export interface WebsiteSummary {
  id: string;
  name: string;
  domain: string;
  logo_url: string;
  platform: string;
  status: string;
  integration_method: string;
  verification_status: string;
  verification_token?: string;
  default_language: string;
  timezone: string;
  publishing_mode: 'direct' | 'approval_required';
  gsc_connected: boolean;
  gsc_property: string;
  seo_score: number;
  open_issues: number;
  critical_issues: number;
  page_count: number;
  pending_approvals: number;
  role_name: string;
  active_connector: string | null;
  connector_status: string;
  capabilities: Record<string, boolean>;
  permissions?: string[];
  created_at?: string;
}

export interface OverviewData {
  website: WebsiteSummary;
  seo_score: number;
  score_classification: string;
  total_pages: number;
  optimized_pages: number;
  needs_attention: number;
  issues_found: number;
  critical_issues: number;
  warnings_count: number;
  sitemap_urls: number;
  sitemap_status: string;
  pending_approvals: number;
  indexing: {
    indexed: number;
    not_indexed: number;
    excluded: number;
    source: string;
  };
  performance: {
    source: string;
    gsc_connected: boolean;
    total_clicks: number;
    total_impressions: number;
    series: { date: string; clicks: number; impressions: number; ctr: number; position: number }[];
  };
  page_status_breakdown: {
    optimized: number;
    not_optimized: number;
    total: number;
  };
  top_issues: {
    issue_type: string;
    title: string;
    description: string;
    severity: string;
    count: number;
    recommendation: string;
  }[];
  recent_activity: {
    id: string;
    action: string;
    detail: string;
    user_name: string;
    status: string;
    created_at: string;
  }[];
}

export interface PageRow {
  id: string;
  website_id: string;
  title: string;
  subtitle: string;
  slug: string;
  url: string;
  page_type: string;
  icon: string;
  status: string;
  use_custom: boolean;
  meta_title: string;
  meta_description: string;
  title_length: number;
  description_length: number;
  canonical_url: string;
  robots_index: boolean;
  robots_follow: boolean;
  indexed_status: string;
  seo_score: number;
  score_classification: string;
  needs_attention: boolean;
  has_draft: boolean;
  updated_at?: string;
}

export interface HistoryItem {
  id: string;
  user_name: string;
  action: string;
  detail: string;
  entity_type: string;
  entity_id: string;
  entity_label: string;
  old_value: Record<string, any>;
  new_value: Record<string, any>;
  status: string;
  publishing_job_id?: string | null;
  is_rollback: boolean;
  rolled_back_from_id?: string | null;
  can_rollback: boolean;
  created_at: string;
}

export interface PublishingJob {
  id: string;
  website_id: string;
  entity_type: string;
  entity_id: string;
  entity_label: string;
  field_summary: string;
  status: string;
  mode: string;
  previous_value: Record<string, any>;
  proposed_value: Record<string, any>;
  payload_version: number;
  payload_hash: string;
  approved_payload_hash: string | null;
  submitted_by_name: string;
  connector_provider: string;
  attempts: number;
  last_error: string;
  verification_result: string;
  published_at?: string | null;
  created_at: string;
  approvals: {
    id: string;
    reviewer_name: string;
    decision: string;
    comments: string;
    approved_payload_version: number;
    decided_at: string;
  }[];
}

export interface NotificationItem {
  id: string;
  website_id?: string | null;
  category: string;
  severity: string;
  title: string;
  message: string;
  link: string;
  is_read: boolean;
  created_at: string;
}
