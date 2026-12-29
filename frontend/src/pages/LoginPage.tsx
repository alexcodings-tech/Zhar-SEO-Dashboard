import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Globe, Lock, ShieldCheck, Zap } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';

const DEMO_ACCOUNTS = [
  { role: 'Initial Super Admin', email: 'superadmin@zhar.in', note: 'Clean workspace — add & crawl your own real websites' },
];

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'forgot' | 'reset'>('login');
  const [email, setEmail] = useState('superadmin@zhar.in');
  const [password, setPassword] = useState('Zhar@2026');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [info, setInfo] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Sign in failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgot = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setSubmitting(true);
    try {
      const res = await api.post('/auth/forgot-password', { email });
      setInfo(res.message);
      if (res.dev_reset_token) {
        setResetToken(res.dev_reset_token);
        setMode('reset');
      }
    } catch (err: any) {
      setError(err.message || 'Failed to request reset');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setSubmitting(true);
    try {
      const res = await api.post('/auth/reset-password', { token: resetToken, new_password: newPassword });
      setInfo(res.message + ' You can now sign in.');
      setMode('login');
    } catch (err: any) {
      setError(err.message || 'Reset failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-canvas">
      {/* Left dark navy brand panel */}
      <div className="hidden lg:flex flex-col justify-between bg-navy-950 text-white p-12 relative overflow-hidden">
        <div
          className="absolute -top-24 -right-24 w-96 h-96 rounded-full opacity-25 blur-3xl"
          style={{ background: 'radial-gradient(circle, #7C53F6 0%, transparent 70%)' }}
        />
        <div className="relative z-10">
          <div className="text-3xl font-extrabold tracking-tight">
            ZHAR<span className="text-brand-500">.</span>
          </div>
          <div className="text-xs font-medium text-slate-400 mt-1">SEO Management Platform</div>
        </div>

        <div className="relative z-10 space-y-6 max-w-md">
          <h2 className="text-4xl font-extrabold leading-tight">
            Unified SEO control center for multiple websites & teams.
          </h2>
          <p className="text-slate-300 text-sm leading-relaxed">
            Manage metadata, JSON-LD schema, dynamic XML sitemaps, robots.txt, URL redirects, automated audits, and approval-controlled CMS publishing from one isolated workspace platform.
          </p>
          <div className="grid grid-cols-1 gap-3 pt-2">
            {[
              { icon: Globe, label: 'Multi-site isolated workspaces with PostgreSQL RLS' },
              { icon: ShieldCheck, label: 'Configurable 5-role RBAC & version-locked approvals' },
              { icon: Zap, label: 'Connector capability registry (WordPress, Shopify, Custom API)' },
            ].map((f) => {
              const Icon = f.icon;
              return (
                <div key={f.label} className="flex items-center gap-3 text-sm text-slate-200">
                  <div className="w-8 h-8 rounded-xl bg-brand-600/20 text-brand-400 flex items-center justify-center shrink-0">
                    <Icon className="w-4 h-4" />
                  </div>
                  <span>{f.label}</span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="relative z-10 text-xs text-slate-500">
          © 2026 ZHAR Tech · Initial UPRD v1.0 Implementation
        </div>
      </div>

      {/* Right login card */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden">
            <div className="text-3xl font-extrabold text-slate-900">
              ZHAR<span className="text-brand-600">.</span>
            </div>
            <div className="text-xs text-slate-500">SEO Management Platform</div>
          </div>

          <div className="zhar-card p-7">
            <div className="mb-6">
              <h1 className="text-2xl font-extrabold text-slate-900">
                {mode === 'login' ? 'Sign in to workspace' : mode === 'forgot' ? 'Reset password' : 'Set new password'}
              </h1>
              <p className="text-xs text-slate-500 mt-1">
                {mode === 'login'
                  ? 'Access your authorized websites and SEO tools.'
                  : mode === 'forgot'
                  ? 'Enter your email to generate a recovery token.'
                  : 'Complete your password recovery.'}
              </p>
            </div>

            {error && (
              <div className="mb-4 rounded-xl bg-red-50 border border-red-200 px-3.5 py-2.5 text-xs font-medium text-red-700">
                {error}
              </div>
            )}
            {info && (
              <div className="mb-4 rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2.5 text-xs font-medium text-emerald-700 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                {info}
              </div>
            )}

            {mode === 'login' && (
              <form onSubmit={handleLogin} className="space-y-4">
                <div>
                  <label className="zhar-label">Work Email</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="zhar-input"
                    placeholder="admin@zhar.in"
                  />
                </div>
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="text-xs font-semibold text-slate-700">Password</label>
                    <button
                      type="button"
                      onClick={() => setMode('forgot')}
                      className="text-xs font-semibold text-brand-600 hover:underline"
                    >
                      Forgot password?
                    </button>
                  </div>
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="zhar-input"
                  />
                </div>
                <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                  <Lock className="w-4 h-4" />
                  {submitting ? 'Signing in...' : 'Sign In'}
                  <ArrowRight className="w-4 h-4" />
                </button>
              </form>
            )}

            {mode === 'forgot' && (
              <form onSubmit={handleForgot} className="space-y-4">
                <div>
                  <label className="zhar-label">Email Address</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="zhar-input"
                  />
                </div>
                <button type="submit" disabled={submitting} className="btn-primary w-full">
                  Send Reset Token
                </button>
                <button type="button" onClick={() => setMode('login')} className="btn-outline w-full">
                  Back to Sign In
                </button>
              </form>
            )}

            {mode === 'reset' && (
              <form onSubmit={handleReset} className="space-y-4">
                <div>
                  <label className="zhar-label">Recovery Token (dev preview pre-filled)</label>
                  <input
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="zhar-input font-mono text-xs"
                  />
                </div>
                <div>
                  <label className="zhar-label">New Password</label>
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    className="zhar-input"
                  />
                </div>
                <button type="submit" disabled={submitting} className="btn-primary w-full">
                  Update Password
                </button>
              </form>
            )}
          </div>

          {/* Role quick-select demo accounts */}
          <div className="zhar-card p-4">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2.5">
              Bootstrap Admin Login (Change password in Settings)
            </div>
            <div className="grid grid-cols-1 gap-1.5">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword('Zhar@2026');
                    setMode('login');
                  }}
                  className="flex items-center justify-between text-left px-3 py-2 rounded-xl border border-slate-100 hover:border-brand-200 hover:bg-brand-50/40 transition-colors"
                >
                  <div>
                    <div className="text-xs font-bold text-slate-800">{acc.role}</div>
                    <div className="text-[11px] text-slate-500">{acc.note}</div>
                  </div>
                  <span className="text-[11px] font-mono text-brand-600">{acc.email}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
