/**
 * components/JourneyChain.jsx — Connected multi-leg journey visualization with Tier controls.
 *
 * Warm travel aesthetic with teal connector lines, terracotta details,
 * soft pill LIVE vs ESTIMATED price badges, and interactive tier selectors.
 */

import { useState } from 'react';

const MODE_ICONS = {
  train:    '🚂',
  bus:      '🚌',
  flight:   '✈️',
  auto:     '🛺',
  cab:      '🚗',
  'auto/cab': '🛺',
  taxi:     '🚕',
};

const MODE_COLORS = {
  train:    'from-teal-50 to-warm-card border-teal-200 text-teal-800',
  bus:      'from-emerald-50 to-warm-card border-emerald-200 text-emerald-800',
  flight:   'from-terracotta-50 to-warm-card border-terracotta-200 text-terracotta-800',
  'auto/cab': 'from-amber-50 to-warm-card border-amber-200 text-amber-800',
  auto:     'from-amber-50 to-warm-card border-amber-200 text-amber-800',
  cab:      'from-amber-50 to-warm-card border-amber-200 text-amber-800',
};

function LegCard({ leg, legIndex, onTierChange, onRouteSelect }) {
  const [showTiers, setShowTiers] = useState(false);
  const [showRoutes, setShowRoutes] = useState(false);

  const segmentType = leg.segment_type || (leg.layovers ? 'international_flight' : 'domestic');
  const isIntl = segmentType === 'international_flight';
  const isDomesticFlight = segmentType === 'domestic_flight';

  let modeKey = (leg.mode || '').toLowerCase();
  let icon = MODE_ICONS[modeKey] || '🚗';
  if (isIntl) icon = '✈️';
  if (isDomesticFlight) icon = '🛫';

  let color = MODE_COLORS[modeKey] || 'from-warm-inner to-warm-card border-warm-border';
  if (isIntl) color = 'from-terracotta-100/80 via-warm-card to-teal-50/60 border-terracotta-300 text-terracotta-900 shadow-warm-md';

  const isFallback = leg.is_fallback;
  const isLive = leg.is_live_data;
  const currentTier = leg.selected_tier || 'Standard';
  const tierOptions = leg.tier_options || [];
  const altRoutes = leg.alternative_routes || leg.options || [];

  const currentCost = floatVal(leg.total_cost);
  const cheaperTier = tierOptions.find(t => floatVal(t.total_cost) < currentCost);

  return (
    <div className={`relative glass rounded-xl border bg-gradient-to-br ${color}
                     ${isFallback ? 'ring-2 ring-amber-400/60' : ''}
                     transition-all duration-200 hover:-translate-y-0.5 w-[240px] sm:w-[265px] shrink-0 shadow-warm-sm flex flex-col justify-between`}>

      {/* Top Badges */}
      <div className="flex items-center justify-between px-3 pt-2.5 flex-wrap gap-1">
        {isIntl ? (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-terracotta-600 text-white shadow-warm-sm uppercase tracking-wider">
            🌐 INTL FLIGHT
          </span>
        ) : isDomesticFlight ? (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-teal-700 text-white shadow-warm-sm uppercase tracking-wider">
            ✈️ DOMESTIC FLIGHT
          </span>
        ) : isFallback ? (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 border border-amber-300 text-amber-800">
            via detour
          </span>
        ) : (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-teal-100 border border-teal-300 text-teal-800 uppercase tracking-wider">
            🚗 GROUND
          </span>
        )}

        {/* Live vs Estimated Badge */}
        {isLive ? (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 border border-emerald-300 text-emerald-800 flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 animate-pulse" /> LIVE
          </span>
        ) : (
          <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-stone-100 border border-stone-200 text-stone-600">
            ESTIMATED
          </span>
        )}
      </div>

      <div className="p-3 pt-2">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-1.5">
            <span className="text-xl">{icon}</span>
            <span className="text-xs font-bold uppercase tracking-wider text-warm-dark truncate max-w-[110px]">
              {leg.operator || leg.mode}
            </span>
          </div>
          {currentTier && !isIntl && (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-teal-100 border border-teal-300 text-teal-800">
              {currentTier}
            </span>
          )}
        </div>

        {/* Route Summary or Origin -> Destination */}
        <div className="text-xs text-warm-muted space-y-0.5">
          {isIntl && leg.route_summary ? (
            <div className="font-bold text-terracotta-700 text-xs bg-warm-card/80 p-1.5 rounded-lg border border-terracotta-200">
              📍 {leg.route_summary}
            </div>
          ) : (
            <>
              <div className="font-semibold text-warm-dark text-sm truncate max-w-[200px]">
                {leg.from_location}
              </div>
              <div className="text-teal-600 flex items-center gap-2 font-medium">
                <span>↓</span>
                {leg.estimated_distance_km && (
                  <span className="text-[10px] text-warm-muted font-mono">
                    ~{Math.round(leg.estimated_distance_km)} km
                  </span>
                )}
              </div>
              <div className="font-semibold text-warm-dark text-sm truncate max-w-[200px]">
                {leg.to_location}
              </div>
            </>
          )}
        </div>

        {/* Layover Sub-stops Breakdown */}
        {isIntl && leg.layovers && leg.layovers.length > 0 && (
          <div className="mt-2 text-[10px] bg-amber-50/90 p-2 rounded-lg border border-amber-200 text-amber-900 space-y-1">
            <div className="font-bold flex items-center gap-1">
              <span>🛑</span> {leg.stops_count || leg.layovers.length} Layover Stop(s):
            </div>
            {leg.layovers.map((l, i) => (
              <div key={i} className="flex items-center justify-between font-medium">
                <span>📍 {l.airport}</span>
                <span className="font-bold text-amber-800">({l.duration})</span>
              </div>
            ))}
          </div>
        )}

        {leg.duration_hours && (
          <div className="mt-2 text-[11px] text-warm-dark font-medium flex items-center gap-1.5 bg-warm-inner/80 p-1.5 rounded-lg border border-warm-border">
            <span>⏱</span> <span>Total duration: <strong>{leg.duration_hours}h</strong></span>
          </div>
        )}

        {/* Cost & Controls */}
        <div className="mt-3 pt-2 border-t border-warm-border flex items-center justify-between">
          <div className="text-xs font-bold text-terracotta-600">
            ₹{floatVal(leg.total_cost).toLocaleString('en-IN')}
          </div>

          {/* International Route Selector Toggle */}
          {isIntl && altRoutes.length > 1 && (
            <button
              onClick={() => setShowRoutes(!showRoutes)}
              className="text-[10px] font-bold text-terracotta-700 hover:text-terracotta-900 bg-terracotta-50 px-2 py-1 rounded-lg border border-terracotta-200"
            >
              {showRoutes ? '▲ Hide Routes' : '⚙ Switch Route'}
            </button>
          )}

          {/* Ground / Domestic Tier Selector Toggle */}
          {!isIntl && tierOptions.length > 1 && (
            <button
              onClick={() => setShowTiers(!showTiers)}
              className="text-[10px] font-bold text-teal-700 hover:text-teal-900 bg-teal-50 px-2 py-1 rounded-lg border border-teal-200"
            >
              {showTiers ? '▲ Hide Tiers' : '⚙ Change Tier'}
            </button>
          )}
        </div>

        {/* Interactive Flight Route Selector Dropdown */}
        {isIntl && showRoutes && altRoutes.length > 1 && (
          <div className="mt-2 p-2 rounded-lg bg-warm-card border border-terracotta-200 space-y-1.5 animate-fade-in text-[11px]">
            <div className="font-bold text-terracotta-800 text-[10px] uppercase tracking-wider mb-1">
              Select Flight Route Option:
            </div>
            {altRoutes.map((r, idx) => {
              const isSelected = (r.summary === leg.route_summary) || (floatVal(r.total_cost) === currentCost);
              return (
                <div
                  key={idx}
                  onClick={() => {
                    if (onRouteSelect) onRouteSelect(legIndex, r);
                    setShowRoutes(false);
                  }}
                  className={`p-2 min-h-[44px] rounded-md cursor-pointer flex flex-col justify-between border transition
                    ${isSelected
                      ? 'bg-terracotta-50 border-terracotta-300 font-bold text-terracotta-900'
                      : 'hover:bg-warm-inner border-warm-border text-warm-dark'}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold">{r.airline}</span>
                    <span className="font-bold text-terracotta-600">₹{floatVal(r.total_cost).toLocaleString('en-IN')}</span>
                  </div>
                  <div className="text-[10px] text-warm-muted truncate">{r.summary} ({r.duration_hours}h)</div>
                </div>
              );
            })}
          </div>
        )}

        {/* Interactive Tier Selection Dropdown */}
        {!isIntl && showTiers && tierOptions.length > 1 && (
          <div className="mt-2 p-2 rounded-lg bg-warm-card border border-warm-border space-y-1.5 animate-fade-in text-[11px]">
            <div className="font-bold text-warm-dark text-[10px] uppercase tracking-wider mb-1">
              Select Class Tier:
            </div>
            {tierOptions.map((t, idx) => {
              const isSelected = t.tier === currentTier;
              return (
                <div
                  key={idx}
                  onClick={() => {
                    if (onTierChange) onTierChange(legIndex, t);
                    setShowTiers(false);
                  }}
                  className={`p-2.5 min-h-[44px] rounded-md cursor-pointer flex items-center justify-between border transition
                    ${isSelected
                      ? 'bg-teal-50 border-teal-300 font-bold text-teal-900'
                      : 'hover:bg-warm-inner border-warm-border text-warm-dark'}`}
                >
                  <div>
                    <span>{t.tier}</span>
                    {t.note && <div className="text-[9px] text-warm-muted font-normal">{t.note}</div>}
                  </div>
                  <span className="font-bold text-terracotta-600">₹{floatVal(t.total_cost).toLocaleString('en-IN')}</span>
                </div>
              );
            })}
          </div>
        )}

        {/* Quick Downgrade Button for Ground Transport */}
        {!isIntl && cheaperTier && !showTiers && (
          <button
            onClick={() => onTierChange && onTierChange(legIndex, cheaperTier)}
            className="mt-2 w-full text-[10px] py-1 px-2 font-bold rounded-md bg-amber-50 border border-amber-300 text-amber-900 hover:bg-amber-100 transition flex items-center justify-center gap-1"
          >
            <span>⬇ Switch to {cheaperTier.tier}</span> (₹{floatVal(cheaperTier.total_cost).toLocaleString('en-IN')})
          </button>
        )}

        {isFallback && leg.fallback_reason && (
          <div className="mt-2 text-[10px] text-amber-800 font-medium leading-tight">
            ⚡ {leg.fallback_reason}
          </div>
        )}
      </div>
    </div>
  );
}

function floatVal(v) {
  return parseFloat(v || 0);
}

export default function JourneyChain({ legs = [], onTierChange, onRouteSelect }) {
  if (!legs.length) return null;

  return (
    <div className="overflow-x-auto pb-3 -mx-1 px-1">
      {/* Scroll hint on mobile */}
      <div className="flex items-stretch gap-2 min-w-max">
        {legs.map((leg, i) => (
          <div key={i} className="flex items-center gap-2">
            <LegCard leg={leg} legIndex={i} onTierChange={onTierChange} onRouteSelect={onRouteSelect} />
            {i < legs.length - 1 && (
              <div className="flex flex-col items-center gap-0.5 self-center">
                <div className="w-8 h-0.5 bg-teal-600/40" />
                <div className="text-teal-700 text-sm font-bold">→</div>
                <div className="w-8 h-0.5 bg-teal-600/40" />
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Legend */}
      <div className="flex items-center gap-4 mt-4 text-xs font-medium text-warm-muted flex-wrap">
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
          Live Price Verified
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-stone-400" />
          Estimated / Tiered Price
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full ring-1 ring-amber-400 bg-amber-100" />
          Via Detour Hub
        </span>
      </div>
    </div>
  );
}
