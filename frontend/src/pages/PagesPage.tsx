import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileText,
  Layers,
  Pencil,
  Plus,
  Search,
  Sparkles,
} from 'lucide-react';
import { api, downloadWithAuth } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import type { PageRow } from '../types';
import { KpiCard, LengthPill, LoadingState, Modal, PageIcon, StatusBadge } from '../components/ui';

export function PagesPage() {
  const { selectedWebsiteId, selectedWebsite, notify, workspaceTick } = useWorkspace();
  const { can } = useAuth();
  const navigate = useNavigate();

  const [items, setItems] = useState<PageRow[]>([]);
  const [counts, setCounts] = useState({ all: 0, custom: 0, default: 0, attention: 0 });
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState<'all' | 'custom' | 'default' | 'attention'>('all');
  const [search, setSearch] = useState('');
  const [pageNum, setPageNum] = useState(1);
  const pageSize = 8;
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [addOpen, setAddOpen] = useState(false);
  const [previewPage, setPreviewPage] = useState<PageRow | null>(null);
  const [newPage, setNewPage] = useState({ title: '', subtitle: '', slug: '', page_type: 'service' });
  const [aiModalOpen, setAiModalOpen] = useState(false);
  const [aiBulkLoading, setAiBulkLoading] = useState(false);
  const [aiBulkResult, setAiBulkResult] = useState<any>(null);
  const [appliedPageIds, setAppliedPageIds] = useState<string[]>([]);

  const handleBulkAiRecommend = async () => {
    setAiModalOpen(true);
    setAiBulkLoading(true);
    setAiBulkResult(null);
    setAppliedPageIds([]);
    try {
      const res = await api.post(`/websites/${selectedWebsiteId}/ai-recommend-all`, {
        only_below_score: 100,
        limit: 25,
      });
      setAiBulkResult(res);
    } catch (err: any) {
      setAiBulkResult({ total_processed: 0, total_errors: 1, recommendations: [], errors: [{ page_title: 'Qwen 3 Engine', error: err.message }] });
    } finally {
      setAiBulkLoading(false);
    }
  };

  const applyOneAi = async (rec: any) => {
    try {
      const res = await api.post(`/pages/${rec.page_id}/ai-apply`, {
        meta_title: rec.recommended.meta_title,
        meta_description: rec.recommended.meta_description,
        canonical_url: rec.recommended.canonical_url,
        focus_keyword: rec.recommended.focus_keyword,
        robots_index: rec.recommended.robots_index,
        robots_follow: rec.recommended.robots_follow,
        action: 'publish',
      });
      setAppliedPageIds((prev) => [...prev, rec.page_id]);
      notify(res.status === 'Pending Approval' ? `Submitted "${rec.page_title}" for approval` : `Applied Qwen 3 suggestion to "${rec.page_title}"`);
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const load = useCallback(async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        filter,
        search,
        page_num: String(pageNum),
        page_size: String(pageSize),
      });
      const res = await api.get(`/websites/${selectedWebsiteId}/pages?${qs.toString()}`);
      setItems(res.items);
      setCounts(res.counts);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  }, [selectedWebsiteId, filter, search, pageNum]);

  useEffect(() => {
    load();
  }, [load, workspaceTick]);

  const handleAddPage = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/websites/${selectedWebsiteId}/pages`, newPage);
      notify(`Page "${newPage.title}" added successfully`);
      setAddOpen(false);
      setNewPage({ title: '', subtitle: '', slug: '', page_type: 'service' });
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleBulk = async (action: string) => {
    if (!selectedIds.length) return;
    try {
      await api.post(`/websites/${selectedWebsiteId}/pages/bulk`, { page_ids: selectedIds, action });
      notify(`Updated ${selectedIds.length} page(s)`);
      setSelectedIds([]);
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const customPct = counts.all ? Math.round((counts.custom / counts.all) * 100) : 0;
  const defaultPct = counts.all ? 100 - customPct : 0;

  return (
    <div className="space-y-5">
      {/* 4 KPI cards matching Screenshot 2 */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard tint="purple" icon={<Layers className="w-5 h-5" />} label="Total Pages" value={counts.all} />
        <KpiCard
          tint="green"
          icon={<CheckCircle2 className="w-5 h-5" />}
          label="Custom SEO"
          value={
            <span>
              {counts.custom} <span className="text-sm font-semibold text-slate-500">({customPct}%)</span>
            </span>
          }
        />
        <KpiCard
          tint="blue"
          icon={<FileText className="w-5 h-5" />}
          label="Default SEO"
          value={
            <span>
              {counts.default} <span className="text-sm font-semibold text-slate-500">({defaultPct}%)</span>
            </span>
          }
        />
        <KpiCard
          tint="amber"
          icon={<AlertTriangle className="w-5 h-5" />}
          label="Pages Needing Attention"
          value={counts.attention}
        />
      </div>

      {/* Main Table Card */}
      <div className="zhar-card overflow-hidden">
        {/* Tabs + Search + Add Page */}
        <div className="p-4 lg:p-5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1 overflow-x-auto">
            {[
              { id: 'all', label: `All Pages (${counts.all})` },
              { id: 'custom', label: `Custom SEO (${counts.custom})` },
              { id: 'default', label: `Default SEO (${counts.default})` },
              { id: 'attention', label: `Needs Attention (${counts.attention})` },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => {
                  setFilter(tab.id as any);
                  setPageNum(1);
                }}
                className={`px-3.5 py-2 text-xs sm:text-sm font-semibold whitespace-nowrap border-b-2 transition-colors ${
                  filter === tab.id
                    ? 'border-brand-600 text-brand-700'
                    : 'border-transparent text-slate-500 hover:text-slate-800'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center gap-2.5 w-full xl:w-auto">
            <div className="relative flex-1 sm:flex-initial sm:w-64 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPageNum(1);
                }}
                placeholder="Search pages or URL..."
                className="zhar-input pl-10 pr-3 py-2 w-full text-xs sm:text-sm"
              />
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {can('edit_page_seo') && (
                <button
                  onClick={handleBulkAiRecommend}
                  className="btn-outline-purple py-2 px-3 text-xs sm:text-sm whitespace-nowrap"
                >
                  <Sparkles className="w-4 h-4" /> AI / Smart Optimize
                </button>
              )}
              <button
                onClick={() =>
                  downloadWithAuth(
                    `/websites/${selectedWebsiteId}/pages/export`,
                    `${selectedWebsite?.name || 'site'}_pages.csv`
                  )
                }
                className="btn-outline py-2 px-3 text-xs sm:text-sm whitespace-nowrap"
              >
                <Download className="w-4 h-4" /> Export
              </button>
              {can('edit_page_seo') && (
                <button onClick={() => setAddOpen(true)} className="btn-primary py-2 px-3.5 text-xs sm:text-sm whitespace-nowrap">
                  <Plus className="w-4 h-4" /> Add Page
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Bulk action toolbar */}
        {selectedIds.length > 0 && can('edit_page_seo') && (
          <div className="px-5 py-2.5 bg-brand-50/70 border-b border-brand-100 flex flex-wrap items-center gap-3 text-xs">
            <span className="font-bold text-brand-800">{selectedIds.length} selected</span>
            <button onClick={() => handleBulk('set_index')} className="btn-outline py-1 px-2.5 text-xs">Set Index</button>
            <button onClick={() => handleBulk('set_noindex')} className="btn-outline py-1 px-2.5 text-xs">Set Noindex</button>
            <button onClick={() => handleBulk('set_default')} className="btn-outline py-1 px-2.5 text-xs">Reset to Default</button>
            <button onClick={() => handleBulk('include_sitemap')} className="btn-outline py-1 px-2.5 text-xs">Include in Sitemap</button>
            <button onClick={() => handleBulk('exclude_sitemap')} className="btn-outline py-1 px-2.5 text-xs">Exclude Sitemap</button>
          </div>
        )}

        {loading ? (
          <div className="p-8">
            <LoadingState label="Loading pages..." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase tracking-wide text-slate-500">
                  <th className="py-3 pl-5 pr-2 w-10">
                    <input
                      type="checkbox"
                      checked={items.length > 0 && selectedIds.length === items.length}
                      onChange={(e) => setSelectedIds(e.target.checked ? items.map((i) => i.id) : [])}
                      className="rounded border-slate-300"
                    />
                  </th>
                  <th className="py-3 px-3">Page Title</th>
                  <th className="py-3 px-3">URL (Slug)</th>
                  <th className="py-3 px-3">SEO Status</th>
                  <th className="py-3 px-3 text-center">Meta Title Length</th>
                  <th className="py-3 px-3 text-center">Meta Description Length</th>
                  <th className="py-3 px-3">Last Updated</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {items.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3.5 pl-5 pr-2">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(row.id)}
                        onChange={(e) =>
                          setSelectedIds((prev) =>
                            e.target.checked ? [...prev, row.id] : prev.filter((id) => id !== row.id)
                          )
                        }
                        className="rounded border-slate-300"
                      />
                    </td>
                    <td className="py-3.5 px-3">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
                          <PageIcon name={row.icon} />
                        </div>
                        <div className="min-w-0">
                          <button
                            onClick={() => navigate(`/pages/${row.id}/edit`)}
                            className="font-bold text-slate-900 hover:text-brand-600 text-left truncate block"
                          >
                            {row.title}
                          </button>
                          <div className="text-[11px] text-slate-500 truncate">{row.subtitle || row.page_type}</div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5 px-3 font-mono text-xs text-slate-600">{row.slug}</td>
                    <td className="py-3.5 px-3">
                      <StatusBadge
                        status={row.use_custom ? 'Custom' : 'Default'}
                        icon={row.use_custom ? <CheckCircle2 className="w-3 h-3" /> : <Layers className="w-3 h-3" />}
                      />
                    </td>
                    <td className="py-3.5 px-3 text-center">
                      <LengthPill len={row.title_length} min={30} max={60} />
                    </td>
                    <td className="py-3.5 px-3 text-center">
                      <LengthPill len={row.description_length} min={110} max={160} />
                    </td>
                    <td className="py-3.5 px-3 text-xs text-slate-500 whitespace-nowrap">
                      {row.updated_at
                        ? new Date(row.updated_at).toLocaleDateString('en-US', {
                            month: 'short',
                            day: 'numeric',
                            year: 'numeric',
                          })
                        : '—'}
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => navigate(`/pages/${row.id}/edit`)}
                          title="Edit Page SEO"
                          className="p-1.5 rounded-lg bg-brand-50 text-brand-700 hover:bg-brand-100 transition-colors"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => setPreviewPage(row)}
                          title="Search Preview"
                          className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 transition-colors"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        <div className="px-5 py-3.5 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span>
            Showing {(pageNum - 1) * pageSize + 1} – {Math.min(pageNum * pageSize, total)} of {total} pages
          </span>
          <div className="flex items-center gap-1.5">
            <button
              disabled={pageNum <= 1}
              onClick={() => setPageNum((p) => p - 1)}
              className="w-8 h-8 rounded-lg border border-slate-200 flex items-center justify-center disabled:opacity-40 hover:bg-slate-50"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            {Array.from({ length: totalPages }, (_, i) => i + 1).map((p) => (
              <button
                key={p}
                onClick={() => setPageNum(p)}
                className={`w-8 h-8 rounded-lg text-xs font-bold transition-colors ${
                  p === pageNum ? 'bg-brand-600 text-white' : 'border border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                {p}
              </button>
            ))}
            <button
              disabled={pageNum >= totalPages}
              onClick={() => setPageNum((p) => p + 1)}
              className="w-8 h-8 rounded-lg border border-slate-200 flex items-center justify-center disabled:opacity-40 hover:bg-slate-50"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Add Page Modal */}
      <Modal open={addOpen} title="Add New Page" subtitle="Register a page under this website workspace." onClose={() => setAddOpen(false)}>
        <form onSubmit={handleAddPage} className="space-y-4">
          <div>
            <label className="zhar-label">Page Title *</label>
            <input required value={newPage.title} onChange={(e) => setNewPage({ ...newPage, title: e.target.value })} className="zhar-input" placeholder="e.g., AI Automation Services" />
          </div>
          <div>
            <label className="zhar-label">URL Slug *</label>
            <input required value={newPage.slug} onChange={(e) => setNewPage({ ...newPage, slug: e.target.value })} className="zhar-input font-mono text-xs" placeholder="/ai-automation" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="zhar-label">Page Type</label>
              <select value={newPage.page_type} onChange={(e) => setNewPage({ ...newPage, page_type: e.target.value })} className="zhar-input">
                <option value="page">Page</option>
                <option value="service">Service</option>
                <option value="product">Product</option>
                <option value="blog">Blog</option>
                <option value="landing">Landing</option>
                <option value="legal">Legal</option>
              </select>
            </div>
            <div>
              <label className="zhar-label">Subtitle</label>
              <input value={newPage.subtitle} onChange={(e) => setNewPage({ ...newPage, subtitle: e.target.value })} className="zhar-input" placeholder="Short summary" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAddOpen(false)} className="btn-outline">Cancel</button>
            <button type="submit" className="btn-primary">Create Page</button>
          </div>
        </form>
      </Modal>

      {/* Qwen 3 Bulk Recommendations Modal */}
      <Modal
        open={aiModalOpen}
        title="SEO Recommendations (All Pages)"
        subtitle="Powered by your active engine in Settings (Built-in Optimizer or Cloud LLM). Apply suggestions or keep your own content."
        onClose={() => setAiModalOpen(false)}
        maxWidth="max-w-3xl"
      >
        {aiBulkLoading ? (
          <LoadingState label="Asking Qwen 3 to analyze all pages..." />
        ) : (
          <div className="space-y-4">
            {aiBulkResult?.errors?.length > 0 && (
              <div className="rounded-xl bg-red-50 border border-red-200 p-3.5 text-xs text-red-700 space-y-1">
                <div className="font-bold">Could not complete all AI recommendations:</div>
                {aiBulkResult.errors.map((e: any, idx: number) => (
                  <div key={idx}><strong>{e.page_title}:</strong> {e.error}</div>
                ))}
                <div className="pt-1 text-red-600">
                  Tip: Configure Ollama (local), Alibaba DashScope, or OpenRouter in <strong>Settings → AI Recommendation Engine (Qwen 3)</strong>.
                </div>
              </div>
            )}

            {(aiBulkResult?.recommendations || []).map((rec: any) => {
              const applied = appliedPageIds.includes(rec.page_id);
              return (
                <div key={rec.page_id} className="rounded-xl border border-slate-200 p-4 space-y-2.5 bg-white">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="text-sm font-extrabold text-slate-900">{rec.page_title}</div>
                      <div className="text-[11px] font-mono text-slate-500">{rec.slug}</div>
                    </div>
                    <div className="flex items-center gap-2 text-xs font-bold">
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">{rec.current.score}/100</span>
                      <span className="text-slate-400">→</span>
                      <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700">
                        {rec.recommended.score}/100 {rec.score_gain > 0 ? `(+${rec.score_gain})` : ''}
                      </span>
                    </div>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-[11px]">
                    <div className="rounded-lg bg-slate-50 p-2.5">
                      <div className="font-bold text-slate-500 uppercase text-[10px]">Current</div>
                      <div className="font-semibold text-slate-800 mt-0.5">{rec.current.meta_title || '—'}</div>
                      <div className="text-slate-600 mt-0.5 line-clamp-2">{rec.current.meta_description || '—'}</div>
                    </div>
                    <div className="rounded-lg bg-emerald-50/50 border border-emerald-200/70 p-2.5">
                      <div className="font-bold text-emerald-700 uppercase text-[10px]">Qwen 3 Suggested</div>
                      <div className="font-semibold text-slate-900 mt-0.5">{rec.recommended.meta_title}</div>
                      <div className="text-slate-700 mt-0.5 line-clamp-2">{rec.recommended.meta_description}</div>
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-2 pt-1">
                    <span className="text-[11px] text-slate-500">{rec.rationale}</span>
                    {applied ? (
                      <StatusBadge status="Applied" icon={<CheckCircle2 className="w-3 h-3" />} />
                    ) : (
                      <button onClick={() => applyOneAi(rec)} className="btn-primary py-1.5 px-3 text-xs shrink-0">
                        Use AI Content
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Modal>

      {/* Google Search Preview Modal */}
      <Modal open={!!previewPage} title="Search Result Preview" onClose={() => setPreviewPage(null)}>
        {previewPage && (
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-200 p-4 bg-white">
              <div className="text-xs text-slate-500 mb-1 truncate">{previewPage.url}</div>
              <div className="text-lg font-medium text-[#1a0dab] hover:underline leading-snug">
                {previewPage.meta_title}
              </div>
              <p className="text-sm text-slate-600 mt-1 line-clamp-2">{previewPage.meta_description}</p>
            </div>
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>SEO Score: <strong className="text-slate-900">{previewPage.seo_score}/100</strong></span>
              <button onClick={() => navigate(`/pages/${previewPage.id}/edit`)} className="btn-primary py-1.5 px-3 text-xs">
                Open Editor
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
