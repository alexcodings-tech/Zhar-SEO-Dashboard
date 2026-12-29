import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Clock,
  FileText,
  History,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import type { HistoryItem } from '../types';
import { KpiCard, LoadingState, Modal, ScoreRing, StatusBadge } from '../components/ui';

export function AuditPage() {
  const { selectedWebsiteId, notify, bumpWorkspace } = useWorkspace();
  const { can } = useAuth();
  const navigate = useNavigate();

  const [tab, setTab] = useState<'audit' | 'schedule'>('audit');
  const [audits, setAudits] = useState<any[]>([]);
  const [issuesData, setIssuesData] = useState<any>({ grouped: [], items: [] });
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [severityTab, setSeverityTab] = useState<'all' | 'Critical' | 'Warning'>('all');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [viewGroup, setViewGroup] = useState<any>(null);
  const [selectedRollbackId, setSelectedRollbackId] = useState('');
  const [schedModal, setSchedModal] = useState(false);
  const [schedForm, setSchedForm] = useState({
    frequency: 'weekly',
    day_of_week: 'Monday',
    run_time: '02:00',
    timezone: 'Asia/Kolkata',
    max_urls: 500,
    audit_type: 'full',
  });

  const load = useCallback(async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const [audList, histList, schedList] = await Promise.all([
        api.get(`/websites/${selectedWebsiteId}/audits`),
        api.get(`/websites/${selectedWebsiteId}/history`),
        api.get(`/websites/${selectedWebsiteId}/audit-schedules`),
      ]);
      setAudits(audList);
      setHistory(histList);
      setSchedules(schedList);
      if (audList[0]) {
        const iss = await api.get(`/audits/${audList[0].id}/issues`);
        setIssuesData(iss);
      } else {
        setIssuesData({ grouped: [], items: [] });
      }
    } finally {
      setLoading(false);
    }
  }, [selectedWebsiteId]);

  useEffect(() => {
    load();
  }, [load]);

  const runAudit = async () => {
    setRunning(true);
    try {
      const res = await api.post(`/websites/${selectedWebsiteId}/audits`, { audit_type: 'full' });
      notify(`Audit completed — Score ${res.score}/100 (${res.critical_count} critical, ${res.warnings_count} warnings)`);
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleRollback = async (id: string) => {
    try {
      await api.post(`/history/${id}/rollback`);
      notify('Configuration rolled back! New immutable history entry recorded.');
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const createSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/websites/${selectedWebsiteId}/audit-schedules`, {
        ...schedForm,
        categories: ['Metadata', 'Headings', 'Images', 'Links', 'Indexing & Canonical', 'Structured Data', 'Sitemap & Robots', 'Technical SEO'],
      });
      notify('Audit schedule created!');
      setSchedModal(false);
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  if (loading) return <LoadingState label="Loading SEO Audit & History..." />;

  const latest = audits[0];
  const score = latest?.score ?? 0;
  const groups = (issuesData.grouped || []).filter((g: any) => {
    if (severityTab !== 'all' && g.severity !== severityTab) return false;
    if (categoryFilter && g.category !== categoryFilter) return false;
    return true;
  });
  const categories = Array.from(new Set((issuesData.grouped || []).map((g: any) => g.category))) as string[];
  const critGroups = (issuesData.grouped || []).filter((g: any) => g.severity === 'Critical').length;
  const warnGroups = (issuesData.grouped || []).filter((g: any) => g.severity === 'Warning').length;
  const rollbackableHistory = history.filter((h) => h.can_rollback);

  return (
    <div className="space-y-5">
      {/* Sub-tabs matching Screenshot 3 */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setTab('audit')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border ${
            tab === 'audit' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'
          }`}
        >
          <Search className="w-4 h-4" /> SEO Audit
        </button>
        <button
          onClick={() => navigate('/history')}
          className="px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border bg-white border-slate-200 text-slate-600 hover:bg-slate-50"
        >
          <History className="w-4 h-4" /> Change History
        </button>
        <button
          onClick={() => setTab('schedule')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border ${
            tab === 'schedule' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'
          }`}
        >
          <Calendar className="w-4 h-4" /> Audit Schedule ({schedules.length})
        </button>
      </div>

      {tab === 'audit' ? (
        <>
          {/* Top Health Summary Strip matching Screenshot 3 */}
          <div className="zhar-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-5">
              <div className="flex items-center gap-5">
                <ScoreRing score={score} size={96} strokeWidth={10} />
                <div>
                  <div className="text-base font-extrabold text-slate-900">SEO Health Score</div>
                  <div className="mt-1">
                    <StatusBadge
                      status={score >= 90 ? 'Excellent' : score >= 75 ? 'Good' : 'Needs Improvement'}
                      icon={<CheckCircle2 className="w-3.5 h-3.5" />}
                    />
                  </div>
                  <p className="text-xs text-slate-500 mt-1.5 max-w-[260px]">
                    {latest?.comparison?.score_delta !== undefined && latest?.comparison?.previous_score !== null && (
                      <span className="font-semibold text-slate-700">
                        {latest.comparison.score_delta >= 0 ? `+${latest.comparison.score_delta}` : latest.comparison.score_delta} pts vs last audit ·{' '}
                      </span>
                    )}
                    Fix remaining issues to reach 100%.
                  </p>
                </div>
              </div>

              <div className="text-right space-y-2">
                <div className="text-xs text-slate-500 flex items-center gap-1.5 justify-end">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>
                    Last Audit:{' '}
                    <strong className="text-slate-800">
                      {latest?.completed_at ? new Date(latest.completed_at).toLocaleString() : 'Never'}
                    </strong>
                  </span>
                </div>
                {can('run_audits') && (
                  <button disabled={running} onClick={runAudit} className="btn-outline-purple text-xs sm:text-sm py-2">
                    <RefreshCw className={`w-4 h-4 ${running ? 'animate-spin' : ''}`} />
                    {running ? 'Running Crawl...' : 'Run New Audit'}
                  </button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
              <KpiCard tint="purple" icon={<FileText className="w-4 h-4" />} label="Total Pages" value={latest?.total_pages ?? 0} />
              <KpiCard tint="green" icon={<CheckCircle2 className="w-4 h-4" />} label="No Issues" value={latest?.pages_no_issues ?? 0} />
              <KpiCard tint="amber" icon={<AlertTriangle className="w-4 h-4" />} label="Warnings" value={latest?.warnings_count ?? 0} />
              <KpiCard tint="red" icon={<XCircle className="w-4 h-4" />} label="Critical Issues" value={latest?.critical_count ?? 0} />
            </div>
          </div>

          {/* Main 2-column grid: Issues Table + Change History Timeline & Rollback */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
            <div className="xl:col-span-7 zhar-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-extrabold text-slate-900">
                  SEO Issues & Recommendations ({issuesData.grouped?.length || 0})
                </h2>
                {latest?.comparison && (
                  <div className="flex gap-2 text-[11px] font-semibold">
                    <span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700">{latest.comparison.new_issues ?? 0} New</span>
                    <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700">{latest.comparison.resolved_issues ?? 0} Resolved</span>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex gap-1.5">
                  <button
                    onClick={() => setSeverityTab('all')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold ${severityTab === 'all' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-600'}`}
                  >
                    All ({issuesData.grouped?.length || 0})
                  </button>
                  <button
                    onClick={() => setSeverityTab('Critical')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold inline-flex items-center gap-1 ${severityTab === 'Critical' ? 'bg-red-600 text-white' : 'bg-red-50 text-red-700'}`}
                  >
                    <XCircle className="w-3.5 h-3.5" /> Critical ({critGroups})
                  </button>
                  <button
                    onClick={() => setSeverityTab('Warning')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold inline-flex items-center gap-1 ${severityTab === 'Warning' ? 'bg-amber-500 text-white' : 'bg-amber-50 text-amber-700'}`}
                  >
                    <AlertTriangle className="w-3.5 h-3.5" /> Warnings ({warnGroups})
                  </button>
                </div>
                <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className="zhar-input py-1.5 text-xs w-40">
                  <option value="">All Categories</option>
                  {categories.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-50/70 border-y border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                      <th className="py-2.5 px-3">Issue</th>
                      <th className="py-2.5 px-2">Impact</th>
                      <th className="py-2.5 px-2 text-center">Pages</th>
                      <th className="py-2.5 px-3">Recommendation</th>
                      <th className="py-2.5 px-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-xs">
                    {groups.map((g: any) => (
                      <tr key={g.issue_type} className="hover:bg-slate-50/60">
                        <td className="py-3 px-3 font-bold text-slate-900">
                          <div className="flex items-center gap-2">
                            {g.severity === 'Critical' ? (
                              <XCircle className="w-4 h-4 text-red-500 shrink-0" />
                            ) : (
                              <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
                            )}
                            <span>{g.title}</span>
                          </div>
                        </td>
                        <td className="py-3 px-2"><StatusBadge status={g.severity} /></td>
                        <td className="py-3 px-2 text-center font-bold text-slate-900">{g.affected_count}</td>
                        <td className="py-3 px-3 text-slate-600 max-w-[210px]">{g.recommendation}</td>
                        <td className="py-3 px-2 text-right">
                          <button onClick={() => setViewGroup(g)} className="btn-outline-purple py-1 px-2.5 text-[11px] whitespace-nowrap">
                            View Pages <ArrowRight className="w-3 h-3" />
                          </button>
                        </td>
                      </tr>
                    ))}
                    {groups.length === 0 && (
                      <tr>
                        <td colSpan={5} className="py-8 text-center text-slate-500">No matching audit issues found.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Right: Change History timeline + Rollback Changes matching Screenshot 3 */}
            <div className="xl:col-span-5 space-y-5">
              <div className="zhar-card p-5 space-y-4">
                <div>
                  <div className="flex items-center gap-2 text-base font-extrabold text-slate-900">
                    <Clock className="w-5 h-5 text-brand-600" /> Change History
                  </div>
                  <p className="text-xs text-slate-500">Track all SEO-related modifications and rollback if needed.</p>
                </div>
                <div className="space-y-3 relative before:content-[''] before:absolute before:left-[7px] before:top-3 before:bottom-3 before:w-[2px] before:bg-slate-200">
                  {history.slice(0, 6).map((h) => (
                    <div key={h.id} className="flex items-start justify-between gap-2 pl-6 relative">
                      <span className={`w-3.5 h-3.5 rounded-full absolute left-0.5 top-1 ring-4 ring-white ${h.is_rollback ? 'bg-amber-500' : h.status === 'Published' ? 'bg-emerald-500' : 'bg-blue-500'}`} />
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-bold text-slate-900 truncate">{h.action}</div>
                        <div className="text-[11px] text-slate-500 truncate">{h.detail}</div>
                        <div className="text-[10px] text-slate-400 mt-0.5">{new Date(h.created_at).toLocaleString()}</div>
                      </div>
                      {h.can_rollback && can('direct_publish') && (
                        <button onClick={() => handleRollback(h.id)} className="btn-outline-purple py-1 px-2 text-[11px] shrink-0">
                          <RotateCcw className="w-3 h-3" /> Rollback
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="zhar-card p-5 space-y-3">
                <div>
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <RotateCcw className="w-4 h-4 text-brand-600" /> Rollback Changes
                  </div>
                  <p className="text-xs text-slate-500">Restore your SEO settings to a previous snapshot (non-destructive).</p>
                </div>
                <div className="flex gap-2">
                  <select value={selectedRollbackId} onChange={(e) => setSelectedRollbackId(e.target.value)} className="zhar-input text-xs py-2">
                    <option value="">Select a version to rollback...</option>
                    {rollbackableHistory.map((h) => (
                      <option key={h.id} value={h.id}>
                        {h.action} ({new Date(h.created_at).toLocaleDateString()})
                      </option>
                    ))}
                  </select>
                  <button
                    disabled={!selectedRollbackId}
                    onClick={() => handleRollback(selectedRollbackId)}
                    className="btn-primary py-2 text-xs shrink-0"
                  >
                    Rollback
                  </button>
                </div>
              </div>
            </div>
          </div>
        </>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-600">Configure automated recurring crawls. Auto-fix stays disabled by default so recommendations remain safe.</p>
            {can('run_audits') && (
              <button onClick={() => setSchedModal(true)} className="btn-primary py-2 text-xs">
                <Plus className="w-4 h-4" /> Add Schedule
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {schedules.map((s) => (
              <div key={s.id} className="zhar-card p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="font-bold text-slate-900 capitalize">{s.frequency} {s.audit_type} Audit</div>
                  <StatusBadge status={s.enabled ? 'Active' : 'Paused'} />
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs text-slate-600">
                  <div>Day: <strong className="text-slate-900">{s.day_of_week}</strong></div>
                  <div>Time: <strong className="text-slate-900">{s.run_time} ({s.timezone})</strong></div>
                  <div>Max URLs: <strong className="text-slate-900">{s.max_urls}</strong></div>
                  <div>Auto-fix: <strong className="text-slate-900">{s.auto_fix ? 'Enabled' : 'Disabled'}</strong></div>
                </div>
                <div className="text-[11px] text-slate-500 border-t border-slate-100 pt-2">
                  Next scheduled run: <strong>{s.next_run_at ? new Date(s.next_run_at).toLocaleString() : '—'}</strong>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Affected Pages Modal */}
      <Modal open={!!viewGroup} title={viewGroup?.title || ''} subtitle={viewGroup?.recommendation} onClose={() => setViewGroup(null)} maxWidth="max-w-2xl">
        <div className="space-y-2.5">
          {(viewGroup?.pages || []).map((p: any) => (
            <div key={p.id} className="rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="font-mono text-xs font-bold text-slate-800 truncate">{p.url}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">{p.evidence}</div>
              </div>
              {p.page_id && (
                <button
                  onClick={() => {
                    setViewGroup(null);
                    navigate(`/pages/${p.page_id}/edit`);
                  }}
                  className="btn-outline-purple py-1 px-2.5 text-xs shrink-0"
                >
                  Fix in Editor →
                </button>
              )}
            </div>
          ))}
        </div>
      </Modal>

      {/* Add Schedule Modal */}
      <Modal open={schedModal} title="Create Audit Schedule" onClose={() => setSchedModal(false)}>
        <form onSubmit={createSchedule} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="zhar-label">Frequency</label>
              <select value={schedForm.frequency} onChange={(e) => setSchedForm({ ...schedForm, frequency: e.target.value })} className="zhar-input">
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
              </select>
            </div>
            <div>
              <label className="zhar-label">Day</label>
              <select value={schedForm.day_of_week} onChange={(e) => setSchedForm({ ...schedForm, day_of_week: e.target.value })} className="zhar-input">
                {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="zhar-label">Time</label>
              <input type="time" value={schedForm.run_time} onChange={(e) => setSchedForm({ ...schedForm, run_time: e.target.value })} className="zhar-input" />
            </div>
            <div>
              <label className="zhar-label">Max URLs</label>
              <input type="number" min={10} max={50000} value={schedForm.max_urls} onChange={(e) => setSchedForm({ ...schedForm, max_urls: Number(e.target.value) })} className="zhar-input" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setSchedModal(false)} className="btn-outline">Cancel</button>
            <button type="submit" className="btn-primary">Create Schedule</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
