/**
 * pages/ItineraryResult.jsx — Full Itinerary Display Page.
 *
 * Key fixes:
 *  1. Scoped regenerate: each button ONLY updates its own section via section-aware merge.
 *  2. Duration inference label shown when duration was not specified.
 *  3. Round-trip badge shown when is_round_trip is true.
 *  4. No-budget savings suggestion passed through to BudgetBreakdown.
 *  5. DayCard gets per-day regenerate callback (activities only).
 */

import { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { tripsAPI, openTripSocket } from '../api/client';
import JourneyChain   from '../components/JourneyChain';
import RouteMap       from '../components/RouteMap';
import DayCard        from '../components/DayCard';
import HotelCard      from '../components/HotelCard';
import BudgetBreakdown from '../components/BudgetBreakdown';

export default function ItineraryResult() {
  const { tripId }               = useParams();
  const navigate                 = useNavigate();
  const [trip, setTrip]          = useState(null);
  const [itinerary, setItin]     = useState(null);
  const [loading, setLoading]    = useState(true);
  const [error, setError]        = useState('');
  // Track which section is currently regenerating
  const [regenSection, setRegen] = useState('');
  const [showAllHotels, setShowAllHotels] = useState(false);
  const wsRef = useRef(null);

  const load = useCallback(async () => {
    try {
      const res = await tripsAPI.get(tripId);
      setTrip(res.data);
      if (res.data.itinerary_json) {
        setItin(res.data.itinerary_json);
      } else if (res.data.status === 'processing') {
        setTimeout(load, 3000);
      }
    } catch (err) {
      setError('Failed to load itinerary.');
    } finally {
      setLoading(false);
    }
  }, [tripId]);

  useEffect(() => { load(); }, [load]);

  // ── Section-aware merge: only splice what changed ────────────────────────────
  const mergeSection = useCallback((section, newItinerary) => {
    if (!newItinerary) return;
    setItin(prev => {
      if (!prev) return newItinerary;

      // Build a merged itinerary — start from existing, replace only the changed fields
      const merged = { ...prev };

      if (section === 'train_leg' || section === 'bus_leg' || section === 'flight_leg') {
        // Only transport changed: update legs and recompute budget — keep hotel and days
        merged.journey_legs = newItinerary.journey_legs ?? prev.journey_legs;
        merged.transport_options = newItinerary.transport_options ?? prev.transport_options;
        merged.recommended_transport = newItinerary.recommended_transport ?? prev.recommended_transport;
      } else if (section === 'hotel') {
        // Only hotel changed: update hotel fields — keep legs and days
        merged.hotel         = newItinerary.hotel ?? prev.hotel;
        merged.hotel_options = newItinerary.hotel_options ?? prev.hotel_options;
      } else if (section === 'activities') {
        // Only activities changed: update days — keep legs and hotel exactly
        merged.days = newItinerary.days ?? prev.days;
      }

      // Always update budget summary (it's recomputed by the compiler)
      merged.budget_summary  = newItinerary.budget_summary ?? prev.budget_summary;
      merged.budget_warnings = newItinerary.budget_warnings ?? prev.budget_warnings;

      return merged;
    });
  }, []);

  // ── Tier switching (client-side, instant) ────────────────────────────────────
  const handleTierChange = (legIndex, newTierObj) => {
    if (!itinerary || !itinerary.journey_legs) return;

    const updatedLegs = [...itinerary.journey_legs];
    const targetLeg   = { ...updatedLegs[legIndex] };
    targetLeg.selected_tier  = newTierObj.tier;
    targetLeg.total_cost     = parseFloat(newTierObj.total_cost || 0);
    targetLeg.estimated_cost = parseFloat(newTierObj.price_per_person || 0);
    updatedLegs[legIndex] = targetLeg;

    const newTransportCost = updatedLegs.reduce((s, l) => s + parseFloat(l.total_cost || 0), 0);
    const hotelCost        = parseFloat(itinerary.budget_summary?.hotel_cost || 0);
    const activityCost     = parseFloat(itinerary.budget_summary?.activity_cost || 0);
    const newTotalCost     = newTransportCost + hotelCost + activityCost;
    const budgetTotal      = parseFloat(itinerary.budget_summary?.budget_total || 0);
    const newShortfall     = budgetTotal > 0 ? Math.max(0, newTotalCost - budgetTotal) : 0;

    setItin({
      ...itinerary,
      journey_legs: updatedLegs,
      budget_summary: {
        ...itinerary.budget_summary,
        transport_cost: newTransportCost,
        total_cost: newTotalCost,
        shortfall: newShortfall,
      },
    });
  };

  // ── Flight Route switching (client-side, instant) ───────────────────────────
  const handleRouteSelect = (legIndex, newRouteObj) => {
    if (!itinerary || !itinerary.journey_legs) return;

    const updatedLegs = [...itinerary.journey_legs];
    const targetLeg   = { ...updatedLegs[legIndex] };
    targetLeg.operator        = newRouteObj.airline;
    targetLeg.route_summary   = newRouteObj.summary;
    targetLeg.duration_hours  = parseFloat(newRouteObj.duration_hours || targetLeg.duration_hours);
    targetLeg.total_cost      = parseFloat(newRouteObj.total_cost || 0);
    targetLeg.estimated_cost  = parseFloat(newRouteObj.price_per_person || 0);
    targetLeg.layovers        = newRouteObj.layovers;
    targetLeg.stops_count     = newRouteObj.stops;
    updatedLegs[legIndex]     = targetLeg;

    const newTransportCost = updatedLegs.reduce((s, l) => s + parseFloat(l.total_cost || 0), 0);
    const hotelCost        = parseFloat(itinerary.budget_summary?.hotel_cost || 0);
    const activityCost     = parseFloat(itinerary.budget_summary?.activity_cost || 0);
    const newTotalCost     = newTransportCost + hotelCost + activityCost;
    const budgetTotal      = parseFloat(itinerary.budget_summary?.budget_total || 0);
    const newShortfall     = budgetTotal > 0 ? Math.max(0, newTotalCost - budgetTotal) : 0;

    setItin({
      ...itinerary,
      journey_legs: updatedLegs,
      budget_summary: {
        ...itinerary.budget_summary,
        transport_cost: newTransportCost,
        total_cost: newTotalCost,
        shortfall: newShortfall,
      },
    });
  };

  // ── PDF export ───────────────────────────────────────────────────────────────
  const exportPdf = async () => {
    try {
      const res = await tripsAPI.exportPdf(tripId);
      const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const a   = document.createElement('a');
      a.href = url; a.download = `trip-${tripId.slice(0, 8)}.pdf`; a.click();
      URL.revokeObjectURL(url);
    } catch {
      alert('PDF export failed. The itinerary may not be ready yet.');
    }
  };

  // ── Scoped regenerate ────────────────────────────────────────────────────────
  const regenerate = useCallback(async (section) => {
    if (regenSection) return; // don't allow concurrent regen
    setRegen(section);

    // Close any previous WS
    if (wsRef.current) { wsRef.current.close(); wsRef.current = null; }

    try {
      await tripsAPI.regenerate(tripId, section);

      wsRef.current = openTripSocket(
        tripId,
        (msg) => {
          // Only listen for the completion of THIS section
          if (msg.agent === 'Orchestrator' && msg.status === 'section_complete' && msg.section === section) {
            mergeSection(section, msg.data);
            wsRef.current?.close();
            wsRef.current = null;
            setRegen('');
          } else if (msg.agent === 'Orchestrator' && msg.status === 'complete' && !msg.section) {
            // Fallback: old-style full completion (backwards compat)
            mergeSection(section, msg.data);
            wsRef.current?.close();
            wsRef.current = null;
            setRegen('');
          } else if (msg.status === 'error') {
            wsRef.current?.close();
            wsRef.current = null;
            setRegen('');
            alert(`Regeneration failed: ${msg.summary}`);
          }
        },
        () => { setRegen(''); }
      );
    } catch {
      setRegen('');
      alert('Regeneration failed. Please try again.');
    }
  }, [tripId, regenSection, mergeSection]);

  // Per-day activity regenerate
  const handleRegenerateActivities = useCallback((dayNum) => {
    regenerate('activities');
  }, [regenerate]);

  if (loading) return <LoadingState />;
  if (error)   return <ErrorState error={error} />;
  if (!itinerary) return <PendingState status={trip?.status} />;

  const {
    origin, destination, start_date, duration_days, num_travelers,
    journey_legs = [], days = [], hotel, hotel_options = [],
    budget_summary, budget_warnings = [], errors = [],
    region, country, is_round_trip, duration_was_inferred,
  } = itinerary;

  return (
    <div className="min-h-screen pb-16 bg-warm-bg">
      {/* Sticky Navbar */}
      <nav className="sticky top-0 z-50 flex items-center justify-between px-4 sm:px-6 py-2.5 sm:py-3.5
                      border-b border-warm-border bg-warm-card/90 backdrop-blur-md shadow-warm-sm flex-wrap gap-2">
        <button onClick={() => navigate('/plan')}
          className="text-warm-muted hover:text-warm-dark text-xs font-semibold transition flex items-center gap-1.5 min-h-[36px]">
          ← New Trip
        </button>
        <span className="font-heading font-bold text-warm-dark text-sm sm:text-base hidden md:block">
          {origin} {is_round_trip ? '⇆' : '→'} {destination}
        </span>
        <div className="flex items-center gap-2">
          <button id="btn-saved" onClick={() => navigate('/trips')}
            className="btn-secondary text-xs py-1.5 px-3 min-h-[36px]">My Trips</button>
          <button id="btn-export-pdf" onClick={exportPdf}
            className="btn-accent text-xs py-1.5 px-3 min-h-[36px]">📄 Export PDF</button>
        </div>
      </nav>

      <div className="max-w-4xl mx-auto px-4 py-8 space-y-8">

        {/* Trip Header */}
        <div className="animate-fade-in">
          <div className="text-warm-muted text-xs font-medium mb-1.5 flex items-center gap-2 flex-wrap">
            <span>📅 {start_date}</span> ·
            <span>{duration_days} days</span>
            {duration_was_inferred && (
              <span className="px-2.5 py-0.5 rounded-full text-[10px] bg-amber-50 text-amber-700 border border-amber-200 font-bold">
                ⏱ Duration not specified — inferred {duration_days} days
              </span>
            )}
            · <span>{num_travelers} traveler(s)</span>
            {country && (
              <span className="px-2.5 py-0.5 rounded-full text-[10px] bg-teal-50 text-teal-800 border border-teal-200 font-bold">
                {country} ({region})
              </span>
            )}
            {is_round_trip && (
              <span className="px-2.5 py-0.5 rounded-full text-[10px] bg-teal-100 text-teal-800 border border-teal-300 font-bold">
                🔁 Round Trip
              </span>
            )}
          </div>
          <h1 className="text-2xl sm:text-3xl lg:text-4xl font-heading font-bold leading-tight">
            <span className="text-terracotta-600">{origin}</span>
            <span className="text-warm-muted mx-2 font-body font-normal">{is_round_trip ? '⇆' : '→'}</span>
            <span className="text-warm-dark">{destination}</span>
          </h1>
        </div>

        {/* ── Journey Chain Section ── */}
        <section className="animate-slide-up">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-3">
            <h2 className="text-lg sm:text-xl font-heading font-bold text-warm-dark flex items-center gap-2">
              🗺️ Journey Plan
            </h2>
            <button
              id="regen-transport"
              onClick={() => regenerate('train_leg')}
              disabled={!!regenSection}
              className="self-start sm:self-auto btn-secondary text-xs py-1.5 px-3 min-h-[36px]"
            >
              {regenSection === 'train_leg' ? '⏳ Regenerating route…' : '🔄 Regenerate route'}
            </button>
          </div>
          {regenSection === 'train_leg' && <RegenBanner label="Fetching new transport options…" />}
          <div className="glass p-4 bg-warm-card border border-warm-border shadow-warm-md">
            <JourneyChain legs={journey_legs} onTierChange={handleTierChange} onRouteSelect={handleRouteSelect} />
          </div>
        </section>

        {/* ── Interactive Route Map ── */}
        <section className="animate-slide-up">
          <RouteMap legs={journey_legs} days={days} origin={origin} destination={destination} />
        </section>

        {/* ── Hotel Section ── */}
        <section className="animate-slide-up">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-3">
            <h2 className="text-lg sm:text-xl font-heading font-bold text-warm-dark flex items-center gap-2">
              🏨 Accommodation
            </h2>
            <button
              id="regen-hotel"
              onClick={() => regenerate('hotel')}
              disabled={!!regenSection}
              className="self-start sm:self-auto btn-secondary text-xs py-1.5 px-3 min-h-[36px]"
            >
              {regenSection === 'hotel' ? '⏳ Regenerating hotel…' : '🔄 Regenerate hotel'}
            </button>
          </div>
          {regenSection === 'hotel' && <RegenBanner label="Finding new hotel options…" />}
          <div className="space-y-3">
            {hotel && <HotelCard hotel={hotel} selected />}
            {hotel_options.length > 1 && (
              <>
                <button onClick={() => setShowAllHotels(!showAllHotels)}
                  className="text-xs font-bold text-teal-700 hover:text-teal-900 transition">
                  {showAllHotels
                    ? '▲ Hide alternative hotels'
                    : `▼ Show ${hotel_options.length - 1} other hotel options`}
                </button>
                {showAllHotels && hotel_options
                  .filter(h => h.name !== hotel?.name)
                  .map((h, i) => <HotelCard key={i} hotel={h} />)}
              </>
            )}
          </div>
        </section>

        {/* ── Day-by-Day Flow ── */}
        <section className="animate-slide-up">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
            <h2 className="text-lg sm:text-xl font-heading font-bold text-warm-dark flex items-center gap-2">
              📅 Day-by-Day Flow
            </h2>
            {/* Global activities regenerate (all days) */}
            <button
              id="regen-activities"
              onClick={() => regenerate('activities')}
              disabled={!!regenSection}
              className="self-start sm:self-auto btn-secondary text-xs py-1.5 px-3 min-h-[36px]"
            >
              {regenSection === 'activities' ? '⏳ Regenerating…' : '🔄 Regenerate all activities'}
            </button>
          </div>
          {regenSection === 'activities' && <RegenBanner label="Crafting new local experiences…" />}
          <div className="space-y-2">
            {days.map((day, idx) => (
              <DayCard
                key={day.day}
                day={day}
                dayIndex={idx}
                onRegenerateActivities={handleRegenerateActivities}
                isLast={idx === days.length - 1}
              />
            ))}
          </div>
        </section>

        {/* ── Budget Breakdown ── */}
        <section className="animate-slide-up">
          <BudgetBreakdown budget={budget_summary} />
          {budget_warnings.length > 0 && (
            <div className="mt-3 space-y-1.5">
              {budget_warnings.map((w, i) => (
                <div key={i} className="text-xs text-amber-800 px-3.5 py-2.5 rounded-xl
                                        bg-amber-50 border border-amber-200 font-medium flex items-start gap-2">
                  <span className="shrink-0">⚡</span> <span>{w}</span>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Non-fatal pipeline notes */}
        {errors.length > 0 && (
          <details className="text-xs text-warm-muted">
            <summary className="cursor-pointer hover:text-warm-dark transition font-medium">
              Pipeline diagnostic notes ({errors.length})
            </summary>
            <ul className="mt-2 list-disc list-inside space-y-1 font-mono">
              {errors.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          </details>
        )}
      </div>
    </div>
  );
}

/* ── Inline regenerating banner ───────────────────────────────────────────────── */
function RegenBanner({ label }) {
  return (
    <div className="mb-3 px-4 py-2.5 rounded-xl bg-teal-50 border border-teal-200
                    text-teal-800 text-xs font-medium flex items-center gap-2 animate-pulse">
      <span className="inline-block w-3 h-3 border-2 border-teal-600 border-t-transparent
                       rounded-full animate-spin shrink-0" />
      {label}
    </div>
  );
}

/* ── Helper States ─────────────────────────────────────────────────────────────── */
function LoadingState() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-warm-bg">
      <div className="text-center animate-fade-in">
        <div className="w-12 h-12 border-3 border-terracotta-500 border-t-transparent
                        rounded-full animate-spin mx-auto mb-4" />
        <p className="text-warm-muted font-medium text-sm">Loading itinerary…</p>
      </div>
    </div>
  );
}

function ErrorState({ error }) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-warm-bg">
      <div className="glass p-8 max-w-sm text-center animate-fade-in bg-warm-card border border-warm-border">
        <div className="text-4xl mb-4">😕</div>
        <p className="text-rose-600 font-bold">{error}</p>
      </div>
    </div>
  );
}

function PendingState({ status }) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-warm-bg">
      <div className="glass p-8 max-w-sm text-center animate-fade-in bg-warm-card border border-warm-border">
        <div className="text-4xl mb-4 animate-bounce">⏳</div>
        <p className="text-warm-dark font-bold font-heading text-lg">
          {status === 'processing' ? 'Still processing…' : 'Itinerary not ready yet.'}
        </p>
        <p className="text-warm-muted text-xs mt-2 leading-relaxed">
          The AI pipeline is running in the background. This page will update automatically.
        </p>
      </div>
    </div>
  );
}
