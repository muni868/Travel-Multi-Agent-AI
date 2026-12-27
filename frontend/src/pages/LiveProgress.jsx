/**
 * pages/LiveProgress.jsx — Real-time agent status page.
 *
 * Warm travel aesthetic with terracotta progress indicators, real-time agent status stream,
 * and user-friendly 75s timeout error handling.
 */

import { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { openTripSocket, tripsAPI } from '../api/client';
import AgentStatusItem from '../components/AgentStatusItem';

const STATUS_ICONS = {
  starting: '⏳',
  fetching: '🔍',
  fallback: '⚡',
  no_route: '🚫',
  complete: '✅',
  error:    '❌',
  needs_confirmation: '⚠️',
};

const STATUS_ORDER = [
  'Parser', 'FeasibilityCheck', 'Route Planner', 'Train Agent', 'Bus Agent', 'Flight Agent',
  'International Flight Agent', 'Last-Mile Agent',
  'Transport Comparison', 'Hotel Agent', 'Local Experience',
  'Budget Optimizer', 'Itinerary Compiler', 'Orchestrator',
];

export default function LiveProgress() {
  const { tripId }              = useParams();
  const navigate                = useNavigate();
  const [messages, setMessages] = useState([]);
  const [done, setDone]         = useState(false);
  const [pipelineError, setPipelineError] = useState('');
  const [elapsed, setElapsed]   = useState(0);

  const [needsConfirmation, setNeedsConfirmation] = useState(false);
  const [confirmationData, setConfirmationData]   = useState(null);
  const [submittingResume, setSubmittingResume]   = useState(false);

  const wsRef                 = useRef(null);
  const timerRef              = useRef(null);
  const startRef              = useRef(Date.now());

  const agentMap = messages.reduce((acc, msg) => {
    acc[msg.agent] = msg;
    return acc;
  }, {});

  // Fetch initial trip state on load (in case user reloaded on confirmation screen)
  useEffect(() => {
    tripsAPI.get(tripId).then((res) => {
      if (res.data?.status === 'needs_confirmation') {
        setNeedsConfirmation(true);
        const parsed = res.data.parsed_json || {};
        setConfirmationData({
          feasibility: parsed.feasibility || {},
          parsed: parsed,
        });
      }
    }).catch(() => {});
  }, [tripId]);

  useEffect(() => {
    timerRef.current = setInterval(() => {
      // Pause elapsed timer while waiting for user confirmation
      if (needsConfirmation) return;

      const sec = Math.floor((Date.now() - startRef.current) / 1000);
      setElapsed(sec);
      // Client-side 75s fallback guard
      if (sec >= 75 && !done && !pipelineError && !needsConfirmation) {
        setPipelineError('This is taking longer than expected — please try again.');
      }
    }, 1000);

    wsRef.current = openTripSocket(
      tripId,
      (msg) => {
        setMessages((prev) => [...prev, msg]);

        if (msg.status === 'needs_confirmation') {
          setNeedsConfirmation(true);
          setConfirmationData(msg.data || {});
        }

        if (msg.status === 'error') {
          setPipelineError(msg.summary || 'This is taking longer than expected — please try again.');
        }

        if (msg.agent === 'Orchestrator' && msg.status === 'complete') {
          setDone(true);
          setTimeout(() => navigate(`/result/${tripId}`), 1200);
        }
      },
      () => {}
    );

    return () => {
      clearInterval(timerRef.current);
      wsRef.current?.close();
    };
  }, [tripId, navigate, done, pipelineError, needsConfirmation]);

  const handleProceedWithFlight = async () => {
    setSubmittingResume(true);
    setPipelineError('');
    try {
      await tripsAPI.confirmFeasibility(tripId, 'flight');
      setNeedsConfirmation(false);
      setSubmittingResume(false);
      startRef.current = Date.now(); // reset timer for resumed pipeline
    } catch (err) {
      setPipelineError(err.response?.data?.detail || 'Failed to confirm transport adjustment.');
      setSubmittingResume(false);
    }
  };

  const handleChangeRequest = () => {
    const origReq = confirmationData?.parsed?.request_text || confirmationData?.parsed?._original_request || '';
    const origPref = confirmationData?.feasibility?.selected_mode || 'train';
    navigate('/plan', {
      state: {
        request_text: origReq,
        transport_preference: origPref,
      },
    });
  };

  const orderedAgents = STATUS_ORDER
    .map((name) => agentMap[name])
    .filter(Boolean);

  const extraAgents = Object.values(agentMap)
    .filter((m) => !STATUS_ORDER.includes(m.agent));

  const displayAgents = [...orderedAgents, ...extraAgents];

  const activeAgent = displayAgents.findLast?.(
    (m) => ['starting', 'fetching'].includes(m.status)
  ) || null;

  const reasonText = confirmationData?.feasibility?.reason ||
    "Selected transport mode is not available for this route. We can plan this trip using Flight instead.";

  return (
    <div className="min-h-screen flex flex-col items-center py-8 sm:py-12 px-4 bg-topo-pattern relative">
      <div className="w-full max-w-2xl animate-fade-in relative z-10">
        {/* Header */}
        <div className="text-center mb-6 sm:mb-10">
          <div className={`inline-flex items-center justify-center w-12 h-12 sm:w-16 sm:h-16 rounded-2xl mb-3 sm:mb-4
                          shadow-warm-md text-white text-2xl sm:text-3xl
                          ${pipelineError
                            ? 'bg-rose-600'
                            : needsConfirmation
                              ? 'bg-amber-500'
                              : done
                                ? 'bg-gradient-to-br from-terracotta-500 to-teal-600'
                                : 'bg-gradient-to-br from-terracotta-500 to-teal-600'}`}>
            {pipelineError ? '⚠️' : needsConfirmation ? '⚠️' : done ? <span className="animate-bounce">🎉</span> : (
              <svg className="animate-spin w-8 h-8 text-white" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3"/>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"/>
              </svg>
            )}
          </div>
          <h1 className="text-2xl sm:text-3xl font-heading font-bold text-warm-dark mb-1">
            {pipelineError
              ? 'Pipeline Error'
              : needsConfirmation
                ? 'Transport Mode Adjustment Needed'
                : done
                  ? 'Itinerary Ready!'
                  : 'AI Agents Working…'}
          </h1>
          <p className="text-warm-muted text-sm font-medium">
            {pipelineError
              ? pipelineError
              : needsConfirmation
                ? 'Please confirm how you would like to proceed.'
                : done
                  ? 'Redirecting to your itinerary…'
                  : `${activeAgent ? `${activeAgent.agent}: ${activeAgent.summary}` : 'Initialising pipeline…'}`}
          </p>
          {!needsConfirmation && (
            <div className="text-xs text-warm-muted mt-1.5 font-mono">{elapsed}s elapsed</div>
          )}
        </div>

        {/* Infeasible Transport Confirmation Banner */}
        {needsConfirmation && (
          <div className="mb-8 p-6 sm:p-8 rounded-3xl bg-warm-card border-2 border-amber-300 shadow-warm-lg animate-slide-up text-warm-dark">
            <div className="flex items-start gap-4 mb-4">
              <div className="w-12 h-12 rounded-2xl bg-amber-100 border border-amber-300 flex items-center justify-center text-2xl shrink-0">
                {confirmationData?.feasibility?.selected_mode === 'bus' ? '🚌' : '🚂'}
              </div>
              <div>
                <h3 className="text-lg font-heading font-bold text-warm-dark mb-1">
                  {confirmationData?.feasibility?.selected_mode === 'bus' ? 'Bus' : 'Train'} Travel Not Available
                </h3>
                <p className="text-xs sm:text-sm text-warm-muted leading-relaxed">
                  {reasonText}
                </p>
              </div>
            </div>

            <div className="mt-6 pt-5 border-t border-warm-border flex flex-col sm:flex-row items-stretch sm:items-center justify-end gap-3">
              <button
                onClick={handleChangeRequest}
                disabled={submittingResume}
                className="btn-secondary text-xs py-3 px-5 min-h-[44px] justify-center"
              >
                ✏️ Change my request
              </button>
              <button
                onClick={handleProceedWithFlight}
                disabled={submittingResume}
                className="btn-primary text-xs py-3 px-6 min-h-[44px] justify-center bg-gradient-to-r from-terracotta-600 to-teal-700 hover:from-terracotta-700 hover:to-teal-800 text-white font-bold shadow-warm-md"
              >
                {submittingResume ? '⏳ Proceeding with Flight…' : 'Proceed with Flight ✈️'}
              </button>
            </div>
          </div>
        )}

        {/* Pipeline Error Banner & Retry CTA */}
        {pipelineError && (
          <div className="mb-8 p-5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-medium shadow-warm-md text-center">
            <p className="mb-4">{pipelineError}</p>
            <button onClick={() => navigate('/plan')} className="btn-primary py-2.5 px-6 text-xs min-h-[44px]">
              🔄 Try Again
            </button>
          </div>
        )}

        {/* Progress bar */}
        {!done && !pipelineError && (
          <div className="w-full bg-warm-inner rounded-full h-2 mb-8 overflow-hidden border border-warm-border">
            <div
              className="h-full bg-gradient-to-r from-terracotta-500 to-teal-600 rounded-full
                         transition-all duration-500"
              style={{ width: `${Math.min(100, (displayAgents.length / STATUS_ORDER.length) * 100)}%` }}
            />
          </div>
        )}

        {/* Agent status list */}
        <div className="space-y-3">
          {displayAgents.length === 0 && !pipelineError && (
            <div className="glass p-6 text-center text-warm-muted text-sm bg-warm-card">
              <div className="animate-pulse">Connecting to pipeline…</div>
            </div>
          )}
          {displayAgents.map((msg, i) => (
            <AgentStatusItem key={`${msg.agent}-${i}`} message={msg} />
          ))}
        </div>

        {/* Full message log */}
        {messages.length > 3 && (
          <details className="mt-6">
            <summary className="text-xs font-semibold text-warm-muted cursor-pointer hover:text-warm-dark transition">
              View full event log ({messages.length} events)
            </summary>
            <div className="mt-3 max-h-48 overflow-y-auto space-y-1.5 text-xs text-warm-muted
                            bg-warm-card rounded-xl p-4 border border-warm-border shadow-warm-sm font-mono">
              {messages.map((m, i) => (
                <div key={i} className="flex items-start gap-2">
                  <span className="shrink-0">{STATUS_ICONS[m.status] || '•'}</span>
                  <span className="text-warm-dark font-bold w-24 sm:w-36 shrink-0 truncate">{m.agent}</span>
                  <span className="text-warm-muted">{m.summary}</span>
                </div>
              ))}
            </div>
          </details>
        )}

        {/* Manual navigate fallback */}
        {elapsed > 10 && !done && !pipelineError && (
          <div className="text-center mt-4 sm:mt-6">
            <button id="check-result"
              onClick={() => navigate(`/result/${tripId}`)}
              className="btn-secondary text-xs min-h-[44px] px-5">
              Check results anyway →
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
