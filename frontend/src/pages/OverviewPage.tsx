import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  CornerUpRight,
  FileCode2,
  FileSpreadsheet,
  Globe,
  Info,
  Layers,
  RefreshCw,
  Settings,
  XCircle,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { useWorkspace } from '../context/WorkspaceContext';
import type { OverviewData } from '../types';
import { KpiCard, LoadingState, ScoreGauge } from '../components/ui';

export function OverviewPage() {
  const { selectedWebsiteId, selectedWebsite, websites, loadingWebsites, workspaceTick, notify, bumpWorkspace } = useWorkspace();
  const navigate = useNavigate();
  const [data, setData] = useState<OverviewData | null>(null);
  const [days, setDays] = useState(30);
  const [loading, setLoading] = useState(true);
  const [crawling, setCrawling] = useState(false);

  useEffect(() => {
    if (!selectedWebsiteId) {
      setData(null);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    api
      .get<OverviewData>(`/websites/${selectedWebsiteId}/overview?days=${days}`)
      .then((res) => {
        if (active) setData(res);
      })
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [selectedWebsiteId, days, workspaceTick]);

  const handleCrawlLive = async () => {
    if (!selectedWebsiteId) return;
    setCrawling(true);
    try {
      const res = await api.post(`/websites/${selectedWebsiteId}/crawl`, { max_pages: 20, run_audit_after: true });
      if (res.pages_crawled > 0) {
        notify(`Crawled ${res.pages_crawled} live page(s) (${res.pages_added} added, ${res.pages_updated} updated). Real score: ${res.audit_score}/100`);
      } else {
        notify(res.errors?.[0] || 'No HTML pages could be crawled from that URL.', 'warning');
      }
      bumpWorkspace();
    } catch (err: any) {
      notify(err.message, 'error');
    } finally {
      setCrawling(false);
    }
  };

  if (loadingWebsites || loading) return <LoadingState label="Loading SEO overview..." />;

  if (!websites.length || !selectedWebsite) {
    return (
      <div className="zhar-card p-10 max-w-2xl mx-auto text-center space-y-4">
        <div className="w-14 h-14 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center mx-auto">
          <Globe className="w-7 h-7" />
        </div>
        <h2 className="text-xl font-extrabold text-slate-900">No Websites Connected Yet</h2>
        <p className="text-sm text-slate-600 leading-relaxed">
          Mocked demo data has been disabled so every metric you see is real. Register your real website URL (such as <span className="font-mono">https://zhar.in/</span>) to crawl live HTML metadata, <span className="font-mono">robots.txt</span>, and <span className="font-mono">sitemap.xml</span>, then connect your CMS to publish edits live.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <button onClick={() => navigate('/websites')} className="btn-primary">
            <Globe className="w-4 h-4" /> Register Your First Website
          </button>
          <button onClick={() => navigate('/integrations')} className="btn-outline">
            View CMS Connection Kits
          </button>
        </div>
      </div>
    );
  }

  if (!data) return <LoadingState label="Loading SEO overview..." />;

  const optimizedPct = data.total_pages ? Math.round((data.optimized_pages / data.total_pages) * 100) : 0;
  const donutData = [
    { name: 'Optimized', value: data.page_status_breakdown.optimized, color: '#16A34A' },
    { name: 'Not Optimized', value: data.page_status_breakdown.not_optimized, color: '#D1D5DB' },
  ];
  const chartData = data.performance.series.map((p) => ({
    date: new Date(p.date + 'T00:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    clicks: p.clicks,
    impressions: p.impressions,
  }));
  const maxIndex = Math.max(1, data.total_pages);

  return (
    <div className="space-y-5">
      {/* Row 1: Gauge + 4 KPI tiles + Quick Actions (matching Screenshot 1) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-4 zhar-card p-5 flex flex-col justify-between">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            SEO Health Score
            <span
              title="Technical SEO score calculated by ZHAR crawler across 8 weighted categories (distinct from Google Search rankings)."
              className="text-slate-400 cursor-help"
            >
              <Info className="w-4 h-4" />
            </span>
          </div>
          <div className="my-2">
            <ScoreGauge score={data.seo_score} label={data.score_classification} />
          </div>
          <p className="text-xs text-slate-500 text-center max-w-[240px] mx-auto">
            {data.seo_score >= 90
              ? 'Your website is well optimized for search engines.'
              : 'Fix remaining warnings and critical issues to boost health.'}
          </p>
        </div>

        <div className="xl:col-span-8 flex flex-col gap-4">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard
              tint="purple"
              icon={<Layers className="w-5 h-5" />}
              label="Total Pages"
              value={data.total_pages}
              subtext={<span className="text-emerald-600 font-semibold">↑ Active workspace</span>}
            />
            <KpiCard
              tint="green"
              icon={<CheckCircle2 className="w-5 h-5" />}
              label="Optimized Pages"
              value={data.optimized_pages}
              subtext={`${optimizedPct}% of total pages`}
            />
            <KpiCard
              tint="amber"
              icon={<AlertTriangle className="w-5 h-5" />}
              label="Issues Found"
              value={data.issues_found}
              subtext={data.critical_issues > 0 ? `${data.critical_issues} critical · Needs attention` : 'Minor warnings'}
            />
            <KpiCard
              tint="blue"
              icon={<FileSpreadsheet className="w-5 h-5" />}
              label="Sitemap URLs"
              value={data.sitemap_urls}
              subtext={
                <span className="inline-flex items-center gap-1 text-emerald-600 font-semibold">
                  <CheckCircle2 className="w-3.5 h-3.5" /> {data.sitemap_status === 'Active' ? 'Live' : data.sitemap_status}
                </span>
              }
            />
          </div>

          <div className="zhar-card p-4">
            <div className="text-sm font-bold text-slate-900 mb-3">Quick Actions</div>
            <div className="flex flex-wrap gap-2.5">
              <button disabled={crawling} onClick={handleCrawlLive} className="btn-primary py-2 text-xs sm:text-sm">
                <RefreshCw className={`w-4 h-4 ${crawling ? 'animate-spin' : ''}`} /> {crawling ? 'Crawling Live...' : 'Crawl Live Site'}
              </button>
              <button onClick={() => navigate('/global-seo')} className="btn-outline-purple py-2 text-xs sm:text-sm">
                <Settings className="w-4 h-4" /> Edit Global SEO
              </button>
              <button onClick={() => navigate('/pages')} className="btn-outline py-2 text-xs sm:text-sm">
                <Layers className="w-4 h-4 text-slate-600" /> Manage Page SEO
              </button>
              <button onClick={() => navigate('/sitemap')} className="btn-outline py-2 text-xs sm:text-sm">
                <FileSpreadsheet className="w-4 h-4 text-slate-600" /> Update Sitemap
              </button>
              <button onClick={() => navigate('/robots')} className="btn-outline py-2 text-xs sm:text-sm">
                <FileCode2 className="w-4 h-4 text-slate-600" /> Edit Robots.txt
              </button>
              <button onClick={() => navigate('/redirects')} className="btn-outline py-2 text-xs sm:text-sm">
                <CornerUpRight className="w-4 h-4 text-slate-600" /> Add Redirect
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Row 2: SEO Performance Area Chart + SEO Issues to Fix */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8 zhar-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold text-slate-900">SEO Performance (Last {days} Days)</h2>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  data.performance.source === 'gsc_live'
                    ? 'bg-emerald-50 text-emerald-700'
                    : data.performance.source === 'unconnected'
                    ? 'bg-amber-50 text-amber-700'
                    : 'bg-slate-100 text-slate-600'
                }`}
                title="Search Console data is distinguished from ZHAR technical crawl score."
              >
                {data.performance.source === 'gsc_live'
                  ? 'GSC Verified'
                  : data.performance.source === 'unconnected'
                  ? 'GSC Not Connected'
                  : 'Sample GSC Data'}
              </span>
            </div>
            {chartData.length > 0 && (
              <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-slate-600">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#5B21B6]" /> Organic Clicks ({data.performance.total_clicks.toLocaleString()})
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#C4B5FD]" /> Impressions ({data.performance.total_impressions.toLocaleString()})
                </span>
                <select
                  value={days}
                  onChange={(e) => setDays(Number(e.target.value))}
                  className="rounded-lg border border-slate-200 px-2 py-1 text-xs bg-white focus:outline-none"
                >
                  <option value={7}>7 Days</option>
                  <option value={14}>14 Days</option>
                  <option value={30}>30 Days</option>
                </select>
              </div>
            )}
          </div>
          {chartData.length === 0 ? (
            <div className="h-[240px] w-full rounded-xl border border-dashed border-slate-200 bg-slate-50/60 flex flex-col items-center justify-center text-center p-6 gap-2">
              <Info className="w-6 h-6 text-slate-400" />
              <div className="text-sm font-bold text-slate-800">Google Search Console Not Connected</div>
              <p className="text-xs text-slate-500 max-w-md">
                No mocked clicks or impressions are displayed. Connect Google Search Console OAuth in Integrations to pull real organic clicks, impressions, CTR, and indexing status.
              </p>
              <button onClick={() => navigate('/integrations')} className="btn-outline-purple py-1.5 px-3 text-xs mt-1">
                Go to Integrations
              </button>
            </div>
          ) : (
            <div className="h-[240px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 8, right: 10, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="impGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#C4B5FD" stopOpacity={0.45} />
                      <stop offset="95%" stopColor="#C4B5FD" stopOpacity={0.02} />
                    </linearGradient>
                    <linearGradient id="clkGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6D3BF0" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#6D3BF0" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ borderRadius: 12, border: '1px solid #E2E8F0', fontSize: 12 }}
                  />
                  <Area type="monotone" dataKey="impressions" name="Impressions" stroke="#A78BFA" strokeWidth={2.2} fill="url(#impGrad)" dot={{ r: 2.5, fill: '#FFFFFF', stroke: '#A78BFA', strokeWidth: 1.5 }} />
                  <Area type="monotone" dataKey="clicks" name="Organic Clicks" stroke="#5B21B6" strokeWidth={2.5} fill="url(#clkGrad)" dot={{ r: 2.5, fill: '#FFFFFF', stroke: '#5B21B6', strokeWidth: 1.8 }} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="xl:col-span-4 zhar-card p-5 flex flex-col">
          <div className="flex items-center justify-between mb-3.5">
            <h2 className="text-sm font-bold text-slate-900">SEO Issues to Fix</h2>
            <Link to="/audit" className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1">
              View All <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="space-y-2.5 flex-1">
            {data.top_issues.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center py-8 text-emerald-700">
                <CheckCircle2 className="w-8 h-8 mb-2" />
                <div className="text-sm font-bold">No active issues detected</div>
              </div>
            ) : (
              data.top_issues.map((iss) => {
                const isCrit = iss.severity === 'Critical';
                const isWarn = iss.severity === 'Warning';
                return (
                  <button
                    key={iss.issue_type}
                    onClick={() => navigate('/audit')}
                    className={`w-full text-left flex items-center gap-3 p-3 rounded-xl border transition-all hover:shadow-sm ${
                      isCrit
                        ? 'bg-red-50/50 border-red-100'
                        : isWarn
                        ? 'bg-amber-50/50 border-amber-100'
                        : 'bg-blue-50/50 border-blue-100'
                    }`}
                  >
                    <div
                      className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${
                        isCrit
                          ? 'bg-red-100 text-red-600'
                          : isWarn
                          ? 'bg-amber-100 text-amber-600'
                          : 'bg-blue-100 text-blue-600'
                      }`}
                    >
                      {isCrit ? <AlertTriangle className="w-4 h-4" /> : isWarn ? <AlertTriangle className="w-4 h-4" /> : <Info className="w-4 h-4" />}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="text-xs font-bold text-slate-900 truncate">{iss.title}</div>
                      <div className="text-[11px] text-slate-500 truncate">{iss.description}</div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-bold shrink-0 ${
                        isCrit
                          ? 'bg-red-100 text-red-700'
                          : isWarn
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-blue-100 text-blue-700'
                      }`}
                    >
                      {iss.count} {iss.count === 1 ? 'Page' : 'Pages'}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* Row 3: Donut + Page Indexing Status + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 zhar-card p-5">
          <h2 className="text-sm font-bold text-slate-900 mb-3">SEO Status by Page Type</h2>
          <div className="flex items-center justify-around gap-4">
            <div className="relative w-32 h-32">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={donutData} innerRadius={42} outerRadius={58} dataKey="value" startAngle={90} endAngle={-270} stroke="none">
                    {donutData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <div className="text-xl font-extrabold text-slate-900">{data.total_pages}</div>
                <div className="text-[10px] font-semibold text-slate-500">Pages</div>
              </div>
            </div>
            <div className="space-y-3 text-xs">
              <div className="flex items-center gap-3">
                <span className="w-2.5 h-2.5 rounded bg-emerald-600" />
                <span className="text-slate-600 w-24">Optimized</span>
                <span className="font-bold text-slate-900">
                  {data.page_status_breakdown.optimized} ({optimizedPct}%)
                </span>
              </div>
              <div className="flex items-center gap-3">
                <span className="w-2.5 h-2.5 rounded bg-slate-300" />
                <span className="text-slate-600 w-24">Not Optimized</span>
                <span className="font-bold text-slate-900">
                  {data.page_status_breakdown.not_optimized} ({100 - optimizedPct}%)
                </span>
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-4 zhar-card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
              Page Indexing Status
              <Info className="w-3.5 h-3.5 text-slate-400" />
            </h2>
            <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
              {data.indexing.source === 'gsc_verified' ? 'GSC Verified' : 'Crawler Estimate'}
            </span>
          </div>
          <div className="space-y-4">
            {[
              { label: 'Indexed', val: data.indexing.indexed, color: 'bg-emerald-500', icon: <CheckCircle2 className="w-4 h-4 text-emerald-600" /> },
              { label: 'Not Indexed', val: data.indexing.not_indexed, color: 'bg-slate-400', icon: <Clock className="w-4 h-4 text-slate-500" /> },
              { label: 'Excluded (Noindex)', val: data.indexing.excluded, color: 'bg-red-400', icon: <XCircle className="w-4 h-4 text-red-500" /> },
            ].map((row) => (
              <div key={row.label} className="flex items-center gap-3 text-xs">
                {row.icon}
                <span className="w-32 font-medium text-slate-700">{row.label}</span>
                <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full ${row.color} transition-all duration-500`}
                    style={{ width: `${Math.round((row.val / maxIndex) * 100)}%` }}
                  />
                </div>
                <span className="w-6 text-right font-bold text-slate-900">{row.val}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-4 zhar-card p-5">
          <div className="flex items-center justify-between mb-3.5">
            <h2 className="text-sm font-bold text-slate-900">Recent Activity</h2>
            <Link to="/history" className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1">
              View All <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="space-y-3">
            {data.recent_activity.map((act) => (
              <div key={act.id} className="flex items-start justify-between gap-3 text-xs">
                <div className="flex items-start gap-2.5 min-w-0">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                  <span className="font-medium text-slate-800 truncate">{act.action}</span>
                </div>
                <span className="text-[11px] text-slate-400 shrink-0">
                  {new Date(act.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
