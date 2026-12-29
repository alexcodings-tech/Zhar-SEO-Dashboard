import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle2, Save, SlidersHorizontal, Sparkles, XCircle, Zap } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';

export function SettingsPage() {
  const { user, can, refreshUser } = useAuth();
  const { notify } = useWorkspace();
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [prefs, setPrefs] = useState<Record<string, any>>(user?.notification_preferences || {});
  const [aiCfg, setAiCfg] = useState<any>({
    enabled: true,
    provider: 'ollama',
    base_url: 'http://localhost:11434/v1',
    model: 'qwen3:8b',
    temperature: 0.4,
    has_api_key: false,
    api_key_hint: '',
    presets: {},
  });
  const [aiKeyInput, setAiKeyInput] = useState('');
  const [testingAi, setTestingAi] = useState(false);
  const [savingAi, setSavingAi] = useState(false);
  const [aiTestResult, setAiTestResult] = useState<any>(null);

  useEffect(() => {
    api.get('/settings/scoring-weights').then((r) => setWeights(r.weights));
    api.get('/ai/config').then((r) => setAiCfg(r)).catch(() => {});
  }, []);

  const totalWeight = Object.values(weights).reduce((s, v) => s + Number(v || 0), 0);

  const saveAi = async () => {
    setSavingAi(true);
    try {
      const payload: any = {
        enabled: aiCfg.enabled,
        provider: aiCfg.provider,
        base_url: aiCfg.base_url,
        model: aiCfg.model,
        temperature: Number(aiCfg.temperature),
      };
      if (aiKeyInput.trim()) payload.api_key = aiKeyInput.trim();
      const saved = await api.put('/ai/config', payload);
      setAiCfg(saved);
      setAiKeyInput('');
      notify('Qwen 3 AI configuration saved!');
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setSavingAi(false);
    }
  };

  const testAi = async () => {
    setTestingAi(true);
    setAiTestResult(null);
    try {
      // Save current edits first if permitted so test reflects what user sees
      if (can('manage_integrations')) {
        const payload: any = {
          enabled: aiCfg.enabled,
          provider: aiCfg.provider,
          base_url: aiCfg.base_url,
          model: aiCfg.model,
          temperature: Number(aiCfg.temperature),
        };
        if (aiKeyInput.trim()) payload.api_key = aiKeyInput.trim();
        await api.put('/ai/config', payload);
        setAiKeyInput('');
      }
      const res = await api.post('/ai/test');
      setAiTestResult(res);
      notify(res.ok ? `Connected to ${res.model} (${res.latency_ms} ms)` : res.error, res.ok ? 'success' : 'error');
    } catch (err: any) {
      setAiTestResult({ ok: false, error: err.message });
      notify(err.message, 'error');
    } finally {
      setTestingAi(false);
    }
  };

  const saveWeights = async () => {
    try {
      await api.put('/settings/scoring-weights', { weights });
      notify('SEO scoring weights updated!');
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const savePrefs = async () => {
    try {
      await api.put('/settings/notifications', { preferences: prefs });
      await refreshUser();
      notify('Notification preferences saved!');
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      {/* Qwen 3 AI Engine Configuration */}
      <div className="zhar-card p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-brand-600" /> AI & SEO Recommendation Engine
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Works instantly on <strong>all systems</strong> with zero commands. Use the built-in optimizer immediately, or switch to Qwen 3, Gemini, Groq, OpenAI, OpenRouter, or DashScope anytime.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {can('manage_integrations') && (
              <>
                <button disabled={testingAi} onClick={testAi} className="btn-outline-purple py-2 text-xs">
                  <Zap className="w-4 h-4" /> {testingAi ? 'Testing...' : 'Test Connection'}
                </button>
                <button disabled={savingAi} onClick={saveAi} className="btn-primary py-2 text-xs">
                  <Save className="w-4 h-4" /> {savingAi ? 'Saving...' : 'Save AI Config'}
                </button>
              </>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          <div>
            <label className="zhar-label">Provider Preset</label>
            <select
              disabled={!can('manage_integrations')}
              value={aiCfg.provider}
              onChange={(e) => {
                const p = e.target.value;
                const preset = aiCfg.presets?.[p];
                setAiCfg({
                  ...aiCfg,
                  provider: p,
                  base_url: preset?.base_url ?? aiCfg.base_url,
                  model: preset?.model ?? aiCfg.model,
                });
              }}
              className="zhar-input text-xs"
            >
              <option value="builtin">Built-in SEO Optimizer (No Key · Instant)</option>
              <option value="openrouter">OpenRouter (Qwen 3 · Any Cloud LLM)</option>
              <option value="groq">Groq Cloud (Fast Qwen 3 / Llama)</option>
              <option value="gemini">Google Gemini (Cloud API)</option>
              <option value="openai">OpenAI (GPT-4o mini / GPT-4.1)</option>
              <option value="dashscope">Alibaba DashScope (Official Qwen Cloud)</option>
              <option value="custom">Custom OpenAI-Compatible Endpoint</option>
            </select>
          </div>
          <div>
            <label className="zhar-label">Base URL (OpenAI-compatible)</label>
            <input
              disabled={!can('manage_integrations') || aiCfg.provider === 'builtin'}
              value={aiCfg.base_url || ''}
              onChange={(e) => setAiCfg({ ...aiCfg, base_url: e.target.value })}
              className="zhar-input font-mono text-xs disabled:bg-slate-50 disabled:text-slate-400"
              placeholder={aiCfg.provider === 'builtin' ? 'Not needed (built-in engine)' : 'https://openrouter.ai/api/v1'}
            />
          </div>
          <div>
            <label className="zhar-label">Model Name</label>
            <input
              disabled={!can('manage_integrations') || aiCfg.provider === 'builtin'}
              value={aiCfg.model || ''}
              onChange={(e) => setAiCfg({ ...aiCfg, model: e.target.value })}
              className="zhar-input font-mono text-xs disabled:bg-slate-50 disabled:text-slate-400"
              placeholder="zhar-seo-rules-v1"
            />
          </div>
          <div>
            <label className="zhar-label">
              API Key {aiCfg.provider === 'builtin' ? '(not required)' : aiCfg.has_api_key ? `(saved: ${aiCfg.api_key_hint})` : ''}
            </label>
            <input
              type="password"
              disabled={!can('manage_integrations') || aiCfg.provider === 'builtin'}
              value={aiKeyInput}
              onChange={(e) => setAiKeyInput(e.target.value)}
              className="zhar-input font-mono text-xs disabled:bg-slate-50 disabled:text-slate-400"
              placeholder={aiCfg.provider === 'builtin' ? 'No API key needed' : aiCfg.has_api_key ? 'Leave blank to keep existing key' : 'sk-...'}
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              disabled={!can('manage_integrations')}
              checked={Boolean(aiCfg.enabled)}
              onChange={(e) => setAiCfg({ ...aiCfg, enabled: e.target.checked })}
              className="accent-brand-600 w-4 h-4"
            />
            Enable Qwen 3 SEO recommendations across Page Editor & Pages list
          </label>
          <div className="flex items-center gap-2 text-xs text-slate-600">
            <span>Temperature:</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.1}
              disabled={!can('manage_integrations')}
              value={aiCfg.temperature ?? 0.4}
              onChange={(e) => setAiCfg({ ...aiCfg, temperature: Number(e.target.value) })}
              className="w-24 accent-brand-600"
            />
            <span className="font-mono font-bold text-slate-800">{Number(aiCfg.temperature ?? 0.4).toFixed(1)}</span>
          </div>
        </div>

        {aiTestResult && (
          <div
            className={`rounded-xl p-3 text-xs flex items-start gap-2 border ${
              aiTestResult.ok
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                : 'bg-red-50 border-red-200 text-red-700'
            }`}
          >
            {aiTestResult.ok ? (
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-600" />
            ) : (
              <XCircle className="w-4 h-4 shrink-0 mt-0.5 text-red-600" />
            )}
            <span>
              {aiTestResult.ok
                ? `Connected to ${aiTestResult.model} in ${aiTestResult.latency_ms} ms (reply: "${aiTestResult.reply}")`
                : aiTestResult.error}
            </span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
      <div className="zhar-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <SlidersHorizontal className="w-4 h-4 text-brand-600" /> SEO Scoring Weights
            </h2>
            <p className="text-xs text-slate-500">Configurable weighted methodology (total: {totalWeight} pts).</p>
          </div>
          {can('platform_settings') && (
            <button onClick={saveWeights} className="btn-primary py-2 text-xs">
              <Save className="w-4 h-4" /> Save Weights
            </button>
          )}
        </div>
        <div className="space-y-3">
          {Object.entries(weights).map(([cat, val]) => (
            <div key={cat} className="flex items-center gap-4 text-xs">
              <span className="w-40 font-semibold text-slate-700">{cat}</span>
              <input
                type="range"
                min={0}
                max={40}
                disabled={!can('platform_settings')}
                value={val}
                onChange={(e) => setWeights({ ...weights, [cat]: Number(e.target.value) })}
                className="flex-1 accent-brand-600"
              />
              <span className="w-10 text-right font-extrabold text-slate-900">{val}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="zhar-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <Bell className="w-4 h-4 text-brand-600" /> Notification Preferences
            </h2>
            <p className="text-xs text-slate-500">Control in-app, email, and webhook alerts for your account.</p>
          </div>
          <button onClick={savePrefs} className="btn-primary py-2 text-xs">
            <Save className="w-4 h-4" /> Save
          </button>
        </div>
        <div className="space-y-2.5">
          {[
            { key: 'in_app', label: 'In-app Notifications' },
            { key: 'email', label: 'Email Notifications' },
            { key: 'critical_issues', label: 'New Critical SEO Issues' },
            { key: 'audit_complete', label: 'Scheduled Audit Completion' },
            { key: 'publishing', label: 'Publishing Success / Failure' },
            { key: 'approvals', label: 'Approval Requests & Decisions' },
            { key: 'integration_errors', label: 'CMS Integration & Credential Errors' },
          ].map((item) => (
            <label key={item.key} className="flex items-center justify-between p-2.5 rounded-xl border border-slate-100 text-xs cursor-pointer">
              <span className="font-semibold text-slate-700">{item.label}</span>
              <input
                type="checkbox"
                checked={Boolean(prefs[item.key])}
                onChange={(e) => setPrefs({ ...prefs, [item.key]: e.target.checked })}
                className="accent-brand-600 w-4 h-4"
              />
            </label>
          ))}
        </div>
        <div>
          <label className="zhar-label">Optional Webhook URL</label>
          <input
            value={prefs.webhook_url || ''}
            onChange={(e) => setPrefs({ ...prefs, webhook_url: e.target.value })}
            className="zhar-input font-mono text-xs"
            placeholder="https://hooks.slack.com/services/..."
          />
        </div>
      </div>
      </div>
    </div>
  );
}
