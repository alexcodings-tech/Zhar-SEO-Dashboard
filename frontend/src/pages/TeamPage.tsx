import React, { useCallback, useEffect, useState } from 'react';
import { Check, Mail, Shield, UserPlus, Users } from 'lucide-react';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import { LoadingState, Modal, StatusBadge } from '../components/ui';

export function TeamPage() {
  const { websites, notify } = useWorkspace();
  const [tab, setTab] = useState<'users' | 'matrix' | 'invites'>('users');
  const [users, setUsers] = useState<any[]>([]);
  const [invites, setInvites] = useState<any[]>([]);
  const [roles, setRoles] = useState<any[]>([]);
  const [permissions, setPermissions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteForm, setInviteForm] = useState<{ email: string; role_id: string; website_ids: string[] }>({
    email: '',
    role_id: '',
    website_ids: [],
  });
  const [createdToken, setCreatedToken] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [uRes, rRes, iRes] = await Promise.all([
        api.get('/team/users'),
        api.get('/team/roles'),
        api.get('/team/invitations'),
      ]);
      setUsers(uRes);
      setRoles(rRes.roles);
      setPermissions(rRes.permissions);
      setInvites(iRes);
      if (rRes.roles.length && !inviteForm.role_id) {
        setInviteForm((prev) => ({ ...prev, role_id: rRes.roles[2]?.id || rRes.roles[0].id }));
      }
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    load();
  }, []);

  const togglePermission = async (role: any, permKey: string) => {
    if (role.name === 'Super Admin') {
      notify('Super Admin retains all permissions', 'info');
      return;
    }
    const curr = new Set<string>(role.permission_keys || []);
    if (curr.has(permKey)) curr.delete(permKey);
    else curr.add(permKey);
    try {
      await api.put(`/team/roles/${role.id}/permissions`, { permission_keys: Array.from(curr) });
      notify(`Updated "${permKey}" for ${role.name}`);
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post('/team/invitations', inviteForm);
      setCreatedToken(res.invite_token_preview);
      notify(`Invitation sent to ${res.email}`);
      load();
    } catch (err: any) {
      notify(err.message, 'error');
    }
  };

  if (loading) return <LoadingState label="Loading team & RBAC matrix..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          {[
            { id: 'users', label: `Team Members (${users.length})`, icon: Users },
            { id: 'matrix', label: 'Configurable Permission Matrix', icon: Shield },
            { id: 'invites', label: `Invitations (${invites.length})`, icon: Mail },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id as any)}
                className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 border ${
                  tab === t.id ? 'bg-brand-50 border-brand-300 text-brand-700' : 'bg-white border-slate-200 text-slate-600'
                }`}
              >
                <Icon className="w-4 h-4" /> {t.label}
              </button>
            );
          })}
        </div>
        <button
          onClick={() => {
            setCreatedToken('');
            setInviteOpen(true);
          }}
          className="btn-primary py-2 text-xs sm:text-sm"
        >
          <UserPlus className="w-4 h-4" /> Invite Team Member
        </button>
      </div>

      {tab === 'users' && (
        <div className="zhar-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                  <th className="py-3 pl-5">Member</th>
                  <th className="py-3 px-3">Platform Role</th>
                  <th className="py-3 px-3">Assigned Websites</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 pr-5 text-right">Last Login</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/60">
                    <td className="py-3.5 pl-5">
                      <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-full flex items-center justify-center text-white font-bold" style={{ backgroundColor: u.avatar_color }}>
                          {u.name[0]}
                        </div>
                        <div>
                          <div className="font-bold text-slate-900">{u.name}</div>
                          <div className="text-[11px] text-slate-500">{u.email}</div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5 px-3">
                      {u.global_roles.map((r: string) => (
                        <span key={r} className="px-2.5 py-0.5 rounded-full bg-brand-50 text-brand-700 font-semibold text-[11px]">
                          {r}
                        </span>
                      ))}
                    </td>
                    <td className="py-3.5 px-3">
                      <div className="flex flex-wrap gap-1.5">
                        {u.global_roles.includes('Super Admin') ? (
                          <span className="text-slate-600 font-medium">All websites</span>
                        ) : u.websites.length > 0 ? (
                          u.websites.map((w: any) => (
                            <span key={w.website_id} className="px-2 py-0.5 rounded-lg bg-slate-100 text-slate-700 text-[11px]">
                              {w.website_name} ({w.role_name}{w.assigned_page_count ? `, ${w.assigned_page_count}p` : ''})
                            </span>
                          ))
                        ) : (
                          <span className="text-slate-400">None assigned</span>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-3"><StatusBadge status={u.status} /></td>
                    <td className="py-3.5 pr-5 text-right text-slate-500">
                      {u.last_login_at ? new Date(u.last_login_at).toLocaleDateString() : 'Never'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'matrix' && (
        <div className="zhar-card overflow-hidden">
          <div className="p-4 border-b border-slate-100 text-xs text-slate-600">
            Click any checkbox to live-configure permissions per role (stored dynamically in PostgreSQL/SQLite, not hardcoded).
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                  <th className="py-3 pl-5">Permission</th>
                  <th className="py-3 px-2">Category</th>
                  {roles.map((r) => (
                    <th key={r.id} className="py-3 px-3 text-center">{r.name}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {permissions.map((p) => (
                  <tr key={p.key} className="hover:bg-slate-50/60">
                    <td className="py-2.5 pl-5 font-semibold text-slate-800">{p.label}</td>
                    <td className="py-2.5 px-2 text-slate-400">{p.category}</td>
                    {roles.map((r) => {
                      const has = (r.permission_keys || []).includes(p.key);
                      const locked = r.name === 'Super Admin';
                      return (
                        <td key={r.id} className="py-2.5 px-3 text-center">
                          <button
                            disabled={locked}
                            onClick={() => togglePermission(r, p.key)}
                            className={`w-6 h-6 rounded-lg inline-flex items-center justify-center transition-colors ${
                              has
                                ? 'bg-brand-600 text-white'
                                : 'bg-slate-100 text-transparent hover:bg-slate-200'
                            } ${locked ? 'opacity-70 cursor-not-allowed' : ''}`}
                          >
                            <Check className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'invites' && (
        <div className="zhar-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50/70 border-b border-slate-100 text-[11px] font-bold uppercase text-slate-500">
                  <th className="py-3 pl-5">Email</th>
                  <th className="py-3 px-3">Role</th>
                  <th className="py-3 px-3">Websites</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 pr-5 text-right">Expires</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invites.map((inv) => (
                  <tr key={inv.id}>
                    <td className="py-3 pl-5 font-semibold text-slate-900">{inv.email}</td>
                    <td className="py-3 px-3">{inv.role_name}</td>
                    <td className="py-3 px-3">{inv.website_ids?.length || 0} site(s)</td>
                    <td className="py-3 px-3"><StatusBadge status={inv.status} /></td>
                    <td className="py-3 pr-5 text-right text-slate-500">{inv.expires_at ? new Date(inv.expires_at).toLocaleDateString() : '—'}</td>
                  </tr>
                ))}
                {invites.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-slate-500">No invitations sent yet.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={inviteOpen} title="Invite Team Member" subtitle="Select role and authorized websites for the invited user." onClose={() => setInviteOpen(false)}>
        {createdToken ? (
          <div className="space-y-4">
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-800">
              <div className="font-bold mb-1">Invitation created!</div>
              <p>Development invite token (use on <code>POST /api/v1/auth/accept-invite</code>):</p>
              <code className="block mt-2 p-2 rounded bg-white font-mono text-[11px] break-all border border-emerald-200">{createdToken}</code>
            </div>
            <button onClick={() => setInviteOpen(false)} className="btn-primary w-full">Done</button>
          </div>
        ) : (
          <form onSubmit={handleInvite} className="space-y-4">
            <div>
              <label className="zhar-label">Email Address *</label>
              <input type="email" required value={inviteForm.email} onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })} className="zhar-input" placeholder="colleague@zhar.in" />
            </div>
            <div>
              <label className="zhar-label">Assigned Role</label>
              <select value={inviteForm.role_id} onChange={(e) => setInviteForm({ ...inviteForm, role_id: e.target.value })} className="zhar-input">
                {roles.map((r) => (
                  <option key={r.id} value={r.id}>{r.name} — {r.description}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="zhar-label">Assign Websites</label>
              <div className="space-y-2">
                {websites.map((w) => {
                  const checked = inviteForm.website_ids.includes(w.id);
                  return (
                    <label key={w.id} className="flex items-center gap-2.5 p-2.5 rounded-xl border border-slate-200 text-xs cursor-pointer hover:bg-slate-50">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setInviteForm((prev) => ({
                            ...prev,
                            website_ids: e.target.checked
                              ? [...prev.website_ids, w.id]
                              : prev.website_ids.filter((id) => id !== w.id),
                          }))
                        }
                      />
                      <span className="font-bold text-slate-800">{w.name}</span>
                      <span className="text-slate-400 font-mono">{w.domain}</span>
                    </label>
                  );
                })}
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setInviteOpen(false)} className="btn-outline">Cancel</button>
              <button type="submit" className="btn-primary">Send Invitation</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
