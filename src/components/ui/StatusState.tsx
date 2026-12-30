import { Loader2, Clock, CheckCircle2, AlertCircle, RotateCcw } from 'lucide-react';

export type ProgressPhase = 'waiting' | 'checking' | 'completed' | 'failed' | 'timeout';

interface StatusStateProps {
  phase: ProgressPhase;
  title: string;
  description: string;
  tone?: 'light' | 'dark';
  progressPercent?: number;
  onRetry?: () => void;
  retryLabel?: string;
}

export function StatusState({
  phase,
  title,
  description,
  tone = 'light',
  progressPercent,
  onRetry,
  retryLabel = 'Try again',
}: StatusStateProps) {
  const isDark = tone === 'dark';

  const icon =
    phase === 'checking' ? (
      <Loader2 className={`h-5 w-5 animate-spin ${isDark ? 'text-white' : 'text-[#141210]'}`} />
    ) : phase === 'waiting' ? (
      <Clock className={`h-5 w-5 ${isDark ? 'text-amber-400' : 'text-[#b45309]'}`} />
    ) : phase === 'completed' ? (
      <CheckCircle2 className={`h-5 w-5 ${isDark ? 'text-[#4ade80]' : 'text-[#15803d]'}`} />
    ) : phase === 'timeout' ? (
      <Clock className={`h-5 w-5 ${isDark ? 'text-amber-400' : 'text-[#b45309]'}`} />
    ) : (
      <AlertCircle className={`h-5 w-5 ${isDark ? 'text-[#f87171]' : 'text-[#b91c1c]'}`} />
    );

  return (
    <div
      className={`rounded-xl border p-6 ${
        isDark
          ? 'border-white/15 bg-white/[0.04] text-white'
          : 'border-[#e6e2dc] bg-[#faf9f7] text-[#141210]'
      }`}
      role={phase === 'failed' || phase === 'timeout' ? 'alert' : 'status'}
      aria-live="polite"
    >
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className="mt-0.5 shrink-0">{icon}</div>
          <div className="space-y-1">
            <p className="font-display text-base font-semibold tracking-tight">{title}</p>
            <p className={`text-sm leading-relaxed ${isDark ? 'text-white/70' : 'text-[#5c5752]'}`}>
              {description}
            </p>
          </div>
        </div>
        {onRetry && (phase === 'failed' || phase === 'timeout') && (
          <button
            type="button"
            onClick={onRetry}
            className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium whitespace-nowrap shrink-0 transition-colors cursor-pointer ${
              isDark
                ? 'bg-white text-[#141210] hover:bg-white/90'
                : 'bg-[#141210] text-white hover:bg-[#2a2521]'
            }`}
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            <span>{retryLabel}</span>
          </button>
        )}
      </div>

      {typeof progressPercent === 'number' && (
        <div className="mt-4">
          <div className={`flex items-center justify-between text-xs mb-1.5 tabular-nums ${isDark ? 'text-white/60' : 'text-[#5c5752]'}`}>
            <span>Progress</span>
            <span>{Math.min(100, Math.max(0, Math.round(progressPercent)))}%</span>
          </div>
          <div className={`h-1.5 w-full rounded-full overflow-hidden ${isDark ? 'bg-white/10' : 'bg-[#e6e2dc]'}`}>
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                phase === 'failed'
                  ? 'bg-[#dc2626]'
                  : phase === 'timeout'
                    ? 'bg-[#d97706]'
                    : phase === 'completed'
                      ? 'bg-[#16a34a]'
                      : isDark
                        ? 'bg-white'
                        : 'bg-[#141210]'
              }`}
              style={{ width: `${Math.min(100, Math.max(0, progressPercent))}%` }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
