/**
 * pages/SavedTrips.jsx — List of past trips for the logged-in user.
 *
 * Warm travel design aesthetic with serif headings, terracotta accents, and soft cards.
 */

import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { tripsAPI } from '../api/client';
import { useAuth } from '../contexts/AuthContext';

const STATUS_CONFIG = {
  complete:   { label: 'Complete',   cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  processing: { label: 'Processing', cls: 'bg-teal-50 text-teal-700 border-teal-200'         },
  pending:    { label: 'Pending',    cls: 'bg-stone-100 text-stone-600 border-stone-200'      },
  failed:     { label: 'Failed',     cls: 'bg-rose-50 text-rose-700 border-rose-200'            },
};

export default function SavedTrips() {
  const [trips, setTrips]   = useState([]);
  const [loading, setLoading] = useState(true);
  const { user, logout }    = useAuth();
  const navigate            = useNavigate();

  useEffect(() => {
    tripsAPI.list()
      .then((res) => setTrips(res.data))
      .catch(() => setTrips([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-warm-bg">
      {/* Navbar */}
      <nav className="flex items-center justify-between gap-2 px-4 sm:px-6 py-3 sm:py-4 border-b border-warm-border bg-warm-card shadow-warm-sm flex-wrap">
        <div className="flex items-center gap-3">
          <button onClick={() => navigate('/plan')}
            className="flex items-center gap-2 text-warm-muted hover:text-warm-dark transition text-xs font-semibold min-h-[36px]">
            ← Plan New Trip
          </button>
        </div>
        <span className="font-heading font-bold text-lg sm:text-xl text-warm-dark">My Saved Trips</span>
        <div className="flex items-center gap-3">
          <span className="text-xs font-semibold text-warm-dark hidden sm:block">{user?.name}</span>
          <button id="nav-logout" onClick={logout}
            className="text-warm-muted hover:text-warm-dark text-xs font-medium transition min-h-[36px]">Sign out</button>
        </div>
      </nav>

      <div className="max-w-3xl mx-auto w-full px-4 py-6 sm:py-10">
        <h1 className="text-2xl sm:text-3xl font-heading font-bold text-warm-dark mb-4 sm:mb-6">Your Travel History</h1>

        {loading && (
          <div className="flex items-center justify-center py-20">
            <div className="w-8 h-8 border-2 border-terracotta-500 border-t-transparent
                            rounded-full animate-spin" />
          </div>
        )}

        {!loading && trips.length === 0 && (
          <div className="glass p-10 text-center animate-fade-in bg-warm-card border border-warm-border">
            <div className="text-5xl mb-4">✈️</div>
            <p className="text-warm-muted font-medium mb-4">No saved trips yet.</p>
            <button onClick={() => navigate('/plan')} className="btn-primary">
              Plan Your First Trip
            </button>
          </div>
        )}

        <div className="space-y-3.5">
          {trips.map((trip) => {
            const cfg = STATUS_CONFIG[trip.status] || STATUS_CONFIG.pending;
            const dest = trip.itinerary_json?.destination || trip.parsed_json?.destination || '—';
            const origin = trip.itinerary_json?.origin || trip.parsed_json?.origin || '—';
            const date = trip.created_at
              ? new Date(trip.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
              : '';

            return (
              <div key={trip.id} id={`trip-${trip.id.slice(0,8)}`}
                className="glass p-5 card-hover cursor-pointer animate-fade-in bg-warm-card border border-warm-border shadow-warm-sm"
                onClick={() => navigate(
                  trip.status === 'complete' ? `/result/${trip.id}` : `/progress/${trip.id}`
                )}>
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1 flex-wrap">
                      <span className="font-heading font-bold text-warm-dark text-sm sm:text-base">
                        {origin} → {dest}
                      </span>
                      <span className={`status-badge border ${cfg.cls}`}>{cfg.label}</span>
                    </div>
                    <p className="text-warm-muted text-xs leading-relaxed line-clamp-2">
                      {trip.request_text}
                    </p>
                    <div className="text-[11px] font-medium text-warm-muted mt-2 font-mono">{date}</div>
                  </div>
                  <div className="text-teal-700 font-bold text-sm shrink-0 mt-1">→</div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
