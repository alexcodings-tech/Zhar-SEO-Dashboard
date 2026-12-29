import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  Globe,
  Plus,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import { KpiCard, Modal, StatusBadge } from '../components/ui';

export function WebsitesPage() {
  const { websites, selectedWebsiteId, selectWebsite, refreshWebsites, notify } = useWorkspace();
  const { can } = useAuth();
  const navigate = useNavigate();
  const [addOpen, setAddOpen] = useState(false);
  const [crawlAfterCreate, setCrawlAfterCreate] = useState(true);
  const [crawlingId, setCrawlingId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    name: '',
    domain: '',
    platform: 'wordpress',
    integration_method: 'REST API / custom plugin',
    publishing_mode: 'direct',
    default_language: 'en-IN',
    timezone: 'Asia/Kolkata',
  });

  const handleCrawl = async (siteId: string) => {
    setCrawlingId(siteId);
    try {
      const res = await api.post(`/websites/${siteId}/crawl`, { max_pages: 20, run_audit_after: true });
      await refreshWebsites();
      if (res.pages_crawled > 0) {
        notify(`Crawled ${res.pages_crawled} live page(s)! Real audit score: ${res.audit_score}/100`);
      } else {
        notify(res.errors?.[0] || 'No HTML pages fetched from URL.', 'warning');
      }
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setCrawlingId(null);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      const created = await api.post('/websites', form);
      await refreshWebsites();
      selectWebsite(created.id);
      setAddOpen(false);
      setForm({ name: '', domain: '', platform: 'wordpress', integration_method: 'REST API / custom plugin', publishing_mode: 'direct', default_language: 'en-IN', timezone: 'Asia/Kolkata' });
      notify(`Registered workspace "${created.name}"`);
      if (crawlAfterCreate) {
        setCrawlingId(created.id);
        try {
          const res = await api.post(`/websites/${created.id}/crawl`, { max_pages: 15, run_audit_after: true });
          await refreshWebsites();
          if (res.pages_crawled > 0) {
            notify(`Live crawl complete: ${res.pages_crawled} page(s), score ${res.audit_score}/100`);
          } else {
            notify(res.errors?.[0] || 'Website added. Live crawl returned no HTML pages.', 'warning');
          }
        } catch (err: any) {
          notify(`Website added, but live crawl failed: ${err.message}`, 'warning');
        } finally {
          setCrawlingId(null);
        }
      }
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setCreating(false);
    }
  };

  const togglePublishingMode = async (site: any) => {
    const next = site.publishing_mode === 'direct' ? 'approval_required' : 'direct';
    try {
      await api.patch(`/websites/${site.id}`, { publishing_mode: next });
      await refreshWebsites();
      notify(`${site.name} switched to ${next === 'direct' ? 'Direct Publishing' : 'Approval-Required Publishing'}`);
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const verifySite = async (id: string) => {
    try {
      await api.post(`/websites/${id}/verify`);
      await refreshWebsites();
      notify('Website ownership verified!');
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const avgScore = websites.length ? Math.round(websites.reduce((s, w) => s + w.seo_score, 0) / websites.length) : 0;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard tint="purple" icon={<Globe className="w-5 h-5" />} label="Total Websites" value={websites.length} />
        <KpiCard tint="green" icon={<CheckCircle2 className="w-5 h-5" />} label="Average SEO Score" value={`${avgScore}/100`} />
        <KpiCard tint="blue" icon={<ShieldCheck className="w-5 h-5" />} label="Approval-Controlled" value={websites.filter((w) => w.publishing_mode === 'approval_required').length} />
        <KpiCard tint="amber" icon={<CheckCircle2 className="w-5 h-5" />} label="Verified Domains" value={websites.filter((w) => w.verification_status === 'Verified').length} />
      </div>

      <div className="flex justify-between items-center">
        <div className="text-sm font-bold text-slate-800">Authorized Website Workspaces</div>
        {can('add_websites') && (
          <button onClick={() => setAddOpen(true)} className="btn-primary py-2 text-xs sm:text-sm">
            <Plus className="w-4 h-4" /> Register Website
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {websites.map((w) => {
          const isActive = w.id === selectedWebsiteId;
          return (
            <div key={w.id} className={`zhar-card p-6 space-y-4 border-2 transition-all ${isActive ? 'border-brand-400' : 'border-transparent'}`}>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-2xl bg-navy-950 text-white font-extrabold text-lg flex items-center justify-center">
                    {w.name.slice(0, 1).toUpperCase()}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-extrabold text-slate-900">{w.name}</h3>
                      {isActive && <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-brand-100 text-brand-700">Selected</span>}
                    </div>
                    <div className="text-xs font-mono text-slate-500">{w.domain}</div>
                  </div>
                </div>
                <StatusBadge status={w.verification_status} />
              </div>

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="rounded-xl bg-emerald-50/70 p-2.5">
                  <div className="text-lg font-extrabold text-emerald-700">{w.seo_score}</div>
                  <div className="text-[10px] font-semibold text-slate-500">SEO Score</div>
                </div>
                <div className="rounded-xl bg-brand-50/70 p-2.5">
                  <div className="text-lg font-extrabold text-brand-700">{w.page_count}</div>
                  <div className="text-[10px] font-semibold text-slate-500">Pages</div>
                </div>
                <div className="rounded-xl bg-amber-50/70 p-2.5">
                  <div className="text-lg font-extrabold text-amber-700">{w.open_issues}</div>
                  <div className="text-[10px] font-semibold text-slate-500">Open Issues</div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs text-slate-600 border-t border-slate-100 pt-3">
                <div>Platform: <strong className="capitalize text-slate-900">{w.platform.replace('_', ' ')}</strong></div>
                <div>Connector: <strong className="text-slate-900">{w.connector_status}</strong></div>
                <div>Role: <strong className="text-slate-900">{w.role_name}</strong></div>
                <div>
                  Mode:{' '}
                  <strong className={w.publishing_mode === 'approval_required' ? 'text-amber-700' : 'text-emerald-700'}>
                    {w.publishing_mode === 'approval_required' ? 'Approval Required' : 'Direct Publish'}
                  </strong>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={crawlingId === w.id}
                    onClick={() => handleCrawl(w.id)}
                    className="btn-outline-purple py-1.5 px-3 text-xs"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${crawlingId === w.id ? 'animate-spin' : ''}`} />
                    {crawlingId === w.id ? 'Crawling...' : 'Crawl Live'}
                  </button>
                  {w.verification_status !== 'Verified' && can('manage_integrations') && (
                    <button onClick={() => verifySite(w.id)} className="btn-outline py-1.5 px-3 text-xs">
                      Verify
                    </button>
                  )}
                  {can('manage_integrations') && (
                    <button onClick={() => togglePublishingMode(w)} className="btn-outline py-1.5 px-3 text-xs">
                      {w.publishing_mode === 'direct' ? 'Require Approval' : 'Direct Mode'}
                    </button>
                  )}
                </div>
                <button
                  onClick={() => {
                    selectWebsite(w.id);
                    navigate('/');
                  }}
                  className="btn-primary py-1.5 px-3.5 text-xs"
                >
                  Open Workspace <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          );
        })}
      </div>

      <Modal open={addOpen} title="Register New Website Workspace" subtitle="Every website gets its own isolated config, audits, integrations, and publishing rules." onClose={() => setAddOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="zhar-label">Website Name *</label>
            <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="zhar-input" placeholder="e.g., Acme Retail" />
          </div>
          <div>
            <label className="zhar-label">Primary Domain URL *</label>
            <input required value={form.domain} onChange={(e) => setForm({ ...form, domain: e.target.value })} className="zhar-input font-mono text-xs" placeholder="https://example.com/" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="zhar-label">CMS / Platform</label>
              <select value={form.platform} onChange={(e) => setForm({ ...form, platform: e.target.value })} className="zhar-input">
                <option value="wordpress">WordPress</option>
                <option value="shopify">Shopify</option>
                <option value="custom_api">Custom React API</option>
                <option value="nextjs">Next.js</option>
                <option value="laravel">Laravel</option>
              </select>
            </div>
            <div>
              <label className="zhar-label">Publishing Mode</label>
              <select value={form.publishing_mode} onChange={(e) => setForm({ ...form, publishing_mode: e.target.value })} className="zhar-input">
                <option value="direct">Direct Publishing</option>
                <option value="approval_required">Approval Required</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="zhar-label">Default Language</label>
              <input value={form.default_language} onChange={(e) => setForm({ ...form, default_language: e.target.value })} className="zhar-input" />
            </div>
            <div>
              <label className="zhar-label">Audit Timezone</label>
              <input value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })} className="zhar-input" />
            </div>
          </div>
          <label className="flex items-start gap-2.5 p-3 rounded-xl bg-brand-50/60 border border-brand-100 text-xs cursor-pointer">
            <input
              type="checkbox"
              checked={crawlAfterCreate}
              onChange={(e) => setCrawlAfterCreate(e.target.checked)}
              className="mt-0.5 accent-brand-600"
            />
            <span>
              <strong className="text-slate-900">Crawl live website immediately</strong>
              <span className="block text-slate-600 mt-0.5">
                Fetches real HTML meta titles, descriptions, OG tags, JSON-LD, robots.txt, and sitemap.xml from the live domain.
              </span>
            </span>
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAddOpen(false)} className="btn-outline">Cancel</button>
            <button type="submit" disabled={creating} className="btn-primary">{creating ? 'Registering...' : 'Create Workspace'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
