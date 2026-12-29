import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Download, Lock, Plug, Trash2, XCircle } from 'lucide-react';
import { api, downloadWithAuth } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import { LoadingState, Modal, StatusBadge } from '../components/ui';

export function IntegrationsPage() {
  const { selectedWebsiteId, selectedWebsite, refreshWebsites, notify } = useWorkspace();
  const { can } = useAuth();
  const [catalog, setCatalog] = useState<any[]>([]);
  const [capLabels, setCapLabels] = useState<{ key: string; label: string }[]>([]);
  const [activeList, setActiveList] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [connectModal, setConnectModal] = useState<any>(null);
  const [form, setForm] = useState({ endpoint_url: '', mode: 'sandbox', api_key: '', api_secret: '', username: '', application_password: '', access_token: '' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const cat = await api.get('/integrations/catalog');
      setCatalog(cat.connectors);
      setCapLabels(cat.capability_labels);
      if (selectedWebsiteId) {
        const ints = await api.get(`/websites/${selectedWebsiteId}/integrations`);
        setActiveList(ints);
      } else {
        setActiveList([]);
      }
    } finally {
      setLoading(false);
    }
  }, [selectedWebsiteId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!connectModal) return;
    const credentials: Record<string, any> = {};
    if (connectModal.provider === 'wordpress') {
      credentials.username = form.username;
      credentials.application_password = form.application_password;
    } else if (connectModal.provider === 'shopify') {
      credentials.access_token = form.access_token;
    } else {
      credentials.api_key = form.api_key;
      if (form.api_secret) {
        credentials.api_secret = form.api_secret;
      }
      credentials.supports_robots = true;
    }
    try {
      const res = await api.post(`/websites/${selectedWebsiteId}/integrations`, {
        provider: connectModal.provider,
        display_name: connectModal.display_name,
        endpoint_url: form.endpoint_url,
        mode: form.mode,
        credentials,
      });
      notify(res.validation_message, res.status === 'Connected' ? 'success' : 'error');
      setConnectModal(null);
      refreshWebsites();
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleRevoke = async (id: string) => {
    await api.delete(`/websites/${selectedWebsiteId}/integrations/${id}`);
    notify('Credentials revoked & removed from vault', 'info');
    refreshWebsites();
    load();
  };

  if (loading) return <LoadingState label="Loading CMS connectors..." />;

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-brand-50/70 border border-brand-100 p-4 flex flex-col sm:flex-row sm:items-center gap-3 text-xs text-brand-900">
        <Lock className="w-5 h-5 text-brand-600 shrink-0" />
        <span>
          <strong>Encrypted Credential Vault:</strong> API secrets{selectedWebsite ? <> for <strong>{selectedWebsite.name}</strong></> : ''} are encrypted at rest with Fernet AES/HMAC and never exposed in frontend responses. Install one of the bridge kits below on your real website to publish SEO changes live.
        </span>
      </div>

      {/* Downloadable Starter Kits & How-to-Connect Guide */}
      <div className="zhar-card p-5 space-y-4">
        <div>
          <h2 className="text-base font-extrabold text-slate-900">How to Connect Your Live Website</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            This platform cannot modify a live site until you install the bridge endpoint or grant API credentials on that site.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-slate-200 p-4 flex flex-col justify-between gap-3">
            <div>
              <div className="text-sm font-bold text-slate-900">Option A: WordPress Site</div>
              <ol className="text-xs text-slate-600 list-decimal pl-4 mt-1.5 space-y-1">
                <li>Download and upload <code className="font-mono text-brand-700">zhar-seo-bridge.php</code> to <code className="font-mono">/wp-content/plugins/</code> and activate it.</li>
                <li>Add <code className="font-mono">define('ZHAR_SEO_PLUGIN_TOKEN', 'your-secret');</code> to <code className="font-mono">wp-config.php</code>.</li>
                <li>Click <strong>Connect</strong> on WordPress below, select <strong>Live HTTP</strong>, and enter your site URL + credentials.</li>
              </ol>
            </div>
            <button
              onClick={() => downloadWithAuth('/integrations/kit/wordpress', 'zhar-seo-bridge.php')}
              className="btn-outline-purple py-2 text-xs self-start"
            >
              <Download className="w-4 h-4" /> Download WordPress Bridge Plugin
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 p-4 flex flex-col justify-between gap-3">
            <div>
              <div className="text-sm font-bold text-slate-900">Option B: Custom React / Next.js / Node Site</div>
              <ol className="text-xs text-slate-600 list-decimal pl-4 mt-1.5 space-y-1">
                <li>Mount <code className="font-mono text-brand-700">zhar-seo-endpoint.js</code> on your site&apos;s backend server.</li>
                <li>Set <code className="font-mono">ZHAR_API_KEY</code> and <code className="font-mono">ZHAR_API_SECRET</code> env variables (HMAC-SHA256 verified).</li>
                <li>Connect it below in <strong>Live HTTP</strong> mode so publishing jobs update your live metadata store.</li>
              </ol>
            </div>
            <button
              onClick={() => downloadWithAuth('/integrations/kit/custom-api', 'zhar-seo-endpoint.js')}
              className="btn-outline-purple py-2 text-xs self-start"
            >
              <Download className="w-4 h-4" /> Download Custom API Endpoint Kit
            </button>
          </div>
        </div>
      </div>

      {/* Connector Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {catalog.map((conn) => {
          const connected = activeList.find((i) => i.provider === conn.provider);
          return (
            <div key={conn.provider} className="zhar-card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center">
                      <Plug className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="font-extrabold text-slate-900">{conn.display_name}</div>
                      <div className="text-[11px] text-slate-500">{conn.integration_approach}</div>
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600">{conn.priority}</span>
                </div>

                <div className="mt-3 flex items-center justify-between">
                  <StatusBadge status={connected?.status || 'Disconnected'} />
                  {connected?.mode && <span className="text-[10px] font-bold uppercase text-slate-400">{connected.mode} mode</span>}
                </div>

                {connected?.credentials_hint && Object.keys(connected.credentials_hint).length > 0 && (
                  <div className="mt-3 rounded-xl bg-slate-50 border border-slate-100 p-2.5 text-[11px] font-mono text-slate-600 space-y-0.5">
                    {Object.entries(connected.credentials_hint).map(([k, v]) => (
                      <div key={k} className="truncate"><span className="text-slate-400">{k}:</span> {String(v)}</div>
                    ))}
                  </div>
                )}
              </div>

              {can('manage_integrations') && (
                <div className="flex gap-2">
                  <button
                    onClick={() => {
                      setConnectModal(conn);
                      setForm({
                        endpoint_url: connected?.endpoint_url || selectedWebsite?.domain || '',
                        mode: connected?.mode || 'sandbox',
                        api_key: '',
                        api_secret: '',
                        username: '',
                        application_password: '',
                        access_token: '',
                      });
                    }}
                    className="btn-primary flex-1 py-2 text-xs"
                  >
                    {connected?.status === 'Connected' ? 'Reconnect / Update' : 'Connect'}
                  </button>
                  {connected?.status === 'Connected' && (
                    <button onClick={() => handleRevoke(connected.id)} title="Revoke credentials" className="btn-outline py-2 px-3 text-red-600 hover:bg-red-50">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Capability Registry Matrix */}
      <div className="zhar-card overflow-hidden">
        <div className="p-5 border-b border-slate-100">
          <h2 className="text-base font-extrabold text-slate-900">Connector Capability Registry</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Exact API capabilities supported by each CMS connector so the UI accurately reflects what can be published live.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                <th className="py-3 pl-5">Capability</th>
                {catalog.map((c) => (
                  <th key={c.provider} className="py-3 px-3 text-center">{c.display_name}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {capLabels.map((cap) => (
                <tr key={cap.key} className="hover:bg-slate-50/60">
                  <td className="py-2.5 pl-5 font-semibold text-slate-800">{cap.label}</td>
                  {catalog.map((c) => {
                    const ok = c.capabilities?.[cap.key];
                    return (
                      <td key={c.provider} className="py-2.5 px-3 text-center">
                        {ok ? (
                          <CheckCircle2 className="w-4 h-4 text-emerald-500 inline-block" />
                        ) : (
                          <span title="Unsupported by connector API" className="inline-flex items-center gap-0.5 text-slate-300">
                            <XCircle className="w-4 h-4 inline-block" />
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={!!connectModal} title={`Connect ${connectModal?.display_name || ''}`} subtitle="Credentials are encrypted before storage." onClose={() => setConnectModal(null)}>
        {connectModal && (
          <form onSubmit={handleConnect} className="space-y-4">
            <div>
              <label className="zhar-label">Endpoint / Store URL *</label>
              <input
                required
                value={form.endpoint_url}
                onChange={(e) => setForm({ ...form, endpoint_url: e.target.value })}
                className="zhar-input font-mono text-xs"
                placeholder={connectModal.provider === 'custom_api' ? 'https://<project-ref>.supabase.co/functions/v1' : 'https://example.com'}
              />
            </div>
            <div>
              <label className="zhar-label">Execution Mode</label>
              <select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })} className="zhar-input">
                <option value="sandbox">Sandbox (Safe Validation & Simulated Publish)</option>
                <option value="live">Live HTTP (Requires ALLOW_LIVE_CONNECTOR_HTTP=true)</option>
              </select>
            </div>
            {connectModal.provider === 'wordpress' ? (
              <>
                <div>
                  <label className="zhar-label">WordPress Bot Username *</label>
                  <input required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="zhar-input" />
                </div>
                <div>
                  <label className="zhar-label">Application Password / Plugin Token *</label>
                  <input type="password" required value={form.application_password} onChange={(e) => setForm({ ...form, application_password: e.target.value })} className="zhar-input" />
                </div>
              </>
            ) : connectModal.provider === 'shopify' ? (
              <div>
                <label className="zhar-label">Admin API Access Token *</label>
                <input type="password" required value={form.access_token} onChange={(e) => setForm({ ...form, access_token: e.target.value })} className="zhar-input" placeholder="shpat_..." />
              </div>
            ) : connectModal.provider === 'custom_api' ? (
              <>
                <div>
                  <label className="zhar-label">API Key (ZHAR_API_KEY) *</label>
                  <input type="password" required value={form.api_key} onChange={(e) => setForm({ ...form, api_key: e.target.value })} className="zhar-input font-mono text-xs" placeholder="Matches ZHAR_API_KEY secret" />
                </div>
                <div>
                  <label className="zhar-label">HMAC Signing Secret (ZHAR_API_SECRET) *</label>
                  <input type="password" required value={form.api_secret} onChange={(e) => setForm({ ...form, api_secret: e.target.value })} className="zhar-input font-mono text-xs" placeholder="Matches ZHAR_API_SECRET secret" />
                </div>
              </>
            ) : (
              <div>
                <label className="zhar-label">API Key / Secret Token *</label>
                <input type="password" required value={form.api_key} onChange={(e) => setForm({ ...form, api_key: e.target.value })} className="zhar-input" />
              </div>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setConnectModal(null)} className="btn-outline">Cancel</button>
              <button type="submit" className="btn-primary">Validate & Connect</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
