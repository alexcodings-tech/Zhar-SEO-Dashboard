import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Copy,
  Download,
  Eye,
  Info,
  Layers,
  Plus,
  RotateCcw,
  Save,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import { CodeEditor, LoadingState, Modal } from '../components/ui';

export function RobotsPage() {
  const { selectedWebsiteId, selectedWebsite, notify, bumpWorkspace } = useWorkspace();
  const [content, setContent] = useState('');
  const [versions, setVersions] = useState<any[]>([]);
  const [validation, setValidation] = useState<any>(null);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [confirmDanger, setConfirmDanger] = useState<string[] | null>(null);

  const load = async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const res = await api.get(`/websites/${selectedWebsiteId}/robots`);
      setContent(res.content);
      setVersions(res.versions || []);
      setValidation(res.validation);
      setUpdatedAt(res.updated_at);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedWebsiteId]);

  const handleValidate = async () => {
    try {
      const res = await api.post(`/websites/${selectedWebsiteId}/robots/validate`, { content });
      setValidation(res);
      notify(res.valid ? 'Robots.txt syntax is valid!' : 'Syntax errors found', res.valid ? 'success' : 'error');
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleSave = async (confirmDangerous = false) => {
    setSaving(true);
    try {
      const res = await api.put(`/websites/${selectedWebsiteId}/robots`, {
        content,
        confirm_dangerous: confirmDangerous,
        action: 'publish',
      });
      setValidation(res.validation);
      setConfirmDanger(null);
      notify(res.status === 'Pending Approval' ? 'robots.txt submitted for approval' : 'robots.txt saved & published!');
      bumpWorkspace();
      load();
    } catch (err: any) {
      if (err instanceof ApiError && err.status === 409 && err.detail?.requires_confirmation) {
        setConfirmDanger(err.detail.warnings || ['Dangerous rule detected']);
      } else {
        notify(err.message, 'error');
      }
    } finally {
      setSaving(false);
    }
  };

  const appendRule = (snippet: string) => {
    setContent((prev) => (prev.trimEnd() + '\n' + snippet).trimStart() + '\n');
  };

  const downloadFile = () => {
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'robots.txt';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) return <LoadingState label="Loading Robots.txt Editor..." />;

  const unsupported =
    selectedWebsite?.capabilities &&
    Object.keys(selectedWebsite.capabilities).length > 0 &&
    selectedWebsite.capabilities.update_robots === false;

  return (
    <div className="space-y-5">
      {unsupported && (
        <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs font-medium text-amber-800 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          Notice: <strong>{selectedWebsite?.active_connector}</strong> does not support direct robots.txt writes via its API. Changes saved here will be stored as versions and flagged if publishing is attempted.
        </div>
      )}

      {/* Top Status Banner matching Screenshot 9 */}
      <div className={`rounded-2xl border p-4 flex flex-wrap items-center justify-between gap-4 ${validation?.valid && !validation?.has_dangerous_rules ? 'bg-[#ECFDF3] border-emerald-200/70' : 'bg-amber-50 border-amber-200'}`}>
        <div className="flex items-center gap-3">
          <div className={`w-10 h-10 rounded-full flex items-center justify-center ${validation?.valid && !validation?.has_dangerous_rules ? 'bg-emerald-100 text-emerald-600' : 'bg-amber-100 text-amber-600'}`}>
            {validation?.valid && !validation?.has_dangerous_rules ? <CheckCircle2 className="w-5 h-5" /> : <AlertTriangle className="w-5 h-5" />}
          </div>
          <div>
            <div className="text-sm font-extrabold text-slate-900">
              {validation?.has_dangerous_rules
                ? 'Warning: Restrictive Crawl Directive Detected'
                : validation?.valid
                ? 'Robots.txt is Active'
                : 'Syntax Issues Detected'}
            </div>
            <div className="text-xs text-slate-600">
              {validation?.valid ? 'Your website has a valid robots.txt configuration.' : validation?.errors?.[0]}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-xs text-slate-600 flex items-center gap-1.5">
            <Calendar className="w-4 h-4" />
            <div>
              <div className="text-[10px] font-semibold text-slate-500">Last Updated</div>
              <div className="font-bold text-slate-900">{updatedAt ? new Date(updatedAt).toLocaleString() : '—'}</div>
            </div>
          </div>
          <button onClick={downloadFile} className="btn-outline-purple text-xs">
            <Download className="w-4 h-4" /> Download Live
          </button>
        </div>
      </div>

      {/* Main 2-column layout */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 space-y-5">
          <div className="zhar-card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-base font-extrabold text-slate-900">Edit Robots.txt</div>
                <p className="text-xs text-slate-500">Define which parts of your website search engines can or cannot access.</p>
              </div>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(content);
                  notify('Copied robots.txt');
                }}
                className="btn-outline py-1.5 px-3 text-xs"
              >
                <Copy className="w-3.5 h-3.5" /> Copy
              </button>
            </div>

            <CodeEditor value={content} onChange={setContent} dark={false} rows={13} />

            {validation?.warnings?.length > 0 && (
              <div className="space-y-1.5">
                {validation.warnings.map((w: string) => (
                  <div key={w} className="rounded-xl bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-800 flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" /> {w}
                  </div>
                ))}
              </div>
            )}
            {validation?.errors?.length > 0 && (
              <div className="space-y-1.5">
                {validation.errors.map((e: string) => (
                  <div key={e} className="rounded-xl bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700 font-medium">
                    {e}
                  </div>
                ))}
              </div>
            )}

            <div className="flex flex-wrap gap-2.5 pt-1">
              <button disabled={saving} onClick={() => handleSave(false)} className="btn-primary text-xs sm:text-sm">
                <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Changes'}
              </button>
              <button onClick={handleValidate} className="btn-outline text-xs sm:text-sm">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Validate
              </button>
              <button
                onClick={() =>
                  setContent(
                    `User-agent: *\nDisallow: /admin/\nDisallow: /cart/\nDisallow: /checkout/\n\nAllow: /\n\nSitemap: ${selectedWebsite?.domain || 'https://zhar.in/'}sitemap.xml\n`
                  )
                }
                className="btn-outline text-xs sm:text-sm"
              >
                <RotateCcw className="w-4 h-4" /> Restore Default
              </button>
              <button onClick={downloadFile} className="btn-outline text-xs sm:text-sm">
                <Download className="w-4 h-4" /> Download
              </button>
            </div>
          </div>

          <div className="rounded-2xl bg-[#F4F0FF] border border-brand-100 p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-2">
              <Info className="w-4 h-4 text-brand-600" /> Quick Tips
            </div>
            <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
              <li>Use robots.txt to control which pages search engines can crawl.</li>
              <li>Keep the file at the root of your domain (e.g., {selectedWebsite?.domain}robots.txt).</li>
              <li>Always include your sitemap URL for better indexing.</li>
              <li>Test directives carefully before blocking important sections.</li>
            </ul>
          </div>
        </div>

        <div className="xl:col-span-5 space-y-5">
          <div className="zhar-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Eye className="w-4 h-4 text-brand-600" /> Robots.txt Preview
            </div>
            <p className="text-xs text-slate-500">See how search engines will read your robots.txt file.</p>
            <pre className="rounded-xl bg-slate-50 border border-slate-200 p-4 font-mono text-xs text-slate-800 whitespace-pre-wrap leading-6 min-h-[200px]">
              {content}
            </pre>
          </div>

          <div className="zhar-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Layers className="w-4 h-4 text-brand-600" /> Common Rules (Quick Add)
            </div>
            <div className="flex flex-wrap gap-2">
              {[
                { label: 'Block admin areas', rule: 'Disallow: /admin/' },
                { label: 'Block cart & checkout', rule: 'Disallow: /cart/\nDisallow: /checkout/' },
                { label: 'Block search pages', rule: 'Disallow: /search/' },
                { label: 'Allow all pages', rule: 'Allow: /' },
                { label: 'Add sitemap', rule: `Sitemap: ${selectedWebsite?.domain || 'https://zhar.in/'}sitemap.xml` },
              ].map((chip) => (
                <button
                  key={chip.label}
                  onClick={() => appendRule(chip.rule)}
                  className="btn-outline-purple py-1.5 px-3 text-xs rounded-full"
                >
                  {chip.label} <Plus className="w-3.5 h-3.5" />
                </button>
              ))}
            </div>
          </div>

          {versions.length > 0 && (
            <div className="zhar-card p-5 space-y-2.5">
              <div className="text-sm font-bold text-slate-900">Version History</div>
              {versions.slice(0, 5).map((v) => (
                <div key={v.id} className="flex items-center justify-between text-xs p-2.5 rounded-xl bg-slate-50 border border-slate-100">
                  <div>
                    <span className="font-bold text-slate-900">v{v.version}</span>{' '}
                    {v.is_active && <span className="text-emerald-600 font-semibold">(Active)</span>}
                    <div className="text-[11px] text-slate-500">{new Date(v.created_at).toLocaleString()}</div>
                  </div>
                  <button
                    onClick={() => {
                      setContent(v.content);
                      notify(`Loaded robots.txt v${v.version} into editor`);
                    }}
                    className="btn-outline-purple py-1 px-2.5 text-[11px]"
                  >
                    Load
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Confirm dangerous directive modal */}
      <Modal
        open={!!confirmDanger}
        title="Confirm High-Risk Robots.txt Rules"
        subtitle="The directives you are about to publish could block search engines from indexing your site."
        onClose={() => setConfirmDanger(null)}
      >
        <div className="space-y-4">
          {confirmDanger?.map((w) => (
            <div key={w} className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs font-medium text-red-700 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /> {w}
            </div>
          ))}
          <div className="flex justify-end gap-2">
            <button onClick={() => setConfirmDanger(null)} className="btn-outline">Cancel</button>
            <button onClick={() => handleSave(true)} className="px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-semibold">
              Publish Anyway
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
