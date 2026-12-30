import { AlertTriangle, ShieldX, Info, X } from 'lucide-react';
import { formatTimeOnly } from './formatters';
import type { VerdictStatus } from './types';

export interface LiveAlertBannerProps {
  signal: string;
  message: string;
  severity?: 'info' | 'warning' | 'critical';
  verdict?: VerdictStatus;
  timestamp?: string;
  tone?: 'light' | 'dark';
  onDismiss?: () => void;
  actionLabel?: string;
  onAction?: () => void;
}

export type WarningBannerProps = LiveAlertBannerProps;

export function LiveAlertBanner({
  signal,
  message,
  severity,
  verdict,
  timestamp,
  tone = 'light',
  onDismiss,
  actionLabel,
  onAction,
}: LiveAlertBannerProps) {
  const isDark = tone === 'dark';
  const resolvedSeverity: 'info' | 'warning' | 'critical' =
    severity ?? (verdict === 'REJECT' ? 'critical' : verdict === 'REVIEW' ? 'warning' : 'info');

  const Icon =
    resolvedSeverity === 'critical' ? ShieldX : resolvedSeverity === 'warning' ? AlertTriangle : Info;

  const containerStyle =
    resolvedSeverity === 'critical'
      ? isDark
        ? 'bg-[#2a0e0e]/95 border-[#dc2626]/50 text-[#fecaca]'
        : 'bg-[#fef2f2] border-[#fecaca] text-[#991b1b]'
      : resolvedSeverity === 'warning'
        ? isDark
          ? 'bg-[#2c1c07]/95 border-[#d97706]/50 text-[#fde68a]'
          : 'bg-[#fffbeb] border-[#fde68a] text-[#92400e]'
        : isDark
          ? 'bg-[#082213]/95 border-[#16a34a]/50 text-[#bbf7d0]'
          : 'bg-[#ecfdf3] border-[#bbf7d0] text-[#166534]';

  const labelText =
    resolvedSeverity === 'critical'
      ? 'Reject alert'
      : resolvedSeverity === 'warning'
        ? 'Review alert'
        : 'Signal notice';

  return (
    <div
      className={`rounded-lg border px-4 py-3 flex items-start justify-between gap-3 backdrop-blur-md transition-opacity ${containerStyle}`}
      role="alert"
      aria-live="assertive"
    >
      <div className="flex items-start gap-3 min-w-0">
        <Icon className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs font-semibold">
            <span>{labelText}</span>
            <span aria-hidden="true" className="opacity-50">·</span>
            <span>{signal}</span>
            {timestamp && (
              <>
                <span aria-hidden="true" className="opacity-50">·</span>
                <span className="font-mono font-normal opacity-80 tabular-nums">
                  {formatTimeOnly(timestamp)}
                </span>
              </>
            )}
          </div>
          <p className="text-sm font-medium mt-0.5 leading-snug">{message}</p>
          {actionLabel && onAction && (
            <button
              type="button"
              onClick={onAction}
              className="mt-2 inline-flex items-center text-xs font-semibold underline underline-offset-4 hover:opacity-80 transition-opacity cursor-pointer"
            >
              {actionLabel}
            </button>
          )}
        </div>
      </div>

      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="p-1 rounded-md opacity-70 hover:opacity-100 transition-opacity cursor-pointer shrink-0"
          aria-label="Dismiss alert"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

/** Alias tailored for message-check and non-call warning screens. */
export const WarningBanner = LiveAlertBanner;
