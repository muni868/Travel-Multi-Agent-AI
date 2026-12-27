/**
 * components/BudgetBreakdown.jsx — Cost Summary Card.
 *
 * When budget_was_specified is false: hides the progress bar and shows a
 * "You could save ₹X" savings callout instead of over/under warnings.
 * When budget was specified: shows full progress bar and over/under status.
 */

function Bar({ label, amount, total, color }) {
  const pct = total > 0 ? Math.min(100, (amount / total) * 100) : 0;
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-warm-muted font-medium">{label}</span>
        <span className="font-semibold text-warm-dark">₹{amount.toLocaleString('en-IN')}</span>
      </div>
      <div className="h-2 bg-warm-inner rounded-full overflow-hidden border border-warm-border">
        <div className={`h-full rounded-full ${color} transition-all duration-700`}
             style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function BudgetBreakdown({ budget }) {
  if (!budget) return null;

  const {
    transport_cost  = 0,
    hotel_cost      = 0,
    activity_cost   = 0,
    total_cost      = 0,
    budget_total    = 0,
    shortfall       = 0,
    budget_was_specified = true,
    potential_savings    = 0,
  } = budget;

  const isOver = shortfall > 0;
  const pct = budget_total > 0 ? Math.min(100, (total_cost / budget_total) * 100) : 0;
  const noBudget = !budget_was_specified;

  return (
    <div className="glass p-6 bg-warm-card border border-warm-border shadow-warm-md">
      <h3 className="font-heading font-bold text-xl text-warm-dark mb-5 flex items-center gap-2">
        💰 Budget Summary
      </h3>

      {/* Total cost display */}
      <div className="mb-6">
        <div className="flex justify-between items-baseline text-sm mb-2">
          <span className="text-warm-muted font-medium">Total Estimated Cost</span>
          <span className="font-bold text-xl text-teal-700">
            ₹{total_cost.toLocaleString('en-IN')}
          </span>
        </div>

        {/* Budget progress bar — only shown when budget was stated */}
        {!noBudget && (
          <>
            <div className="h-3 bg-warm-inner rounded-full overflow-hidden border border-warm-border">
              <div className={`h-full rounded-full transition-all duration-700
                              ${isOver ? 'bg-rose-500' : 'bg-gradient-to-r from-teal-600 to-terracotta-500'}`}
                   style={{ width: `${pct}%` }} />
            </div>
            <div className="flex justify-between text-xs mt-1.5 text-warm-muted font-medium">
              <span>₹0</span>
              <span>Budget: ₹{budget_total.toLocaleString('en-IN')}</span>
            </div>
          </>
        )}

        {/* No-budget label */}
        {noBudget && (
          <div className="text-xs text-warm-muted font-medium mt-1">
            No budget specified — showing mid-tier plan costs
          </div>
        )}
      </div>

      {/* Per-category bars */}
      <div className="space-y-4">
        <Bar label="🚂 Transport"    amount={transport_cost}  total={total_cost} color="bg-teal-600" />
        <Bar label="🏨 Hotel"        amount={hotel_cost}      total={total_cost} color="bg-terracotta-500" />
        <Bar label="🎭 Activities"   amount={activity_cost}   total={total_cost} color="bg-amber-500" />
      </div>

      {/* ── Status callout ── */}
      {noBudget && potential_savings > 0 && (
        <div className="mt-5 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200
                        text-amber-800 text-xs font-medium flex items-start gap-2">
          <span className="shrink-0 text-base">💡</span>
          <span>
            You could save <strong>₹{potential_savings.toLocaleString('en-IN')}</strong> by
            switching to economy transport and budget accommodation tiers.
            Use the tier selectors on each journey leg to explore savings.
          </span>
        </div>
      )}

      {!noBudget && isOver && (
        <div className="mt-5 px-4 py-3 rounded-xl bg-rose-50 border border-rose-200
                        text-rose-700 text-xs font-medium flex items-start gap-2">
          <span className="shrink-0">⚠️</span>
          <span>
            Plan exceeds budget by <strong>₹{shortfall.toLocaleString('en-IN')}</strong>.
            Consider a cheaper transport class or accommodation tier.
          </span>
        </div>
      )}

      {!noBudget && !isOver && (
        <div className="mt-5 px-4 py-3 rounded-xl bg-teal-50 border border-teal-200
                        text-teal-800 text-xs font-medium flex items-center gap-2">
          <span>✅</span>
          <span>
            Within budget! Saving <strong>₹{(budget_total - total_cost).toLocaleString('en-IN')}</strong>.
          </span>
        </div>
      )}
    </div>
  );
}
