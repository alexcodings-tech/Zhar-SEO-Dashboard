import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, clearTokens, getAccessToken, setTokens } from '../api/client';
import type { UserSummary } from '../types';

interface AuthContextValue {
  user: UserSummary | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  can: (perm: string, websitePerms?: string[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.get<UserSummary>('/auth/me');
      setUser(me);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
    const onUnauth = () => {
      setUser(null);
    };
    window.addEventListener('zhar:unauthorized', onUnauth);
    return () => window.removeEventListener('zhar:unauthorized', onUnauth);
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const data = await api.post('/auth/login', { email, password });
    setTokens(data.access_token, data.refresh_token);
    setUser(data.user);
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // ignore
    }
    clearTokens();
    setUser(null);
  };

  const can = useCallback(
    (perm: string, websitePerms?: string[]) => {
      if (!user) return false;
      if (user.roles.includes('Super Admin')) return true;
      if (websitePerms && websitePerms.length > 0) return websitePerms.includes(perm);
      return user.permissions.includes(perm);
    },
    [user]
  );

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshUser, can }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
