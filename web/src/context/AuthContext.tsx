import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  apiRequest,
  clearStoredTokens,
  getStoredAccessToken,
  getStoredRefreshToken,
  setStoredTokens,
} from '../lib/api';
import { UserSummary } from '../types';

interface AuthContextValue {
  user: UserSummary | null;
  profileId: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserSummary>;
  adminLogin: (email: string, password: string) => Promise<UserSummary>;
  register: (payload: Record<string, any>) => Promise<UserSummary>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [profileId, setProfileId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredAccessToken();
    if (!token) {
      setUser(null);
      setProfileId(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<{ user: UserSummary; profile_id: string | null }>('/auth/me');
      setUser(data.user);
      setProfileId(data.profile_id);
    } catch {
      clearStoredTokens();
      setUser(null);
      setProfileId(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token: string;
      user: UserSummary;
      profile_id: string | null;
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setProfileId(data.profile_id);
    return data.user;
  }, []);

  const adminLogin = useCallback(async (email: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token: string;
      user: UserSummary;
      profile_id: string | null;
    }>('/auth/admin/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setProfileId(data.profile_id);
    return data.user;
  }, []);

  const register = useCallback(async (payload: Record<string, any>) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token: string;
      user: UserSummary;
      profile_id: string | null;
    }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setStoredTokens(data.access_token, data.refresh_token);
    setUser(data.user);
    setProfileId(data.profile_id);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    const refresh = getStoredRefreshToken();
    try {
      if (getStoredAccessToken()) {
        await apiRequest('/auth/logout', {
          method: 'POST',
          body: JSON.stringify({ refresh_token: refresh }),
        });
      }
    } catch {
      // ignore if token already expired
    } finally {
      clearStoredTokens();
      setUser(null);
      setProfileId(null);
    }
  }, []);

  return (
    <AuthContext.Provider value={{ user, profileId, loading, login, adminLogin, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
