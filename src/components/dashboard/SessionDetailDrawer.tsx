import { Link } from 'react-router-dom';
import { X, ArrowUpRight, Shield, Copy, Check } from 'lucide-react';
import { useState } from 'react';
import { VerdictBadge } from '../ui/VerdictBadge';
import { formatDateTime, formatDuration, truncateMiddle } from '../../utils/formatters';
import { DEMO_SCENARIOS, LIFECYCLE_LABELS, METHOD_LABELS, RISK_LABELS } from '../../utils/status';
import type { VerificationSessionRecord } from '../../types/session';

interface SessionDetailDrawerProps {
  session: VerificationSessionRecord | null;
  onClose: () => void;
}

export function SessionDetailDrawer({ session, onClose }: SessionDetailDrawerProps) {
  const [copied, setCopied] = useState(false);

  if (!session) return null;

  const handleCopyToken = async () => {
    try {
      await navigator.clipboard.writeText(session.signedToken);
    } catch {
      // Clipboard may be blocked in sandboxed preview
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Session details">
      <div className="fixed inset-0 bg-black/40 backdrop-blur-[2px]" onClick={onClose} aria-hidden="true" />
      <aside className="relative z-10 w-full max-w-md bg-white h-full border-l border-[#e6e2dc] flex flex-col overflow-y-auto">
        <div className="sticky top-0 bg-white border-b border-[#e6e2dc] px-6 py-4 flex items-center justify-between gap-4">
          <div className="min-w-0">
            <p className="text-xs text-[#5c5752]">Session details</p>
            <h2 className="font-mono text-base font-semibold text-[#141210] truncate">
              {session.sessionId}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-[#5c5752] hover:bg-[#f6f4f0] hover:text-[#141210] transition-colors cursor-pointer"
            aria-label="Close session details"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-6 flex-1">
          <div className="flex items-center justify-between gap-4 pb-5 border-b border-[#e6e2dc]">
            <VerdictBadge status={session.verdict} size="lg" />
            <div className="text-right">
              <p className="text-xs text-[#5c5752]">Risk level</p>
              <p className={`text-sm font-semibold ${RISK_LABELS[session.riskLevel].classNameLight}`}>
                {RISK_LABELS[session.riskLevel].label}
              </p>
            </div>
          </div>

          <dl className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <dt className="text-xs text-[#5c5752]">Scenario</dt>
              <dd className="font-medium text-[#141210] mt-0.5">
                {DEMO_SCENARIOS[session.scenario].title}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[#5c5752]">Status</dt>
              <dd className="font-medium text-[#141210] mt-0.5">
                {LIFECYCLE_LABELS[session.status]}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[#5c5752]">Method</dt>
              <dd className="text-[#141210] mt-0.5">{METHOD_LABELS[session.method]}</dd>
            </div>
            <div>
              <dt className="text-xs text-[#5c5752]">Duration</dt>
              <dd className="font-mono text-[#141210] tabular-nums mt-0.5">
                {formatDuration(session.durationSeconds)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[#5c5752]">Started</dt>
              <dd className="text-[#141210] tabular-nums mt-0.5">
                {formatDateTime(session.createdAt)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[#5c5752]">Updated</dt>
              <dd className="text-[#141210] tabular-nums mt-0.5">
                {formatDateTime(session.updatedAt)}
              </dd>
            </div>
          </dl>

          <div className="space-y-2 pt-4 border-t border-[#e6e2dc]">
            <p className="text-xs font-semibold text-[#141210]">Context metadata</p>
            <p className="text-sm text-[#5c5752]">
              {session.participantLabel} · {session.channelLabel}
            </p>
          </div>

          <div className="space-y-2 pt-4 border-t border-[#e6e2dc]">
            <p className="text-xs font-semibold text-[#141210]">Detection reasons returned</p>
            <ul className="space-y-1.5 text-sm text-[#5c5752] list-disc list-inside leading-relaxed">
              {session.reasons.map((r, idx) => (
                <li key={`${r}-${idx}`}>{r}</li>
              ))}
            </ul>
          </div>

          <div className="space-y-2.5 pt-4 border-t border-[#e6e2dc]">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-[#141210]">Signed verdict reference</span>
              <span className="font-mono text-[#5c5752]">{session.verdictId}</span>
            </div>
            <div className="rounded-lg border border-[#e6e2dc] bg-[#faf9f7] px-3 py-2.5 flex items-center justify-between gap-2">
              <span className="font-mono text-xs text-[#5c5752] truncate">
                {truncateMiddle(session.signedToken, 18, 12)}
              </span>
              <button
                type="button"
                onClick={() => void handleCopyToken()}
                className="inline-flex items-center gap-1 text-xs font-medium text-[#141210] hover:underline shrink-0 cursor-pointer"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-[#15803d]" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
            <Link
              to={`/verdict?token=${encodeURIComponent(session.signedToken)}`}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#141210] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#2a2521] transition-colors"
            >
              <span>Inspect on verdict verifier</span>
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          </div>

          {/* Privacy guarantee inside drawer */}
          <div className="rounded-lg bg-[#f6f4f0] px-4 py-3 flex items-start gap-2.5 text-xs text-[#5c5752]">
            <Shield className="h-4 w-4 text-[#141210] shrink-0 mt-0.5" aria-hidden="true" />
            <p className="leading-relaxed">
              No raw webcam frames, facial images, or microphone recordings are stored or displayed
              in this admin view.
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}
