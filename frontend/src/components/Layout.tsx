import React, { useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Bell,
  CheckCheck,
  ChevronDown,
  Code2,
  CornerUpRight,
  FileCode2,
  FileSpreadsheet,
  Globe,
  HelpCircle,
  History,
  Home,
  Layers,
  LogOut,
  Menu,
  Plug,
  Plus,
  Search,
  Settings,
  Share2,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useWorkspace } from '../context/WorkspaceContext';
import { ToastContainer } from './ui';

const PRIMARY_NAV = [
  { to: '/', label: 'SEO Overview', icon: Home, end: true },
  { to: '/global-seo', label: 'Global SEO Settings', icon: Settings },
  { to: '/pages', label: 'Page SEO Management', icon: Layers },
  { to: '/social', label: 'Open Graph & Twitter', icon: Share2 },
  { to: '/schema', label: 'Schema Management', icon: Code2 },
  { to: '/sitemap', label: 'XML Sitemap', icon: FileSpreadsheet },
  { to: '/robots', label: 'Robots.txt Editor', icon: FileCode2 },
  { to: '/redirects', label: 'URL Redirects', icon: CornerUpRight },
  { to: '/audit', label: 'SEO Audit', icon: Search },
  { to: '/history', label: 'Change History', icon: History },
];

const PLATFORM_NAV = [
  { to: '/approvals', label: 'Approval Center', icon: ShieldCheck, badgeKey: 'approvals' as const },
  { to: '/websites', label: 'Websites', icon: Globe },
  { to: '/integrations', label: 'Integrations', icon: Plug },
  { to: '/team', label: 'Team & RBAC', icon: Users, perm: 'manage_users' },
];

