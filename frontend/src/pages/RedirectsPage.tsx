import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CornerUpRight,
  Download,
  Lightbulb,
  Link2,
  Pencil,
  Plus,
  Search,
  Trash2,
  Upload,
} from 'lucide-react';
import { api, downloadWithAuth } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import { KpiCard, LoadingState, Modal, StatusBadge } from '../components/ui';

export function RedirectsPage() {
  const { selectedWebsiteId, notify } = useWorkspace();
  const [items, setItems] = useState<any[]>([]);
  const [counts, setCounts] = useState({ total: 0, r301: 0, r302: 0, r307: 0, r308: 0, active: 0 });
  const [analysis, setAnalysis] = useState<any>({ loops: [], chains: [], duplicates: [], healthy: true });
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('all');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [form, setForm] = useState({ source_url: '', destination_url: '', status_code: 301 });
  const [editItem, setEditItem] = useState<any>(null);

  const load = useCallback(async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const res = await api.get(`/websites/${selectedWebsiteId}/redirects`);
      setItems(res.items);
      setCounts(res.counts);
      setAnalysis(res.analysis);
    } finally {
      setLoading(false);
    }
  }, [selectedWebsiteId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/websites/${selectedWebsiteId}/redirects`, form);
      notify(`Created ${form.status_code} redirect`);
      setForm({ source_url: '', destination_url: '', status_code: 301 });
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleDelete = async (id: string) => {
    await api.delete(`/redirects/${id}`);
    notify('Redirect deleted');
    load();
  };

  const handleBulkDelete = async () => {
    if (!selectedIds.length) return;
    await api.post(`/websites/${selectedWebsiteId}/redirects/bulk-delete`, { ids: selectedIds });
    notify(`Deleted ${selectedIds.length} redirect(s)`);
    setSelectedIds([]);
    load();
  };

  const handleCsvFile = async (file: File | undefined) => {
    if (!file) return;
    const text = await file.text();
    try {
      const res = await api.post(`/websites/${selectedWebsiteId}/redirects/import`, { csv_text: text });
      notify(`Imported ${res.created} redirects (${res.skipped} skipped)`);
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const downloadSampleCsv = () => {
    const sample = 'from_url,to_url,type\n/old-promo,/offers,301\n/temp-page,/new-page,302\n';
    const blob = new Blob([sample], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'redirects-sample.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) return <LoadingState label="Loading URL Redirects..." />;

  const filtered = items.filter((r) => {
    if (typeFilter !== 'all' && String(r.status_code) !== typeFilter) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return r.source_url.toLowerCase().includes(q) || r.destination_url.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="space-y-5">
      {/* KPI Row matching Screenshot 7 */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard tint="purple" icon={<Link2 className="w-5 h-5" />} label="Total Redirects" value={counts.total} />
        <KpiCard tint="green" icon={<CornerUpRight className="w-5 h-5" />} label="301 Redirects" value={counts.r301} />
        <KpiCard tint="amber" icon={<CornerUpRight className="w-5 h-5" />} label="302 Redirects" value={counts.r302} />
        <KpiCard tint="blue" icon={<CheckCircle2 className="w-5 h-5" />} label="Active" value={counts.active} />
        <div className={`rounded-2xl p-4 border flex items-center gap-3 ${analysis.healthy ? 'bg-[#ECFDF3] border-emerald-200/60' : 'bg-red-50 border-red-200'}`}>
          <div className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${analysis.healthy ? 'bg-emerald-100 text-emerald-600' : 'bg-red-100 text-red-600'}`}>
            {analysis.healthy ? <CheckCircle2 className="w-5 h-5" /> : <AlertTriangle className="w-5 h-5" />}
          </div>
          <div>
            <div className={`text-sm font-extrabold ${analysis.healthy ? 'text-emerald-800' : 'text-red-800'}`}>
              {analysis.healthy ? 'Redirects Active' : 'Loops / Chains!'}
            </div>
            <div className="text-[11px] text-slate-600">
              {analysis.healthy ? 'No loops or chains detected.' : `${analysis.loops.length} loop(s), ${analysis.chains.length} chain(s)`}
            </div>
          </div>
        </div>
      </div>

      {/* Main grid matching Screenshot 7 — full width table below so columns never clip */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8 grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Add Redirect Form */}
          <form onSubmit={handleAdd} className="lg:col-span-7 zhar-card p-5 space-y-4">
            <div className="text-base font-extrabold text-slate-900">Add New Redirect</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="zhar-label">From URL (Old URL) *</label>
                <input required value={form.source_url} onChange={(e) => setForm({ ...form, source_url: e.target.value })} placeholder="/old-page" className="zhar-input font-mono text-xs" />
              </div>
              <div>
                <label className="zhar-label">To URL (New URL) *</label>
                <input required value={form.destination_url} onChange={(e) => setForm({ ...form, destination_url: e.target.value })} placeholder="/new-page" className="zhar-input font-mono text-xs" />
              </div>
            </div>
            <div>
              <label className="zhar-label">Redirect Type</label>
              <select value={form.status_code} onChange={(e) => setForm({ ...form, status_code: Number(e.target.value) })} className="zhar-input">
                <option value={301}>301 – Permanent Redirect (Recommended)</option>
                <option value={302}>302 – Temporary Redirect</option>
                <option value={307}>307 – Temporary Redirect (Preserve Method)</option>
                <option value={308}>308 – Permanent Redirect (Preserve Method)</option>
              </select>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setForm({ source_url: '', destination_url: '', status_code: 301 })} className="btn-outline py-2 text-xs">
                Clear
              </button>
              <button type="submit" className="btn-primary py-2 text-xs">
                <Plus className="w-4 h-4" /> Add Redirect
              </button>
            </div>
          </form>

          {/* Bulk CSV Import */}
          <div className="lg:col-span-5 zhar-card p-5 flex flex-col justify-between">
            <div>
              <div className="text-base font-extrabold text-slate-900">Bulk Import Redirects</div>
              <p className="text-xs text-slate-500 mt-0.5">Import multiple redirects at once using a CSV file.</p>
            </div>
            <label className="mt-3 rounded-xl border-2 border-dashed border-brand-200 bg-brand-50/40 p-5 flex flex-col items-center justify-center text-center cursor-pointer hover:bg-brand-50 transition-colors">
              <Upload className="w-6 h-6 text-brand-600 mb-1.5" />
              <span className="text-xs font-bold text-slate-800">Upload CSV File</span>
              <span className="text-[10px] text-slate-500 mt-0.5">from_url,to_url,type (301/302/307/308)</span>
              <input type="file" accept=".csv" className="hidden" onChange={(e) => handleCsvFile(e.target.files?.[0])} />
            </label>
            <div className="mt-3 flex items-center justify-between text-xs">
              <button type="button" onClick={downloadSampleCsv} className="text-brand-600 font-semibold hover:underline inline-flex items-center gap-1">
                <Download className="w-3.5 h-3.5" /> Sample CSV
              </button>
              <button
                type="button"
                onClick={() => downloadWithAuth(`/websites/${selectedWebsiteId}/redirects/export`, 'redirects.csv')}
                className="text-slate-600 font-semibold hover:underline"
              >
                Export All
              </button>
            </div>
          </div>

          {/* Redirects List Table */}
          <div className="lg:col-span-12 zhar-card overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
              <div className="text-base font-extrabold text-slate-900">Redirects List ({filtered.length})</div>
              <div className="flex flex-col sm:flex-row sm:items-center gap-2 w-full sm:w-auto">
                <div className="relative w-full sm:w-56 min-w-[180px]">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by URL..." className="zhar-input py-2 pl-9 pr-3 text-xs w-full" />
                </div>
                <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="zhar-input py-2 text-xs w-full sm:w-28 shrink-0">
                  <option value="all">All Types</option>
                  <option value="301">301</option>
                  <option value="302">302</option>
                  <option value="307">307</option>
                  <option value="308">308</option>
                </select>
                {selectedIds.length > 0 && (
                  <button onClick={handleBulkDelete} className="px-3 py-2 rounded-xl bg-red-50 text-red-700 border border-red-200 text-xs font-semibold whitespace-nowrap">
                    Delete ({selectedIds.length})
                  </button>
                )}
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                    <th className="py-3 pl-4 w-9">
                      <input
                        type="checkbox"
                        checked={filtered.length > 0 && selectedIds.length === filtered.length}
                        onChange={(e) => setSelectedIds(e.target.checked ? filtered.map((r) => r.id) : [])}
                        className="rounded border-slate-300"
                      />
                    </th>
                    <th className="py-3 px-2">From URL</th>
                    <th className="py-3 px-2">To URL</th>
                    <th className="py-3 px-2 text-center">Type</th>
                    <th className="py-3 px-2">Status</th>
                    <th className="py-3 px-2">Created</th>
                    <th className="py-3 pr-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {filtered.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50/70">
                      <td className="py-3 pl-4">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(r.id)}
                          onChange={(e) =>
                            setSelectedIds((prev) =>
                              e.target.checked ? [...prev, r.id] : prev.filter((id) => id !== r.id)
                            )
                          }
                          className="rounded border-slate-300"
                        />
                      </td>
                      <td className="py-3 px-2 font-mono text-slate-800 max-w-[160px] truncate" title={r.source_url}>{r.source_url}</td>
                      <td className="py-3 px-2 font-mono text-slate-600 max-w-[160px] truncate" title={r.destination_url}>{r.destination_url}</td>
                      <td className="py-3 px-2 text-center">
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${r.status_code === 301 || r.status_code === 308 ? 'bg-brand-50 text-brand-700' : 'bg-blue-50 text-blue-700'}`}>
                          {r.status_code}
                        </span>
                      </td>
                      <td className="py-3 px-2"><StatusBadge status={r.is_active ? 'Active' : 'Disabled'} /></td>
                      <td className="py-3 px-2 text-slate-500 whitespace-nowrap">
                        {r.created_at ? new Date(r.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) : '—'}
                      </td>
                      <td className="py-3 pr-3 text-right whitespace-nowrap">
                        <div className="inline-flex gap-1">
                          <button onClick={() => setEditItem(r)} className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600"><Pencil className="w-3.5 h-3.5" /></button>
                          <button onClick={() => handleDelete(r.id)} className="p-1.5 rounded-lg hover:bg-red-50 text-red-600"><Trash2 className="w-3.5 h-3.5" /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
        {/* Right Info cards */}
        <div className="xl:col-span-4 space-y-5">
          <div className="zhar-card p-5 space-y-3">
            <div className="text-sm font-bold text-slate-900">Redirect Types</div>
            <div className="rounded-xl bg-[#F4F0FF] p-3.5 text-xs">
              <div className="font-bold text-brand-700">301 – Permanent Redirect</div>
              <p className="text-slate-600 mt-0.5">Use when a page has permanently moved. Passes full SEO link equity.</p>
            </div>
            <div className="rounded-xl bg-[#EFF6FF] p-3.5 text-xs">
              <div className="font-bold text-blue-700">302 – Temporary Redirect</div>
              <p className="text-slate-600 mt-0.5">Use for short-term redirects (e.g., campaigns, maintenance).</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3.5 text-xs border border-slate-100">
              <div className="font-bold text-slate-800">307 / 308 – Strict Method Redirects</div>
              <p className="text-slate-600 mt-0.5">Preserve HTTP request method for API/form routes.</p>
            </div>
          </div>

          <div className="rounded-2xl bg-[#F4F0FF] border border-brand-100 p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-2">
              <Lightbulb className="w-4 h-4 text-brand-600" /> Quick Tips
            </div>
            <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
              <li>Use 301 for permanent URL changes (recommended for SEO).</li>
              <li>Avoid redirect chains and infinite loops.</li>
              <li>Update internal links after setting a redirect.</li>
            </ul>
          </div>
        </div>
      </div>

      {/* Edit Redirect Modal */}
      <Modal open={!!editItem} title="Edit Redirect" onClose={() => setEditItem(null)}>
        {editItem && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await api.patch(`/redirects/${editItem.id}`, {
                source_url: editItem.source_url,
                destination_url: editItem.destination_url,
                status_code: editItem.status_code,
                is_active: editItem.is_active,
              });
              notify('Redirect updated');
              setEditItem(null);
              load();
            }}
            className="space-y-4"
          >
            <div>
              <label className="zhar-label">From URL</label>
              <input value={editItem.source_url} onChange={(e) => setEditItem({ ...editItem, source_url: e.target.value })} className="zhar-input font-mono text-xs" />
            </div>
            <div>
              <label className="zhar-label">To URL</label>
              <input value={editItem.destination_url} onChange={(e) => setEditItem({ ...editItem, destination_url: e.target.value })} className="zhar-input font-mono text-xs" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="zhar-label">Type</label>
                <select value={editItem.status_code} onChange={(e) => setEditItem({ ...editItem, status_code: Number(e.target.value) })} className="zhar-input">
                  <option value={301}>301</option>
                  <option value={302}>302</option>
                  <option value={307}>307</option>
                  <option value={308}>308</option>
                </select>
              </div>
              <div className="flex items-end pb-2">
                <label className="flex items-center gap-2 text-sm font-medium text-slate-700 cursor-pointer">
                  <input type="checkbox" checked={editItem.is_active} onChange={(e) => setEditItem({ ...editItem, is_active: e.target.checked })} />
                  Active
                </label>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditItem(null)} className="btn-outline">Cancel</button>
              <button type="submit" className="btn-primary">Save Changes</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
