import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { WorkspaceProvider } from './context/WorkspaceContext';
import { Layout } from './components/Layout';
import { LoadingState } from './components/ui';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { GlobalSeoPage } from './pages/GlobalSeoPage';
import { PagesPage } from './pages/PagesPage';
import { PageEditorPage } from './pages/PageEditorPage';
import { SocialSeoPage } from './pages/SocialSeoPage';
import { SchemaPage } from './pages/SchemaPage';
import { SitemapPage } from './pages/SitemapPage';
import { RobotsPage } from './pages/RobotsPage';
import { RedirectsPage } from './pages/RedirectsPage';
import { AuditPage } from './pages/AuditPage';
import { HistoryPage } from './pages/HistoryPage';
import { ApprovalsPage } from './pages/ApprovalsPage';
import { WebsitesPage } from './pages/WebsitesPage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { TeamPage } from './pages/TeamPage';
import { SettingsPage } from './pages/SettingsPage';

function ProtectedShell() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-canvas p-6">
        <div className="max-w-sm w-full">
          <LoadingState label="Initializing ZHAR SEO Platform..." />
        </div>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;

  return (
    <WorkspaceProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/global-seo" element={<GlobalSeoPage />} />
          <Route path="/pages" element={<PagesPage />} />
          <Route path="/pages/:pageId/edit" element={<PageEditorPage />} />
          <Route path="/social" element={<SocialSeoPage />} />
          <Route path="/schema" element={<SchemaPage />} />
          <Route path="/sitemap" element={<SitemapPage />} />
          <Route path="/robots" element={<RobotsPage />} />
          <Route path="/redirects" element={<RedirectsPage />} />
          <Route path="/audit" element={<AuditPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/approvals" element={<ApprovalsPage />} />
          <Route path="/websites" element={<WebsitesPage />} />
          <Route path="/integrations" element={<IntegrationsPage />} />
          <Route path="/team" element={<TeamPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </WorkspaceProvider>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/*" element={<ProtectedShell />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
