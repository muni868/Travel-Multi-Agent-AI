/**
 * contexts/AuthContext.jsx — JWT auth state + helpers.
 *
 * Persists token and user data in localStorage so sessions survive tab/browser closure.
 * Verifies token validity on app load via /auth/me to handle expired sessions cleanly.
 */

import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authAPI } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const stored = localStorage.getItem('user');
      return stored ? JSON.parse(stored) : null;
    } catch {
      return null;
    }
  });

  const [loadingInitial, setLoadingInitial] = useState(true);
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState('');

  const _persist = (token, userData) => {
    localStorage.setItem('token', token);
    localStorage.setItem('user', JSON.stringify(userData));
    setUser(userData);
  };

  const logout = useCallback(() => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setUser(null);
  }, []);

  // Validate token on app load
  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      setLoadingInitial(false);
      return;
    }

    authAPI.me()
      .then((res) => {
        const userData = {
          id: res.data.id,
          name: res.data.name,
          email: res.data.email,
          home_city: res.data.home_city,
        };
        localStorage.setItem('user', JSON.stringify(userData));
        setUser(userData);
      })
      .catch((err) => {
        if (err.response?.status === 401) {
          logout();
          setSessionExpiredMessage('Your session has expired. Please log in again.');
        }
      })
      .finally(() => {
        setLoadingInitial(false);
      });
  }, [logout]);

  const signup = useCallback(async (name, email, password, homeCity) => {
    setSessionExpiredMessage('');
    const res = await authAPI.signup({ name, email, password, home_city: homeCity });
    _persist(res.data.access_token, {
      id:        res.data.user_id,
      name:      res.data.name,
      email,
      home_city: res.data.home_city,
    });
    return res.data;
  }, []);

  const login = useCallback(async (email, password) => {
    setSessionExpiredMessage('');
    const res = await authAPI.login({ email, password });
    _persist(res.data.access_token, {
      id:        res.data.user_id,
      name:      res.data.name,
      email,
      home_city: res.data.home_city,
    });
    return res.data;
  }, []);

  const clearSessionMessage = () => setSessionExpiredMessage('');

  return (
    <AuthContext.Provider value={{
      user,
      loadingInitial,
      sessionExpiredMessage,
      clearSessionMessage,
      signup,
      login,
      logout,
    }}>
      {!loadingInitial && children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within <AuthProvider>');
  return ctx;
}
