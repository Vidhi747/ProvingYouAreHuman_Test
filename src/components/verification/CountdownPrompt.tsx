import { RotateCcw, CheckCircle2, Clock, XCircle } from 'lucide-react';
import { VerdictBadge } from '../ui/VerdictBadge';
import type { VerdictStatus } from '../../types/verdict';

interface CountdownPromptProps {
  prompt: string;
  instruction: string;
  secondsLeft: number;
  totalSeconds: number;
  state: 'ready' | 'running' | 'checking' | 'passed' | 'expired' | 'failed';
  resultStatus?: VerdictStatus;
  resultMessage?: string;
  startDisabled?: boolean;
  startLabel?: string;
  startHint?: string;
  completeLabel?: string;
  onStart: () => void;
  onComplete: () => void;
  onRetry: () => void;
}

export function CountdownPrompt({
  prompt,
  instruction,
  secondsLeft,
  totalSeconds,
  state,
  resultStatus,
  resultMessage,
  startDisabled = false,
  startLabel = 'START COUNTDOWN',
  startHint,
  completeLabel = 'I COMPLETED THE PROMPT',
  onStart,
  onComplete,
  onRetry,
}: CountdownPromptProps) {
  const ratio = totalSeconds > 0 ? Math.max(0, Math.min(1, secondsLeft / totalSeconds)) : 0;
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - ratio);

  const ringColor =
    state === 'passed'
      ? '#16a34a'
      : state === 'expired' || state === 'failed'
        ? '#dc2626'
        : secondsLeft <= 3 && state === 'running'
          ? '#d97706'
          : '#6f6d4c';

  return (
    <div className="border border-[#d9d5c8] bg-[#f8f7f2] p-6 sm:p-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-6">
        <div className="space-y-2 max-w-xl">
          <p className="font-mono text-[10.5px] tracking-[0.06em] uppercase text-[#5a5850]">
            {state === 'running'
              ? 'Challenge in progress'
              : state === 'checking'
                ? 'Checking response'
                : state === 'passed'
                  ? 'Challenge completed'
                  : state === 'expired'
                    ? 'Challenge expired'
                    : state === 'failed'
                      ? 'Verification rejected'
                      : 'Randomized prompt'}
          </p>
          <h2 className="font-display text-2xl sm:text-3xl font-medium tracking-[-0.03em] text-[#151513] leading-tight text-balance">
            {prompt}
          </h2>
          <p className="text-sm sm:text-base text-[#4f4d46] leading-relaxed">{instruction}</p>
        </div>

        {/* Crisp countdown ring */}
        <div className="relative h-28 w-28 shrink-0 flex items-center justify-center self-center sm:self-auto bg-white border border-[#d9d5c8]">
          <svg className="h-24 w-24 -rotate-90" viewBox="0 0 104 104" aria-hidden="true">
            <circle cx="52" cy="52" r={radius} fill="none" stroke="#e4e0d4" strokeWidth="6" />
            <circle
              cx="52"
              cy="52"
              r={radius}
              fill="none"
              stroke={ringColor}
              strokeWidth="6"
              strokeLinecap="butt"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              className="transition-all duration-500 ease-out"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="font-mono text-2xl font-semibold tracking-tight text-[#151513] tabular-nums">
              {secondsLeft}
            </span>
            <span className="font-mono text-[9px] tracking-wide uppercase text-[#5a5850]">
              sec
            </span>
          </div>
        </div>
      </div>

      {(state === 'passed' || state === 'expired' || state === 'failed') && (
        <div
          className={`border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
            state === 'passed'
              ? 'border-[#bbf7d0] bg-[#ecfdf3]'
              : state === 'expired'
                ? 'border-[#fde68a] bg-[#fffbeb]'
                : 'border-[#fecaca] bg-[#fef2f2]'
          }`}
        >
          <div className="flex items-start gap-3">
            {state === 'passed' ? (
              <CheckCircle2 className="h-5 w-5 text-[#15803d] shrink-0 mt-0.5" />
            ) : state === 'expired' ? (
              <Clock className="h-5 w-5 text-[#b45309] shrink-0 mt-0.5" />
            ) : (
              <XCircle className="h-5 w-5 text-[#b91c1c] shrink-0 mt-0.5" />
            )}
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                {resultStatus && <VerdictBadge status={resultStatus} size="sm" />}
                <span className="text-sm font-semibold text-[#151513]">
                  {resultMessage ??
                    (state === 'passed'
                      ? 'Liveness response verified.'
                      : 'Timer ran out before verification completed.')}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 pt-4 border-t border-[#d9d5c8]">
        {state === 'ready' && (
          <>
            <button
              type="button"
              disabled={startDisabled}
              onClick={onStart}
              className={`inline-flex items-center justify-center rounded-full px-6 py-2.5 font-mono text-[11px] font-semibold tracking-[0.06em] transition-colors whitespace-nowrap shrink-0 ${
                startDisabled
                  ? 'bg-[#e4e0d4] text-[#5a5850] cursor-not-allowed'
                  : 'bg-[#151513] hover:bg-[#6f6d4c] text-[#f8f7f2] cursor-pointer'
              }`}
            >
              {startLabel}
            </button>
            {startHint && (
              <span className="font-mono text-[11px] font-medium text-[#b91c1c]">
                {startHint}
              </span>
            )}
          </>
        )}

        {state === 'running' && (
          <button
            type="button"
            onClick={onComplete}
            className="inline-flex items-center justify-center rounded-full bg-[#16a34a] px-6 py-2.5 font-mono text-[11px] font-semibold tracking-[0.06em] text-white hover:bg-[#15803d] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            {completeLabel}
          </button>
        )}

        {state === 'checking' && (
          <button
            type="button"
            disabled
            className="inline-flex items-center justify-center bg-[#e4e0d4] px-5 py-2.5 font-mono text-[11px] font-semibold tracking-[0.06em] text-[#5a5850] whitespace-nowrap shrink-0 cursor-not-allowed"
          >
            VERIFYING RESPONSE...
          </button>
        )}

        {(state === 'expired' || state === 'failed' || state === 'passed') && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center justify-center gap-2 border border-[#151513] bg-white px-4 py-2.5 font-mono text-[11px] font-semibold tracking-[0.05em] text-[#151513] hover:bg-[#f3f1ea] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>NEW CHALLENGE</span>
          </button>
        )}
      </div>
    </div>
  );
}
