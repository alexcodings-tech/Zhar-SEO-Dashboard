import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  Eye,
  RotateCcw,
  Save,
  Trash2,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import type { PageRow } from '../types';
import { LengthPill, LoadingState, PageIcon, StatusBadge } from '../components/ui';

export function SocialSeoPage() {
  const { selectedWebsiteId, notify, bumpWorkspace } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const [pages, setPages] = useState<PageRow[]>([]);
  const [pageId, setPageId] = useState<string>(searchParams.get('page') || '');
  const [pageMeta, setPageMeta] = useState<any>(null);
  const [domain, setDomain] = useState('');
  const [tab, setTab] = useState<'og' | 'twitter'>('og');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    use_custom: true,
    og_title: '',
    og_description: '',
    og_image: '',
    og_image_filename: 'digital-marketing-og.jpg',
    og_image_width: 1200,
    og_image_height: 630,
    og_image_size_kb: 256,
    og_type: 'website',
    og_url: '',
    twitter_card: 'summary_large_image',
    twitter_title: '',
    twitter_description: '',
    twitter_image: '',
  });

  useEffect(() => {
    if (!selectedWebsiteId) return;
    api.get(`/websites/${selectedWebsiteId}/pages?page_size=50`).then((res) => {
      setPages(res.items);
      const param = searchParams.get('page');
      const target =
        (param && res.items.some((p: PageRow) => p.id === param) && param) ||
        res.items.find((p: PageRow) => p.slug === '/digital-marketing')?.id ||
        res.items[0]?.id ||
        '';
      setPageId(target);
    });
  }, [selectedWebsiteId]);

  useEffect(() => {
    if (!pageId) return;
    setLoading(true);
    api
      .get(`/pages/${pageId}/social`)
      .then((res) => {
        setPageMeta(res.page);
        setDomain(res.domain);
        setForm(res.social);
      })
      .finally(() => setLoading(false));
  }, [pageId]);

  const handleSave = async () => {
    setSaving(true);
    try {
      const res = await api.put(`/pages/${pageId}/social`, { ...form, action: 'publish' });
      notify(res.status === 'Pending Approval' ? 'Social metadata submitted for approval' : 'Social metadata saved & published!');
      bumpWorkspace();
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading || !pageMeta) return <LoadingState label="Loading Social Sharing settings..." />;

  const hostLabel = (domain || 'zhar.in').replace(/^https?:\/\//, '').replace(/\/$/, '').toUpperCase();
  const isImageOptimal = form.og_image_width >= 1200 && form.og_image_height >= 630;

  return (
    <div className="space-y-5">
      {/* Header strip matching Screenshot 8 */}
      <div className="zhar-card p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <Link to="/pages" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline">
            <ArrowLeft className="w-4 h-4" /> Back to Page SEO
          </Link>
          <div className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
            <PageIcon name={pageMeta.icon} className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <select
                value={pageId}
                onChange={(e) => {
                  setPageId(e.target.value);
                  setSearchParams({ page: e.target.value });
                }}
                className="text-base font-extrabold text-slate-900 bg-transparent focus:outline-none cursor-pointer"
              >
                {pages.map((p) => (
                  <option key={p.id} value={p.id}>{p.title}</option>
                ))}
              </select>
            </div>
            <a href={pageMeta.url} target="_blank" rel="noreferrer" className="text-xs text-brand-600 hover:underline inline-flex items-center gap-1">
              {pageMeta.url} <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>
        <div className="flex items-center gap-2.5">
          <StatusBadge status={form.use_custom ? 'Custom Social Settings' : 'Default Social Settings'} icon={<CheckCircle2 className="w-3.5 h-3.5" />} />
          <button onClick={() => setForm({ ...form, use_custom: false })} className="btn-outline-purple text-xs">
            <RotateCcw className="w-3.5 h-3.5" /> Reset to Default
          </button>
        </div>
      </div>

      {/* OG / Twitter tabs */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setTab('og')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border ${
            tab === 'og' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'
          }`}
        >
          <span className="w-5 h-5 rounded-full bg-[#1877F2] text-white text-[11px] font-black flex items-center justify-center">f</span>
          Open Graph (Facebook, LinkedIn, WhatsApp)
        </button>
        <button
          onClick={() => setTab('twitter')}
          className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border ${
            tab === 'twitter' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'
          }`}
        >
          <span className="font-black text-slate-900">𝕏</span> Twitter / X Card
        </button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-6 zhar-card p-6 space-y-5">
          {tab === 'og' ? (
            <>
              <div>
                <h2 className="text-base font-extrabold text-slate-900">Open Graph (OG) Settings</h2>
                <p className="text-xs text-slate-500">Control how this page appears when shared on Facebook, LinkedIn, WhatsApp and other platforms.</p>
              </div>
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-slate-700">OG Title *</label>
                  <LengthPill len={form.og_title.length} min={25} max={95} />
                </div>
                <input value={form.og_title} onChange={(e) => setForm({ ...form, og_title: e.target.value, use_custom: true })} className="zhar-input" />
              </div>
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-slate-700">OG Description *</label>
                  <LengthPill len={form.og_description.length} min={70} max={200} />
                </div>
                <textarea rows={3} value={form.og_description} onChange={(e) => setForm({ ...form, og_description: e.target.value, use_custom: true })} className="zhar-input resize-none" />
              </div>
              <div>
                <label className="zhar-label">OG Image *</label>
                <div className="flex flex-wrap gap-4 items-center p-3 rounded-xl border border-slate-200 bg-slate-50/50">
                  <div className="w-44 h-24 rounded-xl overflow-hidden bg-navy-950 shrink-0 flex items-center justify-center">
                    {form.og_image ? (
                      <img src={form.og_image} alt="OG preview" className="w-full h-full object-cover" />
                    ) : (
                      <span className="text-white text-xs font-bold">No image</span>
                    )}
                  </div>
                  <div className="space-y-1.5 flex-1 min-w-[160px]">
                    <div className="text-xs font-bold text-slate-800 truncate">{form.og_image_filename}</div>
                    <div className="text-[11px] text-slate-500">
                      {form.og_image_width} × {form.og_image_height} px ({form.og_image_size_kb} KB)
                    </div>
                    <div className={`text-[11px] font-semibold flex items-center gap-1 ${isImageOptimal ? 'text-emerald-600' : 'text-amber-600'}`}>
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {isImageOptimal ? 'Image is optimized' : 'Recommend 1200 × 630 px'}
                    </div>
                    <div className="flex gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => {
                          const url = prompt('Enter OG Image URL (https://...):', form.og_image);
                          if (url !== null) setForm({ ...form, og_image: url, use_custom: true });
                        }}
                        className="btn-outline-purple py-1 px-2.5 text-xs"
                      >
                        <Upload className="w-3.5 h-3.5" /> Change Image
                      </button>
                      <button type="button" onClick={() => setForm({ ...form, og_image: '' })} className="btn-outline py-1 px-2.5 text-xs text-red-600">
                        <Trash2 className="w-3.5 h-3.5" /> Remove
                      </button>
                    </div>
                  </div>
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="zhar-label">OG Type</label>
                  <select value={form.og_type} onChange={(e) => setForm({ ...form, og_type: e.target.value })} className="zhar-input">
                    <option value="website">Website</option>
                    <option value="article">Article</option>
                    <option value="product">Product</option>
                  </select>
                </div>
                <div>
                  <label className="zhar-label">OG URL (optional)</label>
                  <input value={form.og_url} onChange={(e) => setForm({ ...form, og_url: e.target.value })} className="zhar-input font-mono text-xs" />
                </div>
              </div>
            </>
          ) : (
            <>
              <div>
                <h2 className="text-base font-extrabold text-slate-900">Twitter / X Card Settings</h2>
                <p className="text-xs text-slate-500">Customize preview cards when shared on X (Twitter).</p>
              </div>
              <div>
                <label className="zhar-label">Card Type</label>
                <select value={form.twitter_card} onChange={(e) => setForm({ ...form, twitter_card: e.target.value, use_custom: true })} className="zhar-input">
                  <option value="summary_large_image">Summary Large Image</option>
                  <option value="summary">Summary</option>
                </select>
              </div>
              <div>
                <label className="zhar-label">Twitter Title</label>
                <input value={form.twitter_title} onChange={(e) => setForm({ ...form, twitter_title: e.target.value, use_custom: true })} className="zhar-input" />
              </div>
              <div>
                <label className="zhar-label">Twitter Description</label>
                <textarea rows={3} value={form.twitter_description} onChange={(e) => setForm({ ...form, twitter_description: e.target.value, use_custom: true })} className="zhar-input resize-none" />
              </div>
              <div>
                <label className="zhar-label">Twitter Image URL</label>
                <input value={form.twitter_image} onChange={(e) => setForm({ ...form, twitter_image: e.target.value, use_custom: true })} className="zhar-input font-mono text-xs" placeholder="Leave blank to inherit OG Image" />
              </div>
            </>
          )}

          <div className="flex gap-2.5 pt-2 border-t border-slate-100">
            <button disabled={saving} onClick={handleSave} className="btn-primary">
              <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </div>

        {/* Right Live Social Previews matching Screenshot 8 */}
        <div className="xl:col-span-6 zhar-card p-6 space-y-5">
          <div>
            <div className="flex items-center gap-2 text-base font-extrabold text-slate-900">
              <Eye className="w-5 h-5 text-brand-600" /> Social Sharing Previews
            </div>
            <p className="text-xs text-slate-500">See how your page will look when shared on different platforms.</p>
          </div>

          {/* Facebook / WhatsApp / LinkedIn */}
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-slate-800 mb-2">
              <span className="w-5 h-5 rounded-full bg-[#1877F2] text-white text-[10px] font-black flex items-center justify-center">f</span>
              Facebook / WhatsApp / LinkedIn Preview
            </div>
            <div className="rounded-2xl border border-slate-200 overflow-hidden bg-white shadow-sm">
              <div className="h-52 bg-navy-950 relative overflow-hidden">
                {form.og_image ? (
                  <img src={form.og_image} alt="Preview" className="w-full h-full object-cover" />
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-white font-bold">No Image Selected</div>
                )}
              </div>
              <div className="p-4 bg-slate-50/70">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{hostLabel}</div>
                <div className="text-sm font-extrabold text-slate-900 mt-0.5 line-clamp-1">{form.og_title || pageMeta.title}</div>
                <div className="text-xs text-slate-600 mt-1 line-clamp-2">{form.og_description}</div>
              </div>
            </div>
          </div>

          {/* X / Twitter Card */}
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-slate-800 mb-2">
              <span className="font-black text-slate-900">𝕏</span> X (Twitter) Card Preview
            </div>
            <div className="rounded-2xl border border-slate-200 overflow-hidden bg-white shadow-sm grid grid-cols-12">
              <div className="col-span-4 bg-navy-950 min-h-[112px] overflow-hidden">
                {(form.twitter_image || form.og_image) ? (
                  <img src={form.twitter_image || form.og_image} alt="X Preview" className="w-full h-full object-cover" />
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-white text-xs">No image</div>
                )}
              </div>
              <div className="col-span-8 p-3.5 flex flex-col justify-center">
                <div className="text-sm font-bold text-slate-900 line-clamp-1">{form.twitter_title || form.og_title || pageMeta.title}</div>
                <div className="text-xs text-slate-600 mt-1 line-clamp-2">{form.twitter_description || form.og_description}</div>
                <div className="text-[11px] text-slate-400 mt-1.5 lowercase">{hostLabel}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