const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
  '/': { title: 'SEO Overview', subtitle: "Monitor your website's SEO health, performance and key issues." },
  '/global-seo': { title: 'Global SEO Settings', subtitle: "Manage your website's default SEO configuration across all pages." },
  '/pages': { title: 'Page SEO Management', subtitle: 'Manage SEO settings for all website pages. Customize titles, descriptions, Open Graph, schema, and more.' },
  '/social': { title: 'Open Graph & Twitter (X)', subtitle: 'Configure how your page looks when shared on Facebook, WhatsApp, LinkedIn and X.' },
  '/schema': { title: 'Schema Management', subtitle: 'Add and manage structured data (Schema.org) for your website pages.' },
  '/sitemap': { title: 'XML Sitemap (Dynamic)', subtitle: 'Manage your website sitemap. Automatically generated when pages change.' },
  '/robots': { title: 'Robots.txt Editor', subtitle: 'Create and manage your robots.txt file to control how search engines crawl your website.' },
  '/redirects': { title: 'URL Redirects', subtitle: 'Create and manage URL redirects (301, 302, 307, 308) to preserve your SEO rankings.' },
  '/audit': { title: 'SEO Audit & Change History', subtitle: "Analyze your website's SEO health, view recommendations, schedule audits, and rollback." },
  '/history': { title: 'Change History & Versioning', subtitle: 'Immutable activity log of all SEO modifications with version diffing and rollback.' },
  '/approvals': { title: 'Approval Center', subtitle: 'Review pending SEO changes, compare diffs, approve or reject version-locked jobs.' },
  '/websites': { title: 'Websites Portfolio', subtitle: 'Register, verify, and switch between isolated client website workspaces.' },
  '/integrations': { title: 'CMS & API Integrations', subtitle: 'Connect WordPress, Shopify, Custom React API, Next.js, or Laravel with capability checks.' },
  '/team': { title: 'Team & Role Management', subtitle: 'Invite members, assign website access, and configure the RBAC permission matrix.' },
  '/settings': { title: 'Platform Settings', subtitle: 'Configure SEO scoring weights, notification channels, and workspace preferences.' },
};

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout, can } = useAuth();
  const {
    websites,
    selectedWebsite,
    selectedWebsiteId,
    selectWebsite,
    loadingWebsites,
    notifications,
    unreadCount,
    markNotificationRead,
    markAllNotificationsRead,
    toasts,
    dismissToast,
  } = useWorkspace();
  const location = useLocation();
  const navigate = useNavigate();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem('zhar_sidebar_collapsed') === 'true';
    } catch {
      return false;
    }
  });
  const [siteMenuOpen, setSiteMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);

  const toggleSidebarCollapse = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem('zhar_sidebar_collapsed', String(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const isEditorRoute = /^\/pages\/[^/]+\/edit/.test(location.pathname);
  const meta = isEditorRoute
    ? { title: 'Page SEO Editor', subtitle: 'Edit and customize SEO settings for an individual page.' }
    : PAGE_TITLES[location.pathname] || { title: 'ZHAR SEO Management', subtitle: 'Multi-website SEO control center.' };

  const primaryRole = user?.roles?.[0] || selectedWebsite?.role_name || 'Member';
  const totalPending = websites.reduce((sum, w) => sum + (w.pending_approvals || 0), 0);

  const renderSidebarContent = (isMobile = false) => {
    const collapsed = !isMobile && sidebarCollapsed;
    return (
      <div className="flex flex-col h-full bg-navy-950 text-slate-300">
        {/* Top-left hamburger toggle + Brand header inside sidebar */}
        <div className={`pt-4 pb-3 flex items-center ${collapsed ? 'px-2 justify-center flex-col gap-2' : 'px-4 gap-3 justify-between'}`}>
          <div className={`flex items-center ${collapsed ? 'flex-col gap-2' : 'gap-2.5 min-w-0'}`}>
            <button
              type="button"
              onClick={isMobile ? () => setMobileOpen(false) : toggleSidebarCollapse}
              title={collapsed ? 'Expand sidebar' : 'Minimize sidebar'}
              aria-label={collapsed ? 'Expand sidebar' : 'Minimize sidebar'}
              className="w-9 h-9 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/10 transition-colors shrink-0"
            >
              {isMobile ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            {!collapsed && (
              <Link to="/" className="block min-w-0" onClick={() => setMobileOpen(false)}>
                <div className="text-[22px] font-extrabold tracking-tight text-white leading-none">
                  ZHAR<span className="text-brand-500">.</span>
                </div>
                <div className="text-[10.5px] font-medium text-slate-400 mt-0.5 truncate">SEO Management</div>
              </Link>
            )}
          </div>
          {collapsed && (
            <Link to="/" title="ZHAR SEO Management" className="text-lg font-extrabold text-white leading-none">
              Z<span className="text-brand-500">.</span>
            </Link>
          )}
        </div>

        {/* Primary 10 modules */}
        <nav className={`flex-1 overflow-y-auto sidebar-scroll space-y-0.5 ${collapsed ? 'px-2' : 'px-3'}`}>
          {PRIMARY_NAV.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                title={collapsed ? item.label : undefined}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) => {
                  const active = isActive || (item.to === '/pages' && isEditorRoute);
                  return `flex items-center rounded-full text-[13px] font-medium transition-all ${
                    collapsed ? 'justify-center w-11 h-10 mx-auto' : 'gap-3 px-4 py-2'
                  } ${
                    active
                      ? 'text-white shadow-soft'
                      : 'text-slate-300/90 hover:text-white hover:bg-white/[0.06]'
                  }`;
                }}
                style={({ isActive }) =>
                  isActive || (item.to === '/pages' && isEditorRoute)
                    ? { background: 'linear-gradient(90deg, #6D3BF0 0%, #7E56F2 100%)' }
                    : undefined
                }
              >
                <Icon className="w-[17px] h-[17px] shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            );
          })}

          {!collapsed ? (
            <div className="pt-3 pb-1 px-4 text-[10px] font-bold uppercase tracking-widest text-slate-500">
              Platform & Workflow
            </div>
          ) : (
            <div className="my-2 mx-2 border-t border-white/10" />
          )}

          {PLATFORM_NAV.filter((i) => !i.perm || can(i.perm)).map((item) => {
            const Icon = item.icon;
            const badge = item.badgeKey === 'approvals' ? totalPending : 0;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={collapsed ? item.label : undefined}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `relative flex items-center rounded-full text-[13px] font-medium transition-all ${
                    collapsed ? 'justify-center w-11 h-10 mx-auto' : 'gap-3 px-4 py-2'
                  } ${
                    isActive
                      ? 'text-white shadow-soft'
                      : 'text-slate-300/90 hover:text-white hover:bg-white/[0.06]'
                  }`
                }
                style={({ isActive }) =>
                  isActive
                    ? { background: 'linear-gradient(90deg, #6D3BF0 0%, #7E56F2 100%)' }
                    : undefined
                }
              >
                <Icon className="w-[17px] h-[17px] shrink-0" />
                {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                {badge > 0 && (
                  <span
                    className={
                      collapsed
                        ? 'absolute top-1 right-1 w-2 h-2 rounded-full bg-amber-500'
                        : 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500 text-white'
                    }
                  >
                    {collapsed ? '' : badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Bottom links matching reference screenshots */}
        <div className={`p-2.5 border-t border-white/[0.08] space-y-0.5 ${collapsed ? 'flex flex-col items-center' : ''}`}>
          <NavLink
            to="/settings"
            title={collapsed ? 'Settings' : undefined}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center rounded-full text-[13px] font-medium transition-all ${
                collapsed ? 'justify-center w-10 h-10' : 'gap-3 px-4 py-2'
              } ${
                isActive ? 'bg-white/10 text-white' : 'text-slate-300/80 hover:text-white hover:bg-white/[0.06]'
              }`
            }
          >
            <Settings className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Settings</span>}
          </NavLink>
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            title={collapsed ? 'Help & Docs' : undefined}
            className={`flex items-center rounded-full text-[13px] font-medium text-slate-300/80 hover:text-white hover:bg-white/[0.06] transition-all ${
              collapsed ? 'justify-center w-10 h-10' : 'gap-3 px-4 py-2'
            }`}
          >
            <HelpCircle className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Help & Docs</span>}
          </a>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen flex bg-canvas overflow-x-clip">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-[width] duration-200 ease-out ${
          sidebarCollapsed ? 'w-[72px]' : 'w-[248px]'
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Mobile Slide-over Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-[264px] max-w-[85vw] h-full shadow-2xl">
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Global Header matching all 10 PNGs */}
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200/70 px-4 lg:px-7 py-3.5">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <button
                className="lg:hidden p-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50"
                onClick={() => setMobileOpen(true)}
              >
                <Menu className="w-5 h-5" />
              </button>
              <div className="min-w-0">
                <h1 className="text-lg lg:text-[22px] font-extrabold text-slate-900 truncate leading-tight">
                  {meta.title}
                </h1>
                <p className="text-xs text-slate-500 truncate hidden sm:block mt-0.5">{meta.subtitle}</p>
              </div>
            </div>

            <div className="flex items-center gap-2.5 lg:gap-3 shrink-0">
              {/* Global Website Selector Pill */}
              <div className="relative">
                <button
                  onClick={() => {
                    setSiteMenuOpen((v) => !v);
                    setNotifOpen(false);
                    setUserMenuOpen(false);
                  }}
                  className="flex items-center gap-1.5 sm:gap-2 rounded-full border border-slate-200 bg-white hover:border-brand-300 px-2.5 sm:px-3.5 py-1.5 sm:py-2 text-xs sm:text-sm font-medium text-slate-800 shadow-sm transition-all"
                >
                  <Globe className="w-4 h-4 text-slate-500 shrink-0" />
                  <span className="max-w-[92px] sm:max-w-[180px] md:max-w-[210px] truncate">
                    {selectedWebsite?.domain?.replace(/^https?:\/\//, '') || 'No website'}
                  </span>
                  <ChevronDown className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-slate-400 shrink-0" />
                </button>
                {siteMenuOpen && (
                  <>
                    <div className="fixed inset-0 z-10" onClick={() => setSiteMenuOpen(false)} />
                    <div className="absolute right-0 mt-2 w-72 bg-white rounded-2xl border border-slate-200 shadow-xl z-20 p-2">
                      <div className="px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                        Select Website Workspace
                      </div>
                      {websites.map((w) => {
                        const active = w.id === selectedWebsite?.id;
                        return (
                          <button
                            key={w.id}
                            onClick={() => {
                              selectWebsite(w.id);
                              setSiteMenuOpen(false);
                            }}
                            className={`w-full text-left px-3 py-2.5 rounded-xl flex items-center justify-between gap-2 transition-colors ${
                              active ? 'bg-brand-50 text-brand-700' : 'hover:bg-slate-50 text-slate-800'
                            }`}
                          >
                            <div className="min-w-0">
                              <div className="text-sm font-bold truncate">{w.name}</div>
                              <div className="text-[11px] text-slate-500 truncate">{w.domain}</div>
                            </div>
                            <div className="text-right shrink-0">
                              <div className="text-xs font-extrabold text-emerald-600">{w.seo_score}</div>
                              <div className="text-[10px] text-slate-400 capitalize">{w.platform.replace('_', ' ')}</div>
                            </div>
                          </button>
                        );
                      })}
                      {can('add_websites') && (
                        <button
                          onClick={() => {
                            setSiteMenuOpen(false);
                            navigate('/websites');
                          }}
                          className="mt-1 w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-semibold text-brand-700 hover:bg-brand-50 border-t border-slate-100"
                        >
                          <Plus className="w-4 h-4" />
                          Register / Manage Websites
                        </button>
                      )}
                    </div>
                  </>
                )}
              </div>

              {/* Notifications Bell */}
              <div className="relative">
                <button
                  onClick={() => {
                    setNotifOpen((v) => !v);
                    setSiteMenuOpen(false);
                    setUserMenuOpen(false);
                  }}
                  className="relative p-2.5 rounded-full hover:bg-slate-100 text-slate-700 transition-colors"
                >
                  <Bell className="w-[18px] h-[18px]" />
                  {unreadCount > 0 && (
                    <span className="absolute top-1.5 right-1.5 w-2.5 h-2.5 rounded-full bg-brand-600 ring-2 ring-white" />
                  )}
                </button>
                {notifOpen && (
                  <>
                    <div className="fixed inset-0 z-10" onClick={() => setNotifOpen(false)} />
                    <div className="absolute right-0 mt-2 w-80 bg-white rounded-2xl border border-slate-200 shadow-xl z-20 overflow-hidden">
                      <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
                        <span className="text-sm font-bold text-slate-900">Notifications ({unreadCount})</span>
                        <button
                          onClick={markAllNotificationsRead}
                          className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1"
                        >
                          <CheckCheck className="w-3.5 h-3.5" /> Read all
                        </button>
                      </div>
                      <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                        {notifications.length === 0 ? (
                          <div className="p-6 text-center text-xs text-slate-500">All caught up!</div>
                        ) : (
                          notifications.map((n) => (
                            <button
                              key={n.id}
                              onClick={() => {
                                markNotificationRead(n.id);
                                setNotifOpen(false);
                                if (n.link) navigate(n.link);
                              }}
                              className={`w-full text-left px-4 py-3 hover:bg-slate-50 transition-colors ${
                                n.is_read ? 'opacity-65' : 'bg-brand-50/30'
                              }`}
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="text-xs font-bold text-slate-900">{n.title}</div>
                                {!n.is_read && <span className="w-2 h-2 rounded-full bg-brand-600 shrink-0 mt-1" />}
                              </div>
                              <p className="text-[11px] text-slate-600 mt-0.5 line-clamp-2">{n.message}</p>
                            </button>
                          ))
                        )}
                      </div>
                    </div>
                  </>
                )}
              </div>

              {/* User Profile Pill */}
              <div className="relative">
                <button
                  onClick={() => {
                    setUserMenuOpen((v) => !v);
                    setSiteMenuOpen(false);
                    setNotifOpen(false);
                  }}
                  className="flex items-center gap-2 rounded-full pl-1 pr-2.5 py-1 hover:bg-slate-50 transition-colors"
                >
                  <div
                    className="w-8 h-8 rounded-full flex items-center justify-center text-white font-bold text-sm"
                    style={{ backgroundColor: user?.avatar_color || '#6D3BF0' }}
                  >
                    {(user?.name || 'Z')[0].toUpperCase()}
                  </div>
                  <span className="hidden sm:inline text-sm font-semibold text-slate-800">{primaryRole}</span>
                  <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
                </button>
                {userMenuOpen && (
                  <>
                    <div className="fixed inset-0 z-10" onClick={() => setUserMenuOpen(false)} />
                    <div className="absolute right-0 mt-2 w-60 bg-white rounded-2xl border border-slate-200 shadow-xl z-20 p-2">
                      <div className="px-3 py-2 border-b border-slate-100">
                        <div className="text-sm font-bold text-slate-900">{user?.name}</div>
                        <div className="text-xs text-slate-500">{user?.email}</div>
                        <div className="mt-1.5 inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-brand-50 text-brand-700">
                          {primaryRole}
                        </div>
                      </div>
                      <button
                        onClick={() => {
                          setUserMenuOpen(false);
                          navigate('/settings');
                        }}
                        className="w-full text-left flex items-center gap-2 px-3 py-2 mt-1 rounded-xl text-sm text-slate-700 hover:bg-slate-50"
                      >
                        <Settings className="w-4 h-4" /> Account Settings
                      </button>
                      <button
                        onClick={async () => {
                          setUserMenuOpen(false);
                          await logout();
                          navigate('/login');
                        }}
                        className="w-full text-left flex items-center gap-2 px-3 py-2 rounded-xl text-sm text-red-600 hover:bg-red-50"
                      >
                        <LogOut className="w-4 h-4" /> Sign Out
                      </button>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>
        </header>

        {/* Publishing mode banner for approval-required sites */}
        {selectedWebsite && selectedWebsite.publishing_mode === 'approval_required' && (
          <div className="bg-amber-50 border-b border-amber-200/70 px-4 lg:px-7 py-2 flex items-center justify-between text-xs text-amber-800">
            <span className="flex items-center gap-2 font-medium">
              <ShieldCheck className="w-4 h-4 text-amber-600" />
              <strong>{selectedWebsite.name}</strong> has Approval-Required publishing enabled. Edits are submitted to the Approval Center before going live.
            </span>
            <Link to="/approvals" className="font-bold text-amber-900 hover:underline shrink-0">
              Open Approval Center →
            </Link>
          </div>
        )}

        <main className="flex-1 p-3.5 sm:p-5 lg:p-6 max-w-[1600px] w-full mx-auto min-w-0">
          {(() => {
            const isPlatformRoute = ['/websites', '/integrations', '/team', '/settings', '/approvals'].some((p) =>
              location.pathname.startsWith(p)
            );
            if (!loadingWebsites && !selectedWebsiteId && !isPlatformRoute && location.pathname !== '/') {
              return (
                <div className="zhar-card p-8 sm:p-10 max-w-xl mx-auto text-center space-y-4 my-6">
                  <div className="w-12 h-12 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center mx-auto">
                    <Globe className="w-6 h-6" />
                  </div>
                  <h2 className="text-lg font-extrabold text-slate-900">Register a Website First</h2>
                  <p className="text-xs sm:text-sm text-slate-600">
                    No mocked data is loaded. Add a real website URL to crawl its live HTML, metadata, robots.txt, and sitemap.
                  </p>
                  <button onClick={() => navigate('/websites')} className="btn-primary text-sm">
                    <Plus className="w-4 h-4" /> Register Website
                  </button>
                </div>
              );
            }
            return children;
          })()}
        </main>
      </div>

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
