import React, { useCallback, useEffect, useState } from 'react';
import { Clock, Eye, History, RotateCcw, Shield } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import type { HistoryItem } from '../types';
import { DiffViewer, LoadingState, Modal, StatusBadge } from '../components/ui';

export function HistoryPage() {
  const { selectedWebsiteId, notify, bumpWorkspace } = useWorkspace();
  const { can } = useAuth();
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [entityFilter, setEntityFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [inspect, setInspect] = useState<HistoryItem | null>(null);

  const load = useCallback(async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const qs = entityFilter ? `?entity_type=${entityFilter}` : '';
      const res = await api.get<HistoryItem[]>(`/websites/${selectedWebsiteId}/history${qs}`);
      setItems(res);
    } finally {
      setLoading(false);
    }
  }, [selectedWebsiteId, entityFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRollback = async (id: string) => {
    try {
      await api.post(`/history/${id}/rollback`);
      notify('Rolled back successfully! Recorded as a new immutable history entry.');
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  if (loading) return <LoadingState label="Loading change history..." />;

  return (
    <div className="space-y-5">
      <div className="zhar-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <Shield className="w-4 h-4 text-brand-600" />
          <span>
            <strong>Immutable Audit Log:</strong> All SEO modifications are recorded in UTC. Rollbacks append a new version entry and never delete original history.
          </span>
        </div>
        <select value={entityFilter} onChange={(e) => setEntityFilter(e.target.value)} className="zhar-input py-1.5 text-xs w-44">
          <option value="">All Entities</option>
          <option value="page_seo">Page SEO</option>
          <option value="global_seo">Global SEO</option>
          <option value="social">Social Metadata</option>
          <option value="schema">Schema</option>
          <option value="robots">Robots.txt</option>
          <option value="sitemap">XML Sitemap</option>
          <option value="redirect">Redirects</option>
          <option value="audit">Audits</option>
        </select>
      </div>

      <div className="zhar-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                <th className="py-3 pl-5">Action / Entity</th>
                <th className="py-3 px-3">Type</th>
                <th className="py-3 px-3">Performed By</th>
                <th className="py-3 px-3">Status</th>
                <th className="py-3 px-3">Timestamp (UTC)</th>
                <th className="py-3 pr-5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {items.map((h) => (
                <tr key={h.id} className="hover:bg-slate-50/70">
                  <td className="py-3.5 pl-5">
                    <div className="flex items-start gap-2.5">
                      <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${h.is_rollback ? 'bg-amber-50 text-amber-600' : 'bg-brand-50 text-brand-600'}`}>
                        {h.is_rollback ? <RotateCcw className="w-3.5 h-3.5" /> : <History className="w-3.5 h-3.5" />}
                      </div>
                      <div>
                        <div className="font-bold text-slate-900">{h.action}</div>
                        <div className="text-[11px] text-slate-500">{h.detail}</div>
                      </div>
                    </div>
                  </td>
                  <td className="py-3.5 px-3 capitalize text-slate-600">{h.entity_type.replace('_', ' ')}</td>
                  <td className="py-3.5 px-3 font-medium text-slate-800">{h.user_name}</td>
                  <td className="py-3.5 px-3"><StatusBadge status={h.status} /></td>
                  <td className="py-3.5 px-3 text-slate-500 whitespace-nowrap font-mono text-[11px]">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {new Date(h.created_at).toISOString().replace('T', ' ').slice(0, 19)}
                    </span>
                  </td>
                  <td className="py-3.5 pr-5 text-right">
                    <div className="inline-flex gap-1.5">
                      <button onClick={() => setInspect(h)} className="btn-outline py-1 px-2.5 text-[11px]">
                        <Eye className="w-3.5 h-3.5" /> Diff
                      </button>
                      {h.can_rollback && can('direct_publish') && (
                        <button onClick={() => handleRollback(h.id)} className="btn-outline-purple py-1 px-2.5 text-[11px]">
                          <RotateCcw className="w-3.5 h-3.5" /> Rollback
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-slate-500">No history records found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={!!inspect} title={inspect?.action || ''} subtitle={inspect?.detail} onClose={() => setInspect(null)} maxWidth="max-w-2xl">
        {inspect && (
          <div className="space-y-4">
            <DiffViewer previous={inspect.old_value} proposed={inspect.new_value} />
            <div className="flex justify-between items-center text-[11px] text-slate-500 border-t border-slate-100 pt-3">
              <span>User: <strong>{inspect.user_name}</strong> · Job ID: <code className="font-mono">{inspect.publishing_job_id || '—'}</code></span>
              {inspect.can_rollback && can('direct_publish') && (
                <button
                  onClick={() => {
                    const id = inspect.id;
                    setInspect(null);
                    handleRollback(id);
                  }}
                  className="btn-outline-purple py-1.5 px-3 text-xs"
                >
                  <RotateCcw className="w-3.5 h-3.5" /> Restore Previous Version
                </button>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
