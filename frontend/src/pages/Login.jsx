/**
 * pages/Login.jsx — Login & Signup page.
 *
 * Provides clear error logging and user-facing messages, generic placeholders,
 * and format-less password entry (accepts any non-empty password string).
 */

import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

export default function Login() {
  const [tab, setTab]           = useState('login'); // 'login' | 'signup'
  const [form, setForm]         = useState({ name: '', email: '', password: '', home_city: '' });
  const [error, setError]       = useState('');
  const [sessionNotice, setNotice] = useState('');
  const [loading, setLoading]   = useState(false);

  const { login, signup, sessionExpiredMessage, clearSessionMessage } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const expiredFlag = sessionStorage.getItem('session_expired');
    if (expiredFlag || sessionExpiredMessage) {
      setNotice('Session expired, please log in again.');
      sessionStorage.removeItem('session_expired');
      clearSessionMessage();
    }
  }, [sessionExpiredMessage, clearSessionMessage]);

  const handle = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const formatErrorMessage = (err) => {
    // Log actual error details to browser console for developer inspection
    console.error('[Auth Error]', {
      status: err.response?.status,
      data: err.response?.data,
      error: err,
    });

    const detail = err.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d) => {
          if (typeof d === 'string') return d;
          const msg = d.msg || '';
          return msg.replace(/^Value error,\s*/i, '');
        })
        .filter(Boolean)
        .join(' ');
    }
    if (err.response?.data?.message) {
      return err.response.data.message;
    }
    if (!err.response) {
      return 'Network error: Unable to connect to the backend server.';
    }
    return `Request failed with status code ${err.response.status}.`;
  };

  const validateClientSide = () => {
    if (tab === 'signup') {
      if (!form.name.trim() || form.name.trim().length < 2) {
        return 'Full name must be at least 2 characters.';
      }
    }
    if (!form.email.trim()) {
      return 'Email address is required.';
    }
    if (!form.password) {
      return 'Password is required.';
    }
    return null;
  };

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');

    const clientErr = validateClientSide();
    if (clientErr) {
      setError(clientErr);
      return;
    }

    setLoading(true);
    try {
      if (tab === 'login') {
        await login(form.email.trim(), form.password);
      } else {
        await signup(form.name.trim(), form.email.trim(), form.password, form.home_city.trim());
      }
      navigate('/plan');
    } catch (err) {
      setError(formatErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-topo-pattern relative overflow-hidden">
      {/* Background soft glow washes */}
      <div className="absolute top-[-10%] left-[-10%] w-[500px] h-[500px] rounded-full
                      bg-terracotta-200/30 blur-[100px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[500px] h-[500px] rounded-full
                      bg-teal-100/40 blur-[100px] pointer-events-none" />

      <div className="glass w-full max-w-md p-5 sm:p-8 animate-fade-in relative z-10 bg-warm-card shadow-warm-lg border border-warm-border rounded-2xl">
        {/* Logo & Header */}
        <div className="text-center mb-6 sm:mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 sm:w-14 sm:h-14 rounded-2xl
                          bg-gradient-to-br from-terracotta-500 to-teal-600 mb-3 sm:mb-4 shadow-warm-md text-white text-2xl">
            ✈️
          </div>
          <h1 className="text-2xl sm:text-3xl font-heading font-bold text-warm-dark mb-1">
            Travel-Multi-Agent-AI
          </h1>
          <p className="text-warm-muted text-xs sm:text-sm font-medium">Your personal AI travel guide</p>
        </div>

        {/* Session Expired Notice */}
        {sessionNotice && (
          <div className="mb-5 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200
                          text-amber-800 text-xs font-semibold flex items-center gap-2">
            <span>⏰</span> <span>{sessionNotice}</span>
          </div>
        )}

        {/* Tab Switcher */}
        <div className="flex rounded-xl bg-warm-inner p-1 mb-6 border border-warm-border">
          {['login', 'signup'].map((t) => (
            <button
              key={t}
              id={`tab-${t}`}
              type="button"
              onClick={() => { setTab(t); setError(''); setNotice(''); }}
              className={`flex-1 py-2.5 min-h-[44px] rounded-lg text-xs font-bold uppercase tracking-wider transition-all duration-200
                ${tab === t
                  ? 'bg-terracotta-600 text-white shadow-warm-sm'
                  : 'text-warm-muted hover:text-warm-dark'}`}
            >
              {t === 'login' ? 'Sign In' : 'Sign Up'}
            </button>
          ))}
        </div>

        <form onSubmit={submit} className="space-y-4">
          {tab === 'signup' && (
            <>
              <div>
                <label className="label">Full Name</label>
                <input id="name" name="name" type="text" required
                  className="input min-h-[44px]" placeholder="Enter your name"
                  value={form.name} onChange={handle} />
              </div>
              <div>
                <label className="label">Home City / Village (Optional)</label>
                <input id="home_city" name="home_city" type="text"
                  className="input min-h-[44px]" placeholder="Enter your city or village"
                  value={form.home_city} onChange={handle} />
                <p className="text-[11px] text-warm-muted mt-1.5 font-medium">
                  Used to automatically pre-fill your trip origin.
                </p>
              </div>
            </>
          )}

          <div>
            <label className="label">Email Address</label>
            <input id="email" name="email" type="email" required
              className="input min-h-[44px]" placeholder="Enter your email"
              value={form.email} onChange={handle} />
          </div>

          <div>
            <label className="label">Password</label>
            <input id="password" name="password" type="password" required
              className="input min-h-[44px]" placeholder="Enter your password"
              value={form.password} onChange={handle} />
          </div>

          {error && (
            <div className="flex items-start gap-2 px-4 py-3 rounded-xl
                            bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold">
              <span className="shrink-0 mt-0.5">⚠️</span> <span>{error}</span>
            </div>
          )}

          <button id="submit-auth" type="submit" disabled={loading} className="btn-primary w-full mt-2 py-3.5 min-h-[48px] text-sm">
            {loading
              ? <span className="flex items-center justify-center gap-2">
                  <svg className="animate-spin w-4 h-4 text-white" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"/>
                  </svg>
                  {tab === 'login' ? 'Signing in…' : 'Creating account…'}
                </span>
              : (tab === 'login' ? 'Sign In' : 'Create Account')}
          </button>
        </form>
      </div>
    </div>
  );
}
