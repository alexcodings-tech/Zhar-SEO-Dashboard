import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  Lock,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import type { PublishingJob } from '../types';
import { DiffViewer, EmptyState, KpiCard, LoadingState, Modal, StatusBadge } from '../components/ui';

export function ApprovalsPage() {
  const { websites, notify, bumpWorkspace } = useWorkspace();
  const { can } = useAuth();
  const [jobs, setJobs] = useState<PublishingJob[]>([]);
  const [filter, setFilter] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [reviewJob, setReviewJob] = useState<PublishingJob | null>(null);
  const [comment, setComment] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = filter ? `?status=${encodeURIComponent(filter)}` : '';
      const res = await api.get<PublishingJob[]>(`/publishing/jobs${qs}`);
      setJobs(res);
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  const websiteName = (id: string) => websites.find((w) => w.id === id)?.name || 'Website';

  const handleDecision = async (jobId: string, action: 'approve' | 'reject') => {
    try {
      const res = await api.post(`/publishing/jobs/${jobId}/${action}`, {
        comments: comment,
        auto_publish: true,
      });
      if (action === 'approve') {
        if (res.status === 'Failed') {
          notify(`Approved, but connector publish failed: ${res.last_error}`, 'warning');
        } else {
          notify('Change approved and published!');
        }
      } else {
        notify('Change rejected and returned with comments', 'info');
      }
      setReviewJob(null);
      setComment('');
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleRetry = async (jobId: string) => {
    try {
      const res = await api.post(`/publishing/jobs/${jobId}/retry`);
      notify(res.status === 'Published' ? 'Published successfully!' : `Retry failed: ${res.last_error}`, res.status === 'Published' ? 'success' : 'error');
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleRollback = async (jobId: string) => {
    try {
      await api.post(`/publishing/jobs/${jobId}/rollback`);
      notify('Rolled back to previous published snapshot');
      bumpWorkspace();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const pendingCount = jobs.filter((j) => j.status === 'Pending Approval').length;
  const publishedCount = jobs.filter((j) => j.status === 'Published').length;
  const failedCount = jobs.filter((j) => j.status === 'Failed').length;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard tint="amber" icon={<Clock className="w-5 h-5" />} label="Pending Approval" value={pendingCount} />
        <KpiCard tint="green" icon={<CheckCircle2 className="w-5 h-5" />} label="Published Jobs" value={publishedCount} />
        <KpiCard tint="red" icon={<XCircle className="w-5 h-5" />} label="Failed Jobs" value={failedCount} />
        <KpiCard tint="purple" icon={<ShieldCheck className="w-5 h-5" />} label="Total Queue Jobs" value={jobs.length} />
      </div>

      <div className="flex flex-wrap gap-2">
        {['', 'Pending Approval', 'Approved', 'Published', 'Rejected', 'Failed', 'Draft', 'Rolled Back'].map((st) => (
          <button
            key={st || 'all'}
            onClick={() => setFilter(st)}
            className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition-colors ${
              filter === st ? 'bg-brand-600 text-white border-brand-600' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
          >
            {st || 'All Jobs'}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingState label="Loading publishing queue..." />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<ShieldCheck className="w-6 h-6" />}
          title="No publishing jobs match this filter"
          description="Changes submitted from Direct or Approval-Required workspaces will appear here with version-locked SHA-256 hashes."
        />
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <div key={job.id} className="zhar-card p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-extrabold text-slate-900">{job.field_summary}</span>
                    <StatusBadge status={job.status} />
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-bold font-mono">
                      v{job.payload_version}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    <strong className="text-slate-700">{websiteName(job.website_id)}</strong> · {job.entity_label || job.entity_type} · Submitted by <strong>{job.submitted_by_name}</strong> via <span className="capitalize">{job.connector_provider.replace('_', ' ')}</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button onClick={() => { setReviewJob(job); setComment(''); }} className="btn-outline py-1.5 px-3 text-xs">
                    Review Diff
                  </button>
                  {job.status === 'Pending Approval' && can('approve_publishing') && (
                    <>
                      <button onClick={() => handleDecision(job.id, 'approve')} className="btn-primary py-1.5 px-3 text-xs">
                        Approve & Publish
                      </button>
                      <button
                        onClick={() => {
                          setReviewJob(job);
                          setComment('');
                        }}
                        className="px-3 py-1.5 rounded-xl bg-red-50 text-red-700 border border-red-200 text-xs font-semibold hover:bg-red-100"
                      >
                        Reject
                      </button>
                    </>
                  )}
                  {job.status === 'Failed' && (
                    <button onClick={() => handleRetry(job.id)} className="btn-outline-purple py-1.5 px-3 text-xs">
                      <RefreshCw className="w-3.5 h-3.5" /> Retry
                    </button>
                  )}
                  {job.status === 'Published' && can('direct_publish') && (
                    <button onClick={() => handleRollback(job.id)} className="btn-outline py-1.5 px-3 text-xs">
                      <RotateCcw className="w-3.5 h-3.5" /> Rollback
                    </button>
                  )}
                </div>
              </div>

              {job.last_error && (
                <div className="rounded-xl bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
                  <strong>Connector / Review Message:</strong> {job.last_error}
                </div>
              )}

              <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-400 pt-1 border-t border-slate-100 font-mono">
                <span className="inline-flex items-center gap-1">
                  <Lock className="w-3 h-3" /> Hash: {job.payload_hash.slice(0, 12)}…
                </span>
                <span>Approved hash: {job.approved_payload_hash ? job.approved_payload_hash.slice(0, 12) + '…' : '—'}</span>
                <span>Attempts: {job.attempts}</span>
                <span>Verification: {job.verification_result || 'Pending'}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Version-specific approval diff modal */}
      <Modal
        open={!!reviewJob}
        title="SEO Change Review"
        subtitle={reviewJob ? `${websiteName(reviewJob.website_id)} · ${reviewJob.entity_label} (v${reviewJob.payload_version})` : ''}
        onClose={() => setReviewJob(null)}
        maxWidth="max-w-2xl"
      >
        {reviewJob && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <StatusBadge status={reviewJob.status} />
              <span className="text-[11px] font-mono text-slate-500">Payload Hash: {reviewJob.payload_hash.slice(0, 16)}</span>
            </div>
            <DiffViewer previous={reviewJob.previous_value} proposed={reviewJob.proposed_value} />

            <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-[11px] text-slate-600">
              <strong>Version-specific approval lock:</strong> Approval binds strictly to version v{reviewJob.payload_version}. Modifying the draft afterwards automatically invalidates this approval.
            </div>

            {reviewJob.status === 'Pending Approval' && can('approve_publishing') && (
              <div className="space-y-3 pt-2 border-t border-slate-100">
                <div>
                  <label className="zhar-label">Reviewer Comments (optional for approve, recommended for reject)</label>
                  <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} className="zhar-input text-xs" placeholder="Add review notes..." />
                </div>
                <div className="flex justify-end gap-2">
                  <button onClick={() => handleDecision(reviewJob.id, 'reject')} className="px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-semibold">
                    Reject with Comments
                  </button>
                  <button onClick={() => handleDecision(reviewJob.id, 'approve')} className="btn-primary">
                    Approve & Publish
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
