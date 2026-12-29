import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  Ban,
  Braces,
  Building2,
  CheckCircle2,
  Code2,
  Copy,
  ExternalLink,
  Eye,
  FileText,
  GitFork,
  HelpCircle,
  Info,
  Layers,
  MapPin,
  RotateCcw,
  Save,
  Settings,
  Trash2,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import type { PageRow } from '../types';
import { CodeEditor, LoadingState, StatusBadge } from '../components/ui';

const TEMPLATE_CARDS = [
  { key: 'Organization', label: 'Organization', desc: 'Business or company details', icon: Building2 },
  { key: 'LocalBusiness', label: 'Local Business', desc: 'Business with location details', icon: MapPin },
  { key: 'Service', label: 'Service', desc: 'Service or offering details', icon: Layers },
  { key: 'FAQPage', label: 'FAQ Page', desc: 'Frequently asked questions', icon: HelpCircle },
  { key: 'Article', label: 'Article / Blog', desc: 'Blog or article content', icon: FileText },
  { key: 'BreadcrumbList', label: 'Breadcrumb', desc: 'Site navigation structure', icon: GitFork },
];

export function SchemaPage() {
  const { selectedWebsiteId, selectedWebsite, notify, bumpWorkspace } = useWorkspace();
  const [searchParams] = useSearchParams();
  const [pages, setPages] = useState<PageRow[]>([]);
  const [schemas, setSchemas] = useState<any[]>([]);
  const [templates, setTemplates] = useState<Record<string, any>>({});
  const [selectedPageId, setSelectedPageId] = useState<string>(searchParams.get('page') || '');
  const [activeSchemaId, setActiveSchemaId] = useState<string | null>(null);
  const [mode, setMode] = useState<'default' | 'custom' | 'disabled'>('custom');
  const [schemaType, setSchemaType] = useState('Service');
  const [rawJson, setRawJson] = useState('');
  const [tab, setTab] = useState<'config' | 'preview'>('config');
  const [validation, setValidation] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const loadAll = async () => {
    if (!selectedWebsiteId) return;
    setLoading(true);
    try {
      const [pRes, sRes, tRes] = await Promise.all([
        api.get(`/websites/${selectedWebsiteId}/pages?page_size=50`),
        api.get(`/websites/${selectedWebsiteId}/schemas`),
        api.get('/schemas/templates'),
      ]);
      setPages(pRes.items);
      setSchemas(sRes);
      setTemplates(tRes.templates);

      const paramPage = searchParams.get('page');
      const targetPage =
        paramPage ||
        sRes.find((s: any) => s.page_id)?.page_id ||
        pRes.items.find((p: PageRow) => p.slug === '/digital-marketing')?.id ||
        '';
      setSelectedPageId(targetPage);

      const match = sRes.find((s: any) => (targetPage ? s.page_id === targetPage : !s.page_id));
      if (match) {
        setActiveSchemaId(match.id);
        setMode(match.mode);
        setSchemaType(match.schema_type);
        const text = JSON.stringify(match.json_ld || {}, null, 2);
        setRawJson(text);
        validateRaw(text);
      } else {
        const def = tRes.templates.Service || tRes.templates.Organization;
        const text = JSON.stringify(def, null, 2);
        setActiveSchemaId(null);
        setMode('custom');
        setSchemaType('Service');
        setRawJson(text);
        validateRaw(text);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [selectedWebsiteId]);

  const validateRaw = async (text: string) => {
    try {
      const res = await api.post('/schemas/validate', { raw_json: text });
      setValidation(res);
      return res;
    } catch {
      return null;
    }
  };

  const handleSelectPage = (pid: string) => {
    setSelectedPageId(pid);
    const match = schemas.find((s) => (pid ? s.page_id === pid : !s.page_id));
    if (match) {
      setActiveSchemaId(match.id);
      setMode(match.mode);
      setSchemaType(match.schema_type);
      const txt = JSON.stringify(match.json_ld || {}, null, 2);
      setRawJson(txt);
      validateRaw(txt);
    } else {
      setActiveSchemaId(null);
      setMode('default');
      const def = templates.Organization || {};
      const txt = JSON.stringify(def, null, 2);
      setSchemaType('Organization');
      setRawJson(txt);
      validateRaw(txt);
    }
  };

  const handleFormat = () => {
    try {
      const parsed = JSON.parse(rawJson);
      setRawJson(JSON.stringify(parsed, null, 2));
      notify('Formatted JSON-LD');
    } catch {
      notify('Fix JSON syntax errors before formatting', 'error');
    }
  };

  const handleLoadTemplate = (key: string) => {
    const tpl = templates[key];
    if (!tpl) return;
    setMode('custom');
    setSchemaType(key);
    const text = JSON.stringify(tpl, null, 2);
    setRawJson(text);
    validateRaw(text);
    notify(`Loaded ${key} template`);
  };

  const handleSave = async () => {
    let parsed: Record<string, any> = {};
    if (mode !== 'disabled') {
      try {
        parsed = JSON.parse(rawJson);
      } catch {
        notify('Invalid JSON syntax — please validate before saving', 'error');
        return;
      }
    }
    setSaving(true);
    try {
      if (activeSchemaId) {
        const res = await api.put(`/schemas/${activeSchemaId}`, {
          page_id: selectedPageId || null,
          mode,
          schema_type: schemaType,
          json_ld: parsed,
          action: 'publish',
        });
        setValidation(res.validation);
        notify(res.status === 'Pending Approval' ? 'Schema change submitted for approval' : 'Schema updated!');
      } else {
        const res = await api.post(`/websites/${selectedWebsiteId}/schemas`, {
          page_id: selectedPageId || null,
          mode,
          schema_type: schemaType,
          json_ld: parsed,
          action: 'publish',
        });
        setActiveSchemaId(res.id);
        setValidation(res.validation);
        notify('Schema saved!');
      }
      bumpWorkspace();
      const sRes = await api.get(`/websites/${selectedWebsiteId}/schemas`);
      setSchemas(sRes);
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState label="Loading Schema Management..." />;

  const currentPage = pages.find((p) => p.id === selectedPageId);

  return (
    <div className="space-y-5">
      {/* Header strip matching Screenshot 5 */}
      <div className="zhar-card p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <Link to="/pages" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline">
            <ArrowLeft className="w-4 h-4" /> Back to Pages
          </Link>
          <div className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
            <Code2 className="w-5 h-5" />
          </div>
          <div>
            <select
              value={selectedPageId}
              onChange={(e) => handleSelectPage(e.target.value)}
              className="text-base font-extrabold text-slate-900 bg-transparent focus:outline-none cursor-pointer"
            >
              <option value="">Global Website Default ({selectedWebsite?.name})</option>
              {pages.map((p) => (
                <option key={p.id} value={p.id}>{p.title} ({p.slug})</option>
              ))}
            </select>
            <div className="text-xs text-brand-600 flex items-center gap-1">
              {currentPage ? currentPage.url : selectedWebsite?.domain} <ExternalLink className="w-3 h-3" />
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2.5">
          <StatusBadge
            status={mode === 'custom' ? 'Custom Schema (Active)' : mode === 'disabled' ? 'Schema Disabled' : 'Default Schema'}
            icon={<CheckCircle2 className="w-3.5 h-3.5" />}
          />
          <button onClick={() => handleLoadTemplate('Organization')} className="btn-outline-purple text-xs">
            <RotateCcw className="w-3.5 h-3.5" /> Reset to Default
          </button>
        </div>
      </div>

      {/* Mode tabs */}
      <div className="flex gap-2">
        <button onClick={() => setTab('config')} className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 border ${tab === 'config' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'}`}>
          <Settings className="w-4 h-4" /> Schema Configuration
        </button>
        <button onClick={() => setTab('preview')} className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 border ${tab === 'preview' ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'}`}>
          <Eye className="w-4 h-4" /> Schema Preview
        </button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 zhar-card p-6 space-y-5">
          {tab === 'config' ? (
            <>
              <div>
                <div className="text-sm font-bold text-slate-900 mb-3">Schema Mode</div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {[
                    { id: 'default', title: 'Default Schema', desc: 'Use the system default schema for this page.', icon: Layers },
                    { id: 'custom', title: 'Custom Schema', desc: 'Add your own JSON-LD schema (replaces default).', icon: Code2 },
                    { id: 'disabled', title: 'Disable Schema', desc: 'Do not output any schema for this page.', icon: Ban },
                  ].map((card) => {
                    const Icon = card.icon;
                    const active = mode === card.id;
                    return (
                      <button
                        key={card.id}
                        type="button"
                        onClick={() => setMode(card.id as any)}
                        className={`text-left p-4 rounded-xl border-2 transition-all ${
                          active ? 'border-brand-500 bg-brand-50/40' : 'border-slate-200 bg-white hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-center justify-between mb-2">
                          <Icon className={`w-5 h-5 ${active ? 'text-brand-600' : 'text-slate-500'}`} />
                          <span className={`w-4 h-4 rounded-full border-2 flex items-center justify-center ${active ? 'border-brand-600' : 'border-slate-300'}`}>
                            {active && <span className="w-2 h-2 rounded-full bg-brand-600" />}
                          </span>
                        </div>
                        <div className={`text-sm font-bold ${active ? 'text-brand-700' : 'text-slate-900'}`}>{card.title}</div>
                        <div className="text-[11px] text-slate-500 mt-1 leading-snug">{card.desc}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-sm font-bold text-slate-900">Custom JSON-LD Schema *</label>
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(rawJson);
                      notify('Copied JSON-LD to clipboard');
                    }}
                    className="text-xs font-semibold text-brand-600 hover:underline inline-flex items-center gap-1"
                  >
                    <Copy className="w-3.5 h-3.5" /> Copy
                  </button>
                </div>
                <CodeEditor value={rawJson} onChange={setRawJson} dark rows={15} readOnly={mode === 'disabled'} />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-2">
                  <button onClick={() => validateRaw(rawJson)} className="btn-primary py-2 text-xs">
                    <CheckCircle2 className="w-4 h-4" /> Validate Schema
                  </button>
                  <button onClick={handleFormat} className="btn-outline py-2 text-xs">
                    <Braces className="w-4 h-4" /> Format JSON
                  </button>
                </div>
                <button onClick={() => setRawJson('{\n  \n}')} className="btn-outline py-2 text-xs text-slate-600">
                  <Trash2 className="w-4 h-4" /> Clear
                </button>
              </div>

              <div className="flex items-center gap-2.5 pt-3 border-t border-slate-100">
                <button disabled={saving} onClick={handleSave} className="btn-primary">
                  <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </>
          ) : (
            <div className="space-y-3">
              <div className="text-sm font-bold text-slate-900">Rendered HTML Script Tag</div>
              <pre className="rounded-xl bg-slate-900 text-sky-300 p-4 font-mono text-xs overflow-x-auto leading-relaxed">
{mode === 'disabled'
  ? '<!-- Schema output disabled for this page -->'
  : `<script type="application/ld+json">\n${rawJson}\n</script>`}
              </pre>
            </div>
          )}
        </div>

        {/* Right panel: Validation + 6 Templates matching Screenshot 5 */}
        <div className="xl:col-span-5 space-y-5">
          <div className="zhar-card p-5 space-y-3">
            <div className="text-sm font-bold text-slate-900">Schema Validation</div>
            {validation && (
              <>
                <div
                  className={`rounded-xl p-4 flex items-start gap-3 border ${
                    validation.valid
                      ? 'bg-emerald-50 border-emerald-200/70 text-emerald-900'
                      : 'bg-red-50 border-red-200/70 text-red-900'
                  }`}
                >
                  {validation.valid ? (
                    <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" />
                  ) : (
                    <XCircle className="w-6 h-6 text-red-600 shrink-0" />
                  )}
                  <div>
                    <div className="text-sm font-extrabold">
                      {validation.valid ? 'Valid JSON-LD' : 'Validation Issues Found'}
                    </div>
                    <p className="text-xs opacity-80 mt-0.5">
                      {validation.valid
                        ? 'The schema is properly formatted and eligible for structured data testing.'
                        : validation.errors?.[0] || 'Check JSON syntax and required properties.'}
                    </p>
                  </div>
                </div>
                <div className="space-y-2 pt-1">
                  {(validation.checks || []).map((c: any) => (
                    <div key={c.label} className="flex items-center gap-2 text-xs font-medium text-slate-700">
                      {c.passed ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                      ) : (
                        <XCircle className="w-4 h-4 text-red-500 shrink-0" />
                      )}
                      <span>{c.label}</span>
                    </div>
                  ))}
                  {(validation.warnings || []).map((w: string) => (
                    <div key={w} className="text-[11px] text-amber-700 bg-amber-50 rounded-lg px-2.5 py-1.5 border border-amber-200">
                      {w}
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          <div className="zhar-card p-5">
            <div className="text-sm font-bold text-slate-900">Available Schema Templates</div>
            <p className="text-xs text-slate-500 mb-3">Use a pre-built template and customize it as needed.</p>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              {TEMPLATE_CARDS.map((t) => {
                const Icon = t.icon;
                const active = schemaType === t.key;
                return (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => handleLoadTemplate(t.key)}
                    className={`text-left p-3 rounded-xl border transition-all hover:shadow-sm ${
                      active ? 'border-brand-400 bg-brand-50/50' : 'border-slate-200 bg-white hover:border-slate-300'
                    }`}
                  >
                    <Icon className={`w-4 h-4 mb-1.5 ${active ? 'text-brand-600' : 'text-slate-600'}`} />
                    <div className="text-xs font-bold text-slate-900">{t.label}</div>
                    <div className="text-[10px] text-slate-500 mt-0.5 leading-snug">{t.desc}</div>
                  </button>
                );
              })}
            </div>
            <div className="mt-4 rounded-xl bg-brand-50/70 border border-brand-100 p-3 flex items-start gap-2 text-[11px] text-brand-800">
              <Info className="w-4 h-4 text-brand-600 shrink-0 mt-0.5" />
              After saving, verify structured data eligibility using Google Rich Results Test. Avoid misleading or unsupported markup.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
