/**
 * components/DayCard.jsx — Travel Poster Style Day Itinerary Card.
 *
 * Warm travel design aesthetic with hero destination photos, deep teal day badges,
 * terracotta price highlights, and a horizontal "place flow" rail instead of
 * a plain list — showing destination-photo nodes connected by arrow connectors.
 */

const TIME_ICONS = { morning: '🌅', afternoon: '☀️', evening: '🌇', night: '🌙' };

const CATEGORY_ICONS = {
  temple:   '🛕', food: '🍛', market: '🏪', museum: '🏛️',
  nature:   '🌿', adventure: '⛰️', history: '🏯', beach: '🏖️',
  shopping: '🛍️', sightseeing: '📸', lake: '🏞️', monument: '🏟️',
  garden: '🌺', waterfall: '💧', fort: '🏯', city: '🏙️',
};

const PLACE_TYPE_ICONS = {
  temple: '🛕', lake: '🏞️', mountain: '⛰️', beach: '🏖️', fort: '🏯',
  market: '🏪', museum: '🏛️', garden: '🌺', waterfall: '💧',
  city: '🏙️', monument: '🏟️', other: '📍',
};

const DEFAULT_POSTER = "https://images.unsplash.com/photo-1488646953014-85cb44e25828?auto=format&fit=crop&w=800&q=80";

// Category → Unsplash search term for activity thumbnail images
const CATEGORY_BG = {
  temple: 'https://images.unsplash.com/photo-1548013146-72479768bada?auto=format&fit=crop&w=300&q=60',
  food:   'https://images.unsplash.com/photo-1567620905732-2d1ec7ab7445?auto=format&fit=crop&w=300&q=60',
  market: 'https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=300&q=60',
  museum: 'https://images.unsplash.com/photo-1554907984-15263bfd63bd?auto=format&fit=crop&w=300&q=60',
  nature: 'https://images.unsplash.com/photo-1441974231531-c6227db76b6e?auto=format&fit=crop&w=300&q=60',
  adventure: 'https://images.unsplash.com/photo-1517825738774-7de9363ef735?auto=format&fit=crop&w=300&q=60',
  history: 'https://images.unsplash.com/photo-1564507592333-c60657eea523?auto=format&fit=crop&w=300&q=60',
  beach:  'https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=300&q=60',
  shopping: 'https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=300&q=60',
  sightseeing: 'https://images.unsplash.com/photo-1493976040374-85c8e12f0c0e?auto=format&fit=crop&w=300&q=60',
  lake:   'https://images.unsplash.com/photo-1439246854758-f686a415d9da?auto=format&fit=crop&w=300&q=60',
  waterfall: 'https://images.unsplash.com/photo-1546182990-dffeafbe841d?auto=format&fit=crop&w=300&q=60',
};

/** Single place node in the flow rail */
function PlaceNode({ act, index, isLast }) {
  const emoji = PLACE_TYPE_ICONS[act.place_type] || CATEGORY_ICONS[act.category] || '📍';
  const thumbUrl = act.image_url || CATEGORY_BG[act.category] || CATEGORY_BG.sightseeing;
  const isFree = act.estimated_cost_per_person === 0;
  const cost = isFree ? 'Free' : `₹${(act.estimated_cost_per_person || 0).toLocaleString('en-IN')}`;

  return (
    <div className="flex items-stretch gap-0 shrink-0">
      {/* Place Card */}
      <div
        id={`activity-${act.day || 0}-${index}`}
        className="w-44 rounded-2xl overflow-hidden border border-warm-border bg-warm-card
                   shadow-warm-sm hover:shadow-warm-md hover:scale-[1.03]
                   transition-all duration-200 cursor-default flex flex-col"
      >
        {/* Thumbnail */}
        <div className="relative h-24 w-full overflow-hidden bg-warm-inner">
          <img
            src={thumbUrl}
            alt={act.name}
            className="w-full h-full object-cover"
            onError={(e) => { e.target.src = DEFAULT_POSTER; }}
          />
          {/* Emoji badge */}
          <div className="absolute top-1.5 left-1.5 text-xl leading-none
                          rounded-full bg-warm-card/85 border border-warm-border
                          w-8 h-8 flex items-center justify-center shadow-warm-sm">
            {emoji}
          </div>
          {/* Time badge */}
          {act.time_of_day && (
            <div className="absolute top-1.5 right-1.5 text-[9px] font-bold
                            px-1.5 py-0.5 rounded-full bg-teal-700/90 text-white backdrop-blur-sm">
              {TIME_ICONS[act.time_of_day]} {act.time_of_day}
            </div>
          )}
        </div>

        {/* Content */}
        <div className="flex flex-col flex-1 p-2.5">
          <p className="text-xs font-bold text-warm-dark leading-tight line-clamp-2">{act.name}</p>
          {act.description && (
            <p className="text-[10px] text-warm-muted mt-1 leading-relaxed line-clamp-2">{act.description}</p>
          )}
          <div className="mt-auto pt-2 flex items-center justify-between">
            {act.duration_hours && (
              <span className="text-[10px] text-warm-muted font-medium">⏱ {act.duration_hours}h</span>
            )}
            <span className={`text-[10px] font-bold ml-auto
                              ${isFree ? 'text-teal-700' : 'text-terracotta-600'}`}>
              {cost}
            </span>
          </div>
        </div>
      </div>

      {/* Connector arrow */}
      {!isLast && (
        <div className="flex items-center self-center px-1 shrink-0">
          <svg width="28" height="20" viewBox="0 0 28 20" fill="none" className="text-teal-600/50">
            <path d="M2 10 H22" stroke="currentColor" strokeWidth="2" strokeDasharray="4 3"/>
            <polyline points="18,4 24,10 18,16" stroke="currentColor" strokeWidth="2" fill="none"
                      strokeLinejoin="round" strokeLinecap="round"/>
          </svg>
        </div>
      )}
    </div>
  );
}

