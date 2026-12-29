import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Code2,
  Eye,
  Info,
  RotateCcw,
  Save,
  Settings,
  Share2,
  SlidersHorizontal,
} from 'lucide-react';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import { LengthPill, LoadingState, StatusBadge } from '../components/ui';

export function GlobalSeoPage() {
  const { selectedWebsiteId, selectedWebsite, notify, bumpWorkspace } = useWorkspace();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [tab, setTab] = useState<'general' | 'social' | 'schema' | 'advanced'>('general');
  const [form, setForm] = useState<any>({
    website_name: '',
    default_title: '',
    default_description: '',
    title_separator: '–',
    default_language: 'en-IN',
    default_canonical_url: '',
    default_og_title: '',
    default_og_description: '',
    default_og_image: '',
    default_twitter_card: 'summary_large_image',
    default_twitter_handle: '',
    default_schema_type: 'Organization',
    default_schema_json: {},
    robots_default_index: true,
    robots_default_follow: true,
    hreflang_enabled: false,
    trailing_slash: true,
  });
  const [original, setOriginal] = useState<any>(null);

  useEffect(() => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    api
      .get(`/websites/${selectedWebsiteId}/settings`)
      .then((res) => {
        setForm(res);
        setOriginal(res);
      })
      .finally(() => setLoading(false));
  }, [selectedWebsiteId]);

  const handleSave = async () => {
    setSaving(true);
    try {
      const payload = { ...form, action: 'publish' };
      const res = await api.put(`/websites/${selectedWebsiteId}/settings`, payload);
      notify(res.status === 'Pending Approval' ? 'Global settings submitted for approval' : 'Global SEO settings saved!');
      bumpWorkspace();
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState label="Loading Global SEO settings..." />;

  return (
    <div className="space-y-5">
      {/* Top tab & action bar matching Screenshot 4 */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: 'general', label: 'General SEO', icon: Settings },
            { id: 'social', label: 'Open Graph & Social', icon: Share2 },
            { id: 'schema', label: 'Schema (Structured Data)', icon: Code2 },
            { id: 'advanced', label: 'Advanced', icon: SlidersHorizontal },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as any)}
                className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border transition-all ${
                  tab === t.id
                    ? 'bg-brand-50 border-brand-300 text-brand-700'
                    : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                }`}
              >
                <Icon className="w-4 h-4" /> {t.label}
              </button>
            );
          })}
        </div>
        <div className="flex items-center gap-2.5">
          <button onClick={() => original && setForm(original)} className="btn-outline text-xs sm:text-sm py-2">
            <RotateCcw className="w-4 h-4" /> Reset to Default
          </button>
          <button disabled={saving} onClick={handleSave} className="btn-primary text-xs sm:text-sm py-2">
            <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Changes'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Form Card */}
        <div className="xl:col-span-7 zhar-card p-6 space-y-5">
          {tab === 'general' && (
            <>
              <div>
                <h2 className="text-base font-extrabold text-slate-900">General SEO (Default)</h2>
                <p className="text-xs text-slate-500">Set the default meta information for your website.</p>
              </div>
              <div>
                <label className="zhar-label">Website Name *</label>
                <input value={form.website_name || ''} onChange={(e) => setForm({ ...form, website_name: e.target.value })} className="zhar-input" />
              </div>
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-slate-700">Default Meta Title *</label>
                  <LengthPill len={(form.default_title || '').length} min={40} max={60} />
                </div>
                <input value={form.default_title || ''} onChange={(e) => setForm({ ...form, default_title: e.target.value })} className="zhar-input" />
              </div>
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-slate-700">Default Meta Description *</label>
                  <LengthPill len={(form.default_description || '').length} min={110} max={160} />
                </div>
                <textarea rows={4} value={form.default_description || ''} onChange={(e) => setForm({ ...form, default_description: e.target.value })} className="zhar-input resize-none" />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="zhar-label">Title Separator</label>
                  <select value={form.title_separator || '–'} onChange={(e) => setForm({ ...form, title_separator: e.target.value })} className="zhar-input">
                    <option value="–">– (Hyphen / En-dash)</option>
                    <option value="|">| (Pipe)</option>
                    <option value="—">— (Em-dash)</option>
                    <option value="·">· (Dot)</option>
                  </select>
                </div>
                <div>
                  <label className="zhar-label">Default Language</label>
                  <select value={form.default_language || 'en-IN'} onChange={(e) => setForm({ ...form, default_language: e.target.value })} className="zhar-input">
                    <option value="en-IN">en-IN (English – India)</option>
                    <option value="en-US">en-US (English – US)</option>
                    <option value="en-GB">en-GB (English – UK)</option>
                    <option value="ta-IN">ta-IN (Tamil – India)</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="zhar-label">Default Canonical URL</label>
                <input value={form.default_canonical_url || ''} onChange={(e) => setForm({ ...form, default_canonical_url: e.target.value })} className="zhar-input font-mono text-xs" />
              </div>
              <div className="rounded-xl bg-brand-50/70 border border-brand-100 px-3.5 py-2.5 flex items-center gap-2 text-xs font-medium text-brand-800">
                <Info className="w-4 h-4 text-brand-600 shrink-0" />
                These are global defaults. You can override them for individual pages in Page SEO Management.
              </div>
            </>
          )}

          {tab === 'social' && (
            <div className="space-y-4">
              <h2 className="text-base font-extrabold text-slate-900">Default Social Sharing (OG & X)</h2>
              <div>
                <label className="zhar-label">Default OG Title</label>
                <input value={form.default_og_title || ''} onChange={(e) => setForm({ ...form, default_og_title: e.target.value })} className="zhar-input" />
              </div>
              <div>
                <label className="zhar-label">Default OG Description</label>
                <textarea rows={3} value={form.default_og_description || ''} onChange={(e) => setForm({ ...form, default_og_description: e.target.value })} className="zhar-input" />
              </div>
              <div>
                <label className="zhar-label">Default OG Image URL (1200×630 recommended)</label>
                <input value={form.default_og_image || ''} onChange={(e) => setForm({ ...form, default_og_image: e.target.value })} className="zhar-input font-mono text-xs" />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="zhar-label">Twitter Card Type</label>
                  <select value={form.default_twitter_card || 'summary_large_image'} onChange={(e) => setForm({ ...form, default_twitter_card: e.target.value })} className="zhar-input">
                    <option value="summary_large_image">summary_large_image</option>
                    <option value="summary">summary</option>
                  </select>
                </div>
                <div>
                  <label className="zhar-label">X / Twitter Handle</label>
                  <input value={form.default_twitter_handle || ''} onChange={(e) => setForm({ ...form, default_twitter_handle: e.target.value })} className="zhar-input" placeholder="@zhartech" />
                </div>
              </div>
            </div>
          )}

          {tab === 'schema' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-extrabold text-slate-900">Default Schema Template</h2>
                <button onClick={() => navigate('/schema')} className="btn-outline-purple text-xs">
                  Open Full Schema Editor
                </button>
              </div>
              <div>
                <label className="zhar-label">Default @type</label>
                <select value={form.default_schema_type || 'Organization'} onChange={(e) => setForm({ ...form, default_schema_type: e.target.value })} className="zhar-input">
                  <option value="Organization">Organization</option>
                  <option value="LocalBusiness">LocalBusiness</option>
                  <option value="WebSite">WebSite</option>
                </select>
              </div>
              <pre className="rounded-xl bg-slate-900 text-emerald-300 p-4 font-mono text-xs overflow-x-auto">
                {JSON.stringify(form.default_schema_json || {}, null, 2)}
              </pre>
            </div>
          )}

          {tab === 'advanced' && (
            <div className="space-y-4">
              <h2 className="text-base font-extrabold text-slate-900">Advanced Crawling Defaults</h2>
              {[
                { key: 'robots_default_index', label: 'Default Robots Index', desc: 'Allow newly created pages to be indexed by default.' },
                { key: 'robots_default_follow', label: 'Default Robots Follow', desc: 'Allow search engines to follow links by default.' },
                { key: 'trailing_slash', label: 'Enforce Trailing Slash', desc: 'Normalize canonical URLs with a trailing slash.' },
                { key: 'hreflang_enabled', label: 'Enable Hreflang Tags', desc: 'Emit alternate language tags for multi-region SEO.' },
              ].map((sw) => (
                <div key={sw.key} className="flex items-center justify-between p-3.5 rounded-xl border border-slate-200/80">
                  <div>
                    <div className="text-sm font-bold text-slate-900">{sw.label}</div>
                    <div className="text-xs text-slate-500">{sw.desc}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setForm({ ...form, [sw.key]: !form[sw.key] })}
                    className={`w-11 h-6 rounded-full p-0.5 transition-colors ${form[sw.key] ? 'bg-brand-600' : 'bg-slate-300'}`}
                  >
                    <div className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${form[sw.key] ? 'translate-x-5' : ''}`} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right Live Preview Stack matching Screenshot 4 */}
        <div className="xl:col-span-5 space-y-5">
          <div className="zhar-card p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-3">
              <span className="w-5 h-5 rounded-full bg-gradient-to-tr from-blue-500 via-red-400 to-amber-400 text-white text-[11px] font-black flex items-center justify-center">G</span>
              Google Search Preview
            </div>
            <div className="rounded-xl border border-slate-200 p-4 bg-white">
              <div className="text-[11px] text-slate-500 mb-0.5">{form.default_canonical_url || selectedWebsite?.domain}</div>
              <div className="text-base font-medium text-[#1a0dab] truncate">{form.default_title}</div>
              <p className="text-xs text-slate-600 mt-1 line-clamp-2">{form.default_description}</p>
            </div>
          </div>

          <div className="zhar-card p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-3">
              <span className="w-5 h-5 rounded-full bg-[#1877F2] text-white text-[11px] font-black flex items-center justify-center">f</span>
              Social Sharing Preview (Open Graph)
            </div>
            <div className="rounded-xl border border-slate-200 overflow-hidden bg-slate-50 grid grid-cols-12">
              <div className="col-span-5 bg-navy-950 relative min-h-[110px] flex items-center justify-center overflow-hidden">
                {form.default_og_image ? (
                  <img src={form.default_og_image} alt="OG preview" className="w-full h-full object-cover opacity-85" />
                ) : (
                  <span className="text-white font-extrabold text-lg">ZHAR<span className="text-brand-400">.</span></span>
                )}
              </div>
              <div className="col-span-7 p-3 flex flex-col justify-center">
                <div className="text-xs font-bold text-slate-900 line-clamp-2">{form.default_og_title || form.default_title}</div>
                <div className="text-[11px] text-slate-500 line-clamp-2 mt-1">{form.default_og_description || form.default_description}</div>
                <div className="text-[10px] text-slate-400 uppercase mt-1.5">{selectedWebsite?.domain?.replace(/^https?:\/\//, '').replace(/\/$/, '')}</div>
              </div>
            </div>
          </div>

          <div className="zhar-card p-5">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Code2 className="w-4 h-4 text-brand-600" /> Active Schema (Default)
              </div>
              <StatusBadge status={`${form.default_schema_type || 'Organization'} Schema`} />
            </div>
            <div className="relative">
              <button onClick={() => navigate('/schema')} className="absolute top-2.5 right-2.5 px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-[11px] font-semibold text-slate-700 inline-flex items-center gap-1 hover:bg-slate-50">
                <Eye className="w-3 h-3" /> View / Edit
              </button>
              <pre className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 font-mono text-[11px] text-slate-700 overflow-x-auto leading-relaxed">
                {JSON.stringify(form.default_schema_json || {}, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
