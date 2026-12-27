/**
 * components/HotelCard.jsx — Warm Travel Hotel Card.
 */

const STAR_COLORS = { 5: 'text-amber-500', 4: 'text-amber-500', 3: 'text-amber-400', 2: 'text-stone-400', 1: 'text-stone-300' };

function Stars({ count }) {
  return (
    <span className={STAR_COLORS[count] || 'text-amber-400'}>
      {'★'.repeat(count)}{'☆'.repeat(Math.max(0, 5 - count))}
    </span>
  );
}


function HotelAvatar({ name }) {
  const initial = (name || '?').trim()[0].toUpperCase();
  // Deterministic color from first letter position
  const colors = [
    'from-terracotta-500 to-amber-500',
    'from-teal-600 to-teal-400',
    'from-amber-600 to-yellow-400',
    'from-rose-500 to-terracotta-400',
    'from-teal-700 to-teal-500',
  ];
  const color = colors[initial.charCodeAt(0) % colors.length];
  return (
    <div
      className={`shrink-0 w-10 h-10 rounded-full bg-gradient-to-br ${color}
                  flex items-center justify-center
                  text-white font-heading font-bold text-base shadow-warm-sm
                  border-2 border-white/30`}
      aria-hidden="true"
    >
      {initial}
    </div>
  );
}

export default function HotelCard({ hotel, selected = false }) {
  if (!hotel) return null;
  const { name, stars, price_per_night, total_cost, rating, amenities = [] } = hotel;

  return (
    <div className={`glass p-5 card-hover border-2 transition-all duration-200 bg-warm-card
                     ${selected ? 'border-terracotta-500 shadow-warm-md ring-1 ring-terracotta-500/30' : 'border-warm-border'}`}>
      {selected && (
        <div className="flex items-center gap-1.5 mb-2.5 text-xs font-bold text-terracotta-600 uppercase tracking-wider">
          <span>⭐</span> Recommended Choice
        </div>
      )}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 sm:gap-4">
        <div className="flex items-start gap-3 flex-1 min-w-0">
          {/* Avatar */}
          <HotelAvatar name={name} />
          <div className="flex-1 min-w-0">
            <h4 className="font-heading font-bold text-warm-dark text-base">{name}</h4>

          <div className="flex items-center gap-2 mt-1">
            <Stars count={stars || 3} />
            {rating && (
              <span className="text-xs text-warm-muted">
                <span className="text-teal-700 font-bold">{rating}</span>/5
              </span>
            )}
          </div>
          <div className="flex flex-wrap gap-1.5 mt-3">
            {(amenities || []).slice(0, 4).map((a, i) => (
              <span key={i} className="text-[10px] px-2 py-0.5 rounded-full font-medium
                                       bg-warm-inner border border-warm-border text-warm-muted">
                {a}
              </span>
            ))}
          </div>
          </div>{/* flex-1 min-w-0 */}
        </div>{/* avatar + info row */}
        <div className="text-left sm:text-right shrink-0 border-t sm:border-t-0 pt-2 sm:pt-0 border-warm-border/60 flex sm:flex-col justify-between items-baseline sm:items-end">
          <div>
            <span className="text-xl font-bold text-terracotta-600">
              ₹{(price_per_night || 0).toLocaleString('en-IN')}
            </span>
            <span className="text-[11px] text-warm-muted font-medium ml-1 sm:ml-0 sm:block">/ night</span>
          </div>
          {total_cost && (
            <div className="text-xs text-warm-muted font-semibold">
              Total: ₹{total_cost.toLocaleString('en-IN')}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
