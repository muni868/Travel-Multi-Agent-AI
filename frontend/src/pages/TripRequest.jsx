/**
 * pages/TripRequest.jsx — Trip planning request form.
 *
 * Warm travel aesthetic with serif headings, terracotta CTAs, and soft cards.
 */

import { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { tripsAPI } from '../api/client';

const EXAMPLE_PROMPTS = [
  "Plan a trip from my village near Vijayawada to Varanasi, budget ₹15,000, prefer train",
  "7-day trip from Delhi to Goa for 2 people, budget ₹50,000, interested in beaches and food",
  "Weekend getaway from Jaipur to Udaipur, budget ₹8,000, prefer bus",
  "Family trip from Mumbai to Kerala, 5 days, 4 people, budget ₹1,20,000",
];

const TRANSPORT_OPTIONS = [
  { value: 'any',    label: '🔀 Any',    desc: 'Best combination' },
  { value: 'train',  label: '🚂 Train',  desc: 'Prefer rail' },
  { value: 'bus',    label: '🚌 Bus',    desc: 'Prefer road' },
  { value: 'flight', label: '✈️ Flight', desc: 'Prefer air' },
];

export default function TripRequest() {
  const location              = useLocation();
  const [text, setText]       = useState(location.state?.request_text || '');
  const [pref, setPref]       = useState(location.state?.transport_preference || 'any');
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState('');
  const { user, logout }      = useAuth();
  const navigate              = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setError('');
    setLoading(true);
    try {
      const res = await tripsAPI.create({
        request_text: text.trim(),
        transport_preference: pref,
      });
      navigate(`/progress/${res.data.id}`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create trip. Is the backend running?');
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-topo-pattern relative">
      {/* Navbar */}
      <nav className="flex items-center justify-between gap-2 px-4 sm:px-6 py-3 sm:py-4 border-b border-warm-border bg-warm-card shadow-warm-sm flex-wrap">
        <div className="flex items-center gap-2 sm:gap-3">
          <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-gradient-to-br from-terracotta-600 to-teal-600
                          flex items-center justify-center text-sm shadow text-white font-bold shrink-0">
            ✈️
          </div>
          <span className="font-heading text-lg sm:text-xl font-bold text-warm-dark">Travel-Multi-Agent-AI</span>
        </div>
        <div className="flex items-center gap-2 sm:gap-4">
          <button id="nav-saved" onClick={() => navigate('/trips')}
            className="btn-secondary text-xs min-h-[36px] px-3">My Trips</button>
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-full bg-teal-100 border border-teal-300
                            flex items-center justify-center text-xs font-bold text-teal-800 shrink-0">
              {user?.name?.[0]?.toUpperCase() || 'U'}
            </div>
            <span className="text-xs font-semibold text-warm-dark hidden sm:block">{user?.name}</span>
          </div>
          <button id="nav-logout" onClick={logout} className="text-warm-muted hover:text-warm-dark text-xs font-medium transition whitespace-nowrap">
            Sign out
          </button>
        </div>
      </nav>

      <div className="flex-1 flex flex-col items-center justify-center p-4 sm:p-6 relative overflow-hidden">
        {/* Soft background glow */}
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[700px] h-[350px]
                        bg-terracotta-200/25 blur-[120px] rounded-full pointer-events-none" />

        <div className="w-full max-w-2xl animate-slide-up relative z-10">
          <div className="text-center mb-6 sm:mb-8">
            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-heading font-extrabold mb-3 text-warm-dark leading-tight">
              Plan Your Perfect Journey
            </h1>
            <p className="text-warm-muted text-sm sm:text-base">
              Describe your trip in plain language — our AI agents handle the rest.
            </p>
          </div>

          <form onSubmit={submit} className="space-y-4 sm:space-y-5">
            {/* Main Text Card */}
            <div className="glass p-2 bg-warm-card border border-warm-border shadow-warm-lg">
              <textarea
                id="trip-request"
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={4}
                placeholder={`e.g. "${EXAMPLE_PROMPTS[0]}"`}
                className="w-full px-4 py-3 bg-transparent text-warm-dark placeholder-warm-muted/60
                           resize-none focus:outline-none text-sm sm:text-base leading-relaxed"
                disabled={loading}
              />
              {/* Transport preference selector */}
              <div className="flex items-center gap-2 px-3 py-3 border-t border-warm-border flex-wrap bg-warm-bg/50 rounded-xl">
                {TRANSPORT_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    id={`pref-${opt.value}`}
                    type="button"
                    onClick={() => setPref(opt.value)}
                    className={`flex items-center gap-1.5 px-3 py-2 min-h-[40px] rounded-lg text-xs font-semibold
                                transition-all duration-150
                      ${pref === opt.value
                        ? 'bg-terracotta-600 text-white shadow-warm-sm'
                        : 'border border-warm-border text-warm-muted hover:border-warm-muted hover:text-warm-dark bg-warm-card'}`}
                  >
                    {opt.label}
                  </button>
                ))}
                <span className="text-[11px] font-medium text-warm-muted ml-auto hidden sm:block">Transport Mode</span>
              </div>
            </div>

            {error && (
              <div className="px-4 py-3 rounded-xl bg-rose-50 border border-rose-200
                              text-rose-700 text-xs font-medium flex items-center gap-2">
                <span>⚠️</span> <span>{error}</span>
              </div>
            )}

            <button id="submit-trip" type="submit" disabled={loading || !text.trim()}
              className="btn-primary w-full py-3.5 sm:py-4 min-h-[48px] text-sm sm:text-base">
              {loading
                ? <span className="flex items-center justify-center gap-2">
                    <svg className="animate-spin w-5 h-5 text-white" viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"/>
                    </svg>
                    Starting agents…
                  </span>
                : '🚀 Plan My Trip'}
            </button>
          </form>

          {/* Example prompts */}
          <div className="mt-6 sm:mt-8">
            <p className="text-xs font-bold uppercase tracking-wider text-warm-muted text-center mb-3">Try an example</p>
            <div className="flex flex-col gap-2">
              {EXAMPLE_PROMPTS.slice(1, 3).map((p, i) => (
                <button key={i} id={`example-${i}`}
                  onClick={() => setText(p)}
                  className="text-left px-4 py-3 min-h-[44px] rounded-xl border border-warm-border bg-warm-card
                             text-warm-muted text-xs hover:border-terracotta-500/50 hover:text-warm-dark
                             hover:bg-terracotta-50/50 transition-all duration-150 shadow-warm-sm">
                  💡 {p}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
