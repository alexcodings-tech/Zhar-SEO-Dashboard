import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Code2,
  ExternalLink,
  Info,
  Lightbulb,
  RotateCcw,
  Save,
  Send,
  Settings,
  Share2,
  SlidersHorizontal,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import { LengthPill, LoadingState, PageIcon, ScoreRing, StatusBadge } from '../components/ui';

export function PageEditorPage() {
  const { pageId } = useParams<{ pageId: string }>();
  const navigate = useNavigate();
  const { notify, bumpWorkspace } = useWorkspace();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [pageInfo, setPageInfo] = useState<any>(null);
  const [globalDefaults, setGlobalDefaults] = useState<any>(null);
  const [publishingMode, setPublishingMode] = useState<'direct' | 'approval_required'>('direct');
  const [canDirectPublish, setCanDirectPublish] = useState(true);
  const [form, setForm] = useState({
    use_custom: true,
    meta_title: '',
    meta_description: '',
    canonical_url: '',
    robots_index: true,
    robots_follow: true,
    robots_advanced: '',
    focus_keyword: '',
  });
  const [activeTab, setActiveTab] = useState<'general' | 'advanced'>('general');
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiRec, setAiRec] = useState<any>(null);

  const handleAiSuggest = async () => {
    if (!pageId) return;
    setAiLoading(true);
    try {
      const res = await api.post(`/pages/${pageId}/ai-recommend`);
      setAiRec(res);
      notify(
        res.score_gain > 0
          ? `Qwen 3 found a +${res.score_gain} pt SEO improvement!`
          : 'Qwen 3 generated a suggestion for your review.',
        'info'
      );
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setAiLoading(false);
    }
  };

  const applyAiToEditor = () => {
    if (!aiRec?.recommended) return;
    setForm((prev) => ({
      ...prev,
      use_custom: true,
      meta_title: aiRec.recommended.meta_title || prev.meta_title,
      meta_description: aiRec.recommended.meta_description || prev.meta_description,
      canonical_url: aiRec.recommended.canonical_url || prev.canonical_url,
      focus_keyword: aiRec.recommended.focus_keyword || prev.focus_keyword,
      robots_index: aiRec.recommended.robots_index,
      robots_follow: aiRec.recommended.robots_follow,
    }));
    setAiRec(null);
    notify('Applied Qwen 3 suggestion to editor — review or tweak before saving!');
  };

  useEffect(() => {
    if (!pageId) return;
    setLoading(true);
    api
      .get(`/pages/${pageId}/seo`)
      .then((res) => {
        setPageInfo(res.page);
        setGlobalDefaults(res.global_defaults);
        setPublishingMode(res.publishing_mode);
        setCanDirectPublish(res.can_direct_publish);
        setForm({
          use_custom: res.seo.use_custom,
          meta_title: res.seo.meta_title || '',
          meta_description: res.seo.meta_description || '',
          canonical_url: res.seo.canonical_url || res.page.url,
          robots_index: res.seo.robots_index,
          robots_follow: res.seo.robots_follow,
          robots_advanced: res.seo.robots_advanced || '',
          focus_keyword: res.seo.focus_keyword || '',
        });
        setUpdatedAt(res.seo.updated_at);
      })
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [pageId, notify]);

  if (loading || !pageInfo) return <LoadingState label="Loading Page SEO Editor..." />;

  const titleLen = form.meta_title.trim().length;
  const descLen = form.meta_description.trim().length;
  const checks = [
    { ok: titleLen >= 45 && titleLen <= 62, label: `Title length ${titleLen >= 45 && titleLen <= 62 ? 'is optimal' : 'needs tuning'} (${titleLen}/60)` },
    { ok: descLen >= 115 && descLen <= 165, label: `Meta description ${descLen >= 115 && descLen <= 165 ? 'is optimal' : 'needs tuning'} (${descLen}/160)` },
    { ok: Boolean(form.canonical_url.trim()), label: form.canonical_url.trim() ? 'Canonical URL is set' : 'Canonical URL missing' },
    { ok: form.robots_index && form.robots_follow, label: form.robots_index ? 'Page is indexable (index, follow)' : 'Page is marked noindex' },
  ];
  const liveScore = Math.round(checks.reduce((s, c) => s + (c.ok ? 25 : 8), 0));

  const save = async (action: 'draft' | 'submit' | 'publish') => {
    setSaving(true);
    try {
      const res = await api.put(`/pages/${pageId}/seo`, { ...form, action });
      if (res.status === 'Pending Approval') {
        notify('Submitted for Admin approval (Approval-Required workspace)', 'info');
      } else if (res.status === 'Draft') {
        notify('Saved draft version', 'info');
      } else {
        notify('SEO changes published successfully!');
      }
      setUpdatedAt(new Date().toISOString());
      bumpWorkspace();
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header strip matching Screenshot 6 */}
      <div className="zhar-card p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4 min-w-0">
          <Link to="/pages" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline shrink-0">
            <ArrowLeft className="w-4 h-4" /> Back to Pages
          </Link>
          <div className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
            <PageIcon name={pageInfo.icon} className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <div className="text-lg font-extrabold text-slate-900 truncate">{pageInfo.title}</div>
            <a href={pageInfo.url} target="_blank" rel="noreferrer" className="text-xs text-brand-600 hover:underline inline-flex items-center gap-1">
              {pageInfo.url} <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            disabled={aiLoading}
            onClick={handleAiSuggest}
            className="btn-primary py-2 px-3.5 text-xs"
          >
            <Sparkles className={`w-3.5 h-3.5 ${aiLoading ? 'animate-pulse' : ''}`} />
            {aiLoading ? 'Generating...' : 'Suggest SEO Improvement'}
          </button>
          <StatusBadge
            status={form.use_custom ? 'Custom SEO (Overrides Default)' : 'Inheriting Global Defaults'}
            icon={form.use_custom ? <CheckCircle2 className="w-3.5 h-3.5" /> : undefined}
          />
          <button
            onClick={() =>
              setForm({
                ...form,
                use_custom: false,
                meta_title: globalDefaults?.default_title || '',
                meta_description: globalDefaults?.default_description || '',
              })
            }
            className="btn-outline-purple text-xs"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset to Default
          </button>
        </div>
      </div>

      {/* Qwen 3 Recommendation Comparison Card */}
      {aiRec && (
        <div className="rounded-2xl border-2 border-brand-300 bg-gradient-to-br from-[#F7F4FF] to-white p-5 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-brand-600 text-white flex items-center justify-center">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <div className="text-sm font-extrabold text-slate-900">
                  Qwen 3 SEO Recommendation <span className="text-xs font-mono font-semibold text-brand-700">({aiRec.model})</span>
                </div>
                <div className="text-xs text-slate-600">{aiRec.rationale}</div>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs font-extrabold">
              <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700">
                Current: {aiRec.current.score}/100
              </span>
              <span className="text-slate-400">→</span>
              <span className="px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-700">
                Predicted: {aiRec.recommended.score}/100
                {aiRec.score_gain > 0 ? ` (+${aiRec.score_gain})` : ''}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl bg-white border border-slate-200 p-3.5 space-y-2">
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Your Current Content</div>
              <div>
                <div className="text-[11px] font-semibold text-slate-500">Meta Title ({aiRec.current.meta_title.length}/60)</div>
                <div className="text-slate-800 mt-0.5">{aiRec.current.meta_title || '—'}</div>
              </div>
              <div>
                <div className="text-[11px] font-semibold text-slate-500">Meta Description ({aiRec.current.meta_description.length}/160)</div>
                <div className="text-slate-700 mt-0.5">{aiRec.current.meta_description || '—'}</div>
              </div>
            </div>

            <div className="rounded-xl bg-emerald-50/40 border border-emerald-200 p-3.5 space-y-2">
              <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">Qwen 3 Suggested Content</div>
              <div>
                <div className="flex items-center justify-between text-[11px] font-semibold text-emerald-700">
                  <span>Meta Title</span>
                  <LengthPill len={aiRec.recommended.meta_title.length} min={50} max={60} />
                </div>
                <div className="text-slate-900 font-semibold mt-0.5">{aiRec.recommended.meta_title}</div>
              </div>
              <div>
                <div className="flex items-center justify-between text-[11px] font-semibold text-emerald-700">
                  <span>Meta Description</span>
                  <LengthPill len={aiRec.recommended.meta_description.length} min={120} max={160} />
                </div>
                <div className="text-slate-900 mt-0.5">{aiRec.recommended.meta_description}</div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <button onClick={() => setAiRec(null)} className="btn-outline py-2 text-xs">
              Keep My Own Content
            </button>
            <button onClick={applyAiToEditor} className="btn-primary py-2 text-xs">
              <Sparkles className="w-3.5 h-3.5" /> Use AI Recommendation
            </button>
          </div>
        </div>
      )}

      {/* Sub-navigation tabs matching Screenshot 6 */}
      <div className="flex flex-wrap gap-2">
        <button onClick={() => setActiveTab('general')} className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 border transition-all ${activeTab === 'general' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'}`}>
          <Settings className="w-4 h-4" /> General SEO
        </button>
        <button onClick={() => navigate(`/social?page=${pageId}`)} className="px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 border bg-white border-slate-200 text-slate-600 hover:bg-slate-50">
          <Share2 className="w-4 h-4" /> Open Graph & Social
        </button>
        <button onClick={() => navigate(`/schema?page=${pageId}`)} className="px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 border bg-white border-slate-200 text-slate-600 hover:bg-slate-50">
          <Code2 className="w-4 h-4" /> Schema (Structured Data)
        </button>
        <button onClick={() => setActiveTab('advanced')} className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 border transition-all ${activeTab === 'advanced' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'}`}>
          <SlidersHorizontal className="w-4 h-4" /> Advanced
        </button>
      </div>

      {/* Editor 2-column grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 zhar-card p-6 space-y-5">
          {activeTab === 'general' ? (
            <>
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-slate-800">Meta Title *</label>
                  <LengthPill len={titleLen} min={45} max={60} />
                </div>
                <input
                  value={form.meta_title}
                  onChange={(e) => setForm({ ...form, meta_title: e.target.value, use_custom: true })}
                  className="zhar-input"
                />
                <p className="text-[11px] text-slate-400 mt-1">Recommended: 50 – 60 characters. Include your main keyword and brand.</p>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-slate-800">Meta Description *</label>
                  <LengthPill len={descLen} min={115} max={160} />
                </div>
                <textarea
                  rows={4}
                  value={form.meta_description}
                  onChange={(e) => setForm({ ...form, meta_description: e.target.value, use_custom: true })}
                  className="zhar-input resize-none"
                />
                <p className="text-[11px] text-slate-400 mt-1">Recommended: 120 – 160 characters. Write a clear, compelling summary.</p>
              </div>

              <div>
                <label className="zhar-label">Canonical URL</label>
                <input
                  value={form.canonical_url}
                  onChange={(e) => setForm({ ...form, canonical_url: e.target.value, use_custom: true })}
                  className="zhar-input font-mono text-xs"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="zhar-label">Robots (Indexing)</label>
                  <select
                    value={form.robots_index ? 'index' : 'noindex'}
                    onChange={(e) => setForm({ ...form, robots_index: e.target.value === 'index', use_custom: true })}
                    className="zhar-input"
                  >
                    <option value="index">Index (Allow in search results)</option>
                    <option value="noindex">Noindex (Hide from search results)</option>
                  </select>
                </div>
                <div>
                  <label className="zhar-label">Robots (Following)</label>
                  <select
                    value={form.robots_follow ? 'follow' : 'nofollow'}
                    onChange={(e) => setForm({ ...form, robots_follow: e.target.value === 'follow', use_custom: true })}
                    className="zhar-input"
                  >
                    <option value="follow">Follow (Allow links to be followed)</option>
                    <option value="nofollow">Nofollow (Do not follow links)</option>
                  </select>
                </div>
              </div>
            </>
          ) : (
            <div className="space-y-4">
              <div>
                <label className="zhar-label">Focus Keyword</label>
                <input value={form.focus_keyword} onChange={(e) => setForm({ ...form, focus_keyword: e.target.value })} className="zhar-input" placeholder="e.g., digital marketing chennai" />
              </div>
              <div>
                <label className="zhar-label">Advanced Robots Meta Directive</label>
                <input value={form.robots_advanced} onChange={(e) => setForm({ ...form, robots_advanced: e.target.value })} className="zhar-input font-mono text-xs" placeholder="max-snippet:-1, max-image-preview:large" />
              </div>
              <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer pt-1">
                <input type="checkbox" checked={form.use_custom} onChange={(e) => setForm({ ...form, use_custom: e.target.checked })} className="rounded border-slate-300" />
                Override Global SEO defaults for this page
              </label>
            </div>
          )}

          <div className="rounded-xl bg-brand-50/70 border border-brand-100 px-3.5 py-2.5 flex items-center gap-2 text-xs font-medium text-brand-800">
            <Info className="w-4 h-4 text-brand-600 shrink-0" />
            These settings will override the global defaults for this page only.
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
            <div className="flex flex-wrap gap-2">
              <button disabled={saving} onClick={() => save('draft')} className="btn-outline text-xs sm:text-sm">
                Save Draft
              </button>
              {publishingMode === 'approval_required' || !canDirectPublish ? (
                <button disabled={saving} onClick={() => save('submit')} className="btn-primary text-xs sm:text-sm">
                  <Send className="w-4 h-4" /> Submit for Approval
                </button>
              ) : (
                <button disabled={saving} onClick={() => save('publish')} className="btn-primary text-xs sm:text-sm">
                  <Save className="w-4 h-4" /> {saving ? 'Publishing...' : 'Save & Publish'}
                </button>
              )}
              <button onClick={() => navigate('/pages')} className="btn-outline text-xs sm:text-sm">
                Cancel
              </button>
            </div>
            <span className="text-[11px] text-slate-400">
              {updatedAt ? `Last updated: ${new Date(updatedAt).toLocaleString()}` : ''}
            </span>
          </div>
        </div>

        {/* Right sidebar previews & score checklist */}
        <div className="xl:col-span-5 space-y-5">
          <div className="zhar-card p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-3">
              <span className="w-5 h-5 rounded-full bg-gradient-to-tr from-blue-500 via-red-400 to-amber-400 text-white text-[11px] font-black flex items-center justify-center">G</span>
              Google Search Preview
            </div>
            <div className="rounded-xl border border-slate-200 p-4 bg-white">
              <div className="text-[11px] text-slate-500 truncate mb-0.5">{form.canonical_url || pageInfo.url}</div>
              <div className="text-[17px] font-medium text-[#1a0dab] leading-snug line-clamp-1">
                {form.meta_title || pageInfo.title}
              </div>
              <p className="text-xs text-slate-600 mt-1 line-clamp-2 leading-relaxed">
                {form.meta_description || 'No meta description set.'}
              </p>
            </div>
          </div>

          <div className="zhar-card p-5">
            <div className="text-sm font-bold text-slate-900 mb-4">SEO Score for this Page</div>
            <div className="flex items-center gap-5">
              <ScoreRing score={liveScore} size={108} strokeWidth={10} />
              <div className="space-y-2.5 flex-1">
                {checks.map((c) => (
                  <div key={c.label} className="flex items-start gap-2 text-xs font-medium text-slate-700">
                    {c.ok ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                    )}
                    <span>{c.label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-2xl bg-[#F4F0FF] border border-brand-100 p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-2.5">
              <Lightbulb className="w-4 h-4 text-brand-600" /> Quick Tips
            </div>
            <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
              <li>Keep your title between 50 – 60 characters.</li>
              <li>Write a unique and compelling meta description (120 – 160 characters).</li>
              <li>Use a canonical URL to avoid duplicate content issues.</li>
              <li>Ensure the page is set to index and follow for better visibility.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