export default function DayCard({ day, dayIndex, onRegenerateActivities, isLast = false }) {
  const { day: dayNum, date, location, places = [], notes, hero_image_url, is_return_day } = day;
  const posterImg = hero_image_url || DEFAULT_POSTER;

  return (
    <div className="relative mb-8">
      {/* Main Poster Card */}
      <div className="glass overflow-hidden card-hover animate-fade-in bg-warm-card border border-warm-border shadow-warm-md">
        {/* Poster Header with Hero Image */}
        <div className="relative h-36 sm:h-44 md:h-52 w-full overflow-hidden">
          <img
            src={posterImg}
            alt={location}
            className="w-full h-full object-cover transition-transform duration-500 hover:scale-105"
            onError={(e) => { e.target.src = DEFAULT_POSTER; }}
          />
          {/* Gradient overlay */}
          <div className="absolute inset-0 bg-gradient-to-t from-warm-card via-warm-card/60 to-transparent" />

          {/* Day badge + title — stacks vertically on mobile */}
          <div className="absolute bottom-3 left-4 right-4 flex flex-col sm:flex-row sm:items-end justify-between gap-2">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className={`px-3 py-0.5 rounded-full text-xs font-bold text-white shadow-warm-sm
                                  ${is_return_day ? 'bg-amber-600' : 'bg-teal-700'}`}>
                  {is_return_day ? '🔁 Return' : `Day ${dayNum}`}
                </span>
                <span className="text-xs font-semibold text-warm-dark backdrop-blur-md
                                 px-2.5 py-0.5 rounded-full bg-warm-card/80 border border-warm-border">
                  {date}
                </span>
              </div>
              <h3 className="text-xl sm:text-2xl font-heading font-bold text-warm-dark drop-shadow-sm">{location}</h3>
            </div>

            {/* Regenerate activities button */}
            {onRegenerateActivities && !is_return_day && (
              <button
                id={`regen-activities-day-${dayNum}`}
                onClick={() => onRegenerateActivities(dayNum)}
                className="self-start sm:self-auto text-xs px-3 py-1.5 min-h-[36px] rounded-full font-semibold
                           bg-warm-card/90 border border-warm-border text-warm-muted
                           hover:bg-teal-50 hover:text-teal-700 hover:border-teal-300
                           transition-all duration-150 backdrop-blur-sm shadow-warm-sm whitespace-nowrap"
              >
                🔄 Regenerate activities
              </button>
            )}
          </div>
        </div>

        {/* Notes */}
        <div className="px-5 pt-4">
          {notes && (
            <div className="mb-4 px-3.5 py-2.5 rounded-xl bg-teal-50 border border-teal-200
                            text-xs font-medium text-teal-800 flex items-center gap-2">
              <span>📌</span> <span>{notes}</span>
            </div>
          )}
        </div>

        {/* ── Place Flow Rail ─────────────────────────────────────────────────── */}
        {places.length === 0 ? (
          <div className="px-5 pb-5">
            <div className="text-warm-muted text-xs font-medium text-center py-6
                            glass-inner rounded-xl border border-warm-border">
              ✈️ {is_return_day ? 'Return transit day — safe travels!' : 'Travel & transit day — check in to accommodation on arrival.'}
            </div>
          </div>
        ) : (
          <div className="px-5 pb-5">
            {/* Scroll hint */}
            <div className="flex items-center justify-between mb-2.5">
              <span className="text-[11px] font-semibold text-warm-muted uppercase tracking-wide">
                📍 Today's Places
              </span>
              {places.length > 2 && (
                <span className="text-[10px] text-warm-muted italic">← scroll →</span>
              )}
            </div>

            {/* Horizontal scrollable flow */}
            <div className="overflow-x-auto pb-2" style={{ scrollbarWidth: 'thin' }}>
              <div className="flex items-stretch gap-0 w-max">
                {places.map((act, i) => (
                  <PlaceNode
                    key={i}
                    act={act}
                    index={i}
                    isLast={i === places.length - 1}
                  />
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* SVG Connector Line between days */}
      {!isLast && (
        <div className="flex justify-center my-2 h-10 w-full overflow-hidden pointer-events-none">
          <svg className="h-full w-24 text-teal-600/40" viewBox="0 0 100 40" fill="none">
            <path
              d="M 50 0 C 80 15, 20 25, 50 40"
              stroke="currentColor" strokeWidth="2.5" strokeDasharray="4 4" fill="none"
            />
            <circle cx="50" cy="38" r="3" fill="currentColor" />
          </svg>
        </div>
      )}
    </div>
  );
}
