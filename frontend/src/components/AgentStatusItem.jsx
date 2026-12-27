/**
 * components/AgentStatusItem.jsx — Single agent status row.
 *
 * Soft elevated card with soft pill status badges per agent state.
 */

const STATUS_CONFIG = {
  starting:  { icon: '⏳', label: 'Starting',        cls: 'status-badge starting',  pulse: false },
  fetching:  { icon: '🔍', label: 'Fetching live…',  cls: 'status-badge fetching',  pulse: true  },
  fallback:  { icon: '⚡', label: 'Using mock data', cls: 'status-badge fallback',  pulse: false },
  no_route:  { icon: '🚫', label: 'No direct route', cls: 'status-badge no_route',  pulse: false },
  complete:  { icon: '✅', label: 'Complete',         cls: 'status-badge complete',  pulse: false },
  error:     { icon: '❌', label: 'Error',            cls: 'status-badge error',     pulse: false },
};

export default function AgentStatusItem({ message }) {
  const { agent, status, summary } = message;
  const cfg = STATUS_CONFIG[status] || STATUS_CONFIG.starting;

  const cardBg = status === 'fallback'  ? 'bg-amber-50/50 border-amber-200'
               : status === 'no_route'  ? 'bg-rose-50/50 border-rose-200'
               : status === 'fetching'  ? 'bg-teal-50/50 border-teal-200'
               : status === 'complete'  ? 'bg-emerald-50/30 border-warm-border'
               : 'bg-warm-card border-warm-border';

  return (
    <div className={`flex items-start gap-4 p-4 rounded-xl border shadow-warm-sm
                     transition-all duration-300 animate-fade-in ${cardBg}`}>
      {/* Status Icon */}
      <div className={`relative shrink-0 mt-0.5 ${cfg.pulse ? 'animate-pulse-slow' : ''}`}>
        <span className="text-lg">{cfg.icon}</span>
        {cfg.pulse && (
          <span className="absolute -inset-1 rounded-full bg-teal-400/20 animate-ping" />
        )}
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap mb-1">
          <span className="font-bold text-warm-dark text-sm">{agent}</span>
          <span className={cfg.cls}>{cfg.label}</span>
        </div>
        <p className="text-warm-muted text-xs leading-relaxed">{summary}</p>
      </div>
    </div>
  );
}
