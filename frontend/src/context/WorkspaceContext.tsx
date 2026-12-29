import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import type { NotificationItem, WebsiteSummary } from '../types';
import { useAuth } from './AuthContext';

export interface ToastMessage {
  id: number;
  type: 'success' | 'error' | 'warning' | 'info';
  text: string;
}

interface WorkspaceContextValue {
  websites: WebsiteSummary[];
  selectedWebsite: WebsiteSummary | null;
  selectedWebsiteId: string;
  selectWebsite: (id: string) => void;
  refreshWebsites: () => Promise<void>;
  loadingWebsites: boolean;
  notifications: NotificationItem[];
  unreadCount: number;
  refreshNotifications: () => Promise<void>;
  markNotificationRead: (id: string) => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
  toasts: ToastMessage[];
  notify: (text: string, type?: ToastMessage['type']) => void;
  dismissToast: (id: number) => void;
  workspaceTick: number;
  bumpWorkspace: () => void;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);
const SELECTED_SITE_KEY = 'zhar_selected_website_id';

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [websites, setWebsites] = useState<WebsiteSummary[]>([]);
  const [selectedWebsiteId, setSelectedWebsiteId] = useState<string>(
    localStorage.getItem(SELECTED_SITE_KEY) || ''
  );
  const [loadingWebsites, setLoadingWebsites] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [workspaceTick, setWorkspaceTick] = useState(0);

  const notify = useCallback((text: string, type: ToastMessage['type'] = 'success') => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, type, text }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshWebsites = useCallback(async () => {
    if (!user) {
      setWebsites([]);
      return;
    }
    setLoadingWebsites(true);
    try {
      const list = await api.get<WebsiteSummary[]>('/websites');
      setWebsites(list);
      setSelectedWebsiteId((curr) => {
        if (curr && list.some((w) => w.id === curr)) return curr;
        const first = list[0]?.id || '';
        if (first) localStorage.setItem(SELECTED_SITE_KEY, first);
        return first;
      });
    } catch {
      // handled silently
    } finally {
      setLoadingWebsites(false);
    }
  }, [user]);

  const refreshNotifications = useCallback(async () => {
    if (!user) return;
    try {
      const data = await api.get<{ unread_count: number; items: NotificationItem[] }>('/notifications');
      setNotifications(data.items);
      setUnreadCount(data.unread_count);
    } catch {
      // ignore
    }
  }, [user]);

  useEffect(() => {
    refreshWebsites();
    refreshNotifications();
  }, [refreshWebsites, refreshNotifications, workspaceTick]);

  const selectWebsite = useCallback((id: string) => {
    setSelectedWebsiteId(id);
    localStorage.setItem(SELECTED_SITE_KEY, id);
  }, []);

  const markNotificationRead = useCallback(async (id: string) => {
    await api.post(`/notifications/${id}/read`);
    refreshNotifications();
  }, [refreshNotifications]);

  const markAllNotificationsRead = useCallback(async () => {
    await api.post('/notifications/read-all');
    refreshNotifications();
  }, [refreshNotifications]);

  const bumpWorkspace = useCallback(() => setWorkspaceTick((n) => n + 1), []);

  const selectedWebsite = websites.find((w) => w.id === selectedWebsiteId) || websites[0] || null;

  return (
    <WorkspaceContext.Provider
      value={{
        websites,
        selectedWebsite,
        selectedWebsiteId: selectedWebsite?.id || '',
        selectWebsite,
        refreshWebsites,
        loadingWebsites,
        notifications,
        unreadCount,
        refreshNotifications,
        markNotificationRead,
        markAllNotificationsRead,
        toasts,
        notify,
        dismissToast,
        workspaceTick,
        bumpWorkspace,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error('useWorkspace must be used inside WorkspaceProvider');
  return ctx;
}
