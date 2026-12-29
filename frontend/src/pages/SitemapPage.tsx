import React, { useCallback, useEffect, useState } from 'react';
import {
  Ban,
  Calendar,
  CheckCircle2,
  Code2,
  Database,
  Download,
  FileSpreadsheet,
  Info,
  Link2,
  RefreshCw,
  Search,
} from 'lucide-react';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import { KpiCard, LoadingState, PageIcon, StatusBadge } from '../components/ui';

export function SitemapPage() {
  const { selectedWebsiteId, selectedWebsite, notify, bumpWorkspace } = useWorkspace();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [regenLoading, setRegenLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<'all' | 'included' | 'excluded'>('all');

  const load = useCallback(async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const res = await api.get(`/websites/${selectedWebsiteId}/sitemap`);
      setData(res);
    } finally {
      setLoading(false);
    }
  }, [selectedWebsiteId]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleSetting = async (key: string, val: boolean) => {
    try {
      await api.put(`/websites/${selectedWebsiteId}/sitemap/settings`, { [key]: val });
      notify('Sitemap settings updated & regenerated');
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const toggleUrl = async (pageId: string, included: boolean) => {
    try {
      await api.put(`/websites/${selectedWebsiteId}/sitemap/urls`, { page_id: pageId, included });
      notify(included ? 'Page included in sitemap' : 'Page excluded from sitemap');
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const regenerate = async () => {
    setRegenLoading(true);
    try {
      await api.post(`/websites/${selectedWebsiteId}/sitemap/generate`);
      notify('Dynamic XML sitemap regenerated!');
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setRegenLoading(false);
    }
  };

  const downloadXml = () => {
    if (!data?.xml_content) return;
    const blob = new Blob([data.xml_content], { type: 'application/xml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'sitemap.xml';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading || !data) return <LoadingState label="Loading XML Sitemap..." />;

  const unsupported =
    selectedWebsite?.capabilities &&
    Object.keys(selectedWebsite.capabilities).length > 0 &&
    selectedWebsite.capabilities.publish_sitemap === false;

  const filtered = (data.urls || []).filter((u: any) => {
    if (filter === 'included' && !u.included) return false;
    if (filter === 'excluded' && u.included) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return u.title.toLowerCase().includes(q) || u.slug.toLowerCase().includes(q);
    }
    return true;
  });

  const kb = ((data.file_size_bytes || 0) / 1024).toFixed(1);

  return (
    <div className="space-y-5">
      {unsupported && (
        <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs font-medium text-amber-800 flex items-center gap-2">
          <Info className="w-4 h-4 shrink-0" />
          The active connector (<strong>{selectedWebsite?.active_connector}</strong>) manages its sitemap automatically on its CDN. You can preview & download XML here, but direct sitemap pushes are unsupported by its API.
        </div>
      )}

      {/* Top KPI Row matching Screenshot 10 */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard tint="green" icon={<FileSpreadsheet className="w-5 h-5" />} label="Sitemap Status" value={<span className="text-emerald-700">{data.status}</span>} />
        <KpiCard tint="purple" icon={<Link2 className="w-5 h-5" />} label="Total URLs" value={data.counts.total} />
        <KpiCard tint="blue" icon={<CheckCircle2 className="w-5 h-5" />} label="Included in Sitemap" value={data.counts.included} />
        <KpiCard tint="amber" icon={<Ban className="w-5 h-5" />} label="Excluded" value={data.counts.excluded} />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8 space-y-5">
          {/* Sitemap URL Card */}
          <div className="zhar-card p-5">
            <div className="text-sm font-bold text-slate-900 mb-3">Sitemap URL</div>
            <div className="flex flex-wrap gap-2.5 items-center">
              <div className="flex-1 min-w-[220px] rounded-xl bg-brand-50/70 border border-brand-100 px-4 py-2.5 flex items-center gap-2 font-mono text-xs text-brand-700">
                <Link2 className="w-4 h-4 shrink-0" />
                <span className="truncate">{data.sitemap_url}</span>
              </div>
              <button onClick={downloadXml} className="btn-outline-purple py-2.5 text-xs">
                <Download className="w-4 h-4" /> Download XML
              </button>
              <button disabled={regenLoading} onClick={regenerate} className="btn-primary py-2.5 text-xs">
                <RefreshCw className={`w-4 h-4 ${regenLoading ? 'animate-spin' : ''}`} />
                {regenLoading ? 'Regenerating...' : 'Regenerate Sitemap'}
              </button>
            </div>
          </div>

          {/* Sitemap Settings Toggles */}
          <div className="zhar-card p-5">
            <div className="text-sm font-bold text-slate-900">Sitemap Settings</div>
            <p className="text-xs text-slate-500 mb-4">Configure how the sitemap is generated and which pages are included.</p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[
                { key: 'auto_generate', label: 'Auto-generate sitemap', desc: 'Automatically update when pages change' },
                { key: 'include_only_indexable', label: 'Include only indexable', desc: 'Add only pages set to "Index"' },
                { key: 'use_sitemap_index', label: 'Sitemap Index mode', desc: 'Emit sitemap index for large sites' },
              ].map((sw) => (
                <div key={sw.key} className="flex items-start gap-3 p-3 rounded-xl border border-slate-100 bg-slate-50/50">
                  <button
                    type="button"
                    onClick={() => toggleSetting(sw.key, !data[sw.key])}
                    className={`w-10 h-5 rounded-full p-0.5 transition-colors shrink-0 mt-0.5 ${data[sw.key] ? 'bg-brand-600' : 'bg-slate-300'}`}
                  >
                    <div className={`w-4 h-4 rounded-full bg-white shadow transition-transform ${data[sw.key] ? 'translate-x-5' : ''}`} />
                  </button>
                  <div>
                    <div className="text-xs font-bold text-slate-900">{sw.label}</div>
                    <div className="text-[11px] text-slate-500 mt-0.5">{sw.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Page Inclusion Table */}
          <div className="zhar-card overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-sm font-bold text-slate-900">Page Inclusion Management</div>
                <div className="text-xs text-slate-500">Control which pages are included in the XML sitemap.</div>
              </div>
              <div className="flex flex-col sm:flex-row sm:items-center gap-2 w-full sm:w-auto">
                <select value={filter} onChange={(e) => setFilter(e.target.value as any)} className="zhar-input py-2 text-xs w-full sm:w-36 shrink-0">
                  <option value="all">All Pages</option>
                  <option value="included">Included</option>
                  <option value="excluded">Excluded</option>
                </select>
                <div className="relative w-full sm:w-56 min-w-[180px]">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search pages..." className="zhar-input py-2 pl-9 pr-3 text-xs w-full" />
                </div>
              </div>
            </div>
            <div className="overflow-x-auto max-h-[420px]">
              <table className="w-full text-left border-collapse">
                <thead className="sticky top-0 bg-slate-50 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                  <tr>
                    <th className="py-2.5 pl-4">Page Title</th>
                    <th className="py-2.5 px-3">URL (Slug)</th>
                    <th className="py-2.5 px-3">Index Status</th>
                    <th className="py-2.5 px-3 text-center">Include</th>
                    <th className="py-2.5 pr-4 text-right">Last Modified</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {filtered.map((u: any) => (
                    <tr key={u.page_id} className="hover:bg-slate-50/70">
                      <td className="py-3 pl-4">
                        <div className="flex items-center gap-2.5">
                          <div className="w-7 h-7 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center">
                            <PageIcon name={u.icon} className="w-3.5 h-3.5" />
                          </div>
                          <div>
                            <div className="font-bold text-slate-900">{u.title}</div>
                            <div className="text-[10px] text-slate-500">{u.subtitle}</div>
                          </div>
                        </div>
                      </td>
                      <td className="py-3 px-3 font-mono text-slate-600">{u.slug}</td>
                      <td className="py-3 px-3"><StatusBadge status={u.index_status} /></td>
                      <td className="py-3 px-3 text-center">
                        <button
                          onClick={() => toggleUrl(u.page_id, !u.included)}
                          className={`w-10 h-5 rounded-full p-0.5 transition-colors inline-flex items-center ${u.included ? 'bg-brand-600' : 'bg-slate-300'}`}
                        >
                          <span className={`w-4 h-4 rounded-full bg-white shadow transition-transform ${u.included ? 'translate-x-5' : ''}`} />
                        </button>
                      </td>
                      <td className="py-3 pr-4 text-right text-slate-500 whitespace-nowrap">
                        {u.lastmod ? new Date(u.lastmod).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Right Info + Dark XML Preview matching Screenshot 10 */}
        <div className="xl:col-span-4 space-y-5">
          <div className="zhar-card p-5 space-y-3">
            <div className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
              Sitemap Information <Info className="w-4 h-4 text-slate-400" />
            </div>
            <div className="space-y-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-500"><Calendar className="w-4 h-4" /> Last Generated</span>
                <span className="font-semibold text-slate-900">{data.generated_at ? new Date(data.generated_at).toLocaleString() : 'Never'}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-500"><RefreshCw className="w-4 h-4" /> Next Auto Update</span>
                <span className="font-semibold text-slate-900">{data.auto_generate ? 'On content change' : 'Manual'}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-500"><Database className="w-4 h-4" /> File Size</span>
                <span className="font-semibold text-slate-900">{kb} KB</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-500"><Link2 className="w-4 h-4" /> Total URLs</span>
                <span className="font-semibold text-slate-900">{data.counts.included}</span>
              </div>
            </div>
          </div>

          <div className="zhar-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Code2 className="w-4 h-4 text-brand-600" /> Sitemap Preview
            </div>
            <p className="text-xs text-slate-500">A live preview of your sitemap.xml structure.</p>
            <pre className="rounded-xl bg-[#0F172A] text-amber-300 p-4 font-mono text-[11px] leading-relaxed overflow-auto max-h-[340px]">
              {data.xml_content}
            </pre>
            <button onClick={downloadXml} className="btn-outline-purple w-full text-xs">
              <Download className="w-4 h-4" /> Download Full Sitemap (XML)
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
