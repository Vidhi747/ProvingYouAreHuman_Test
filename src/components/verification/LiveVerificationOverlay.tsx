import { Camera, CameraOff, Mic, MicOff, Wifi, WifiOff, Share2, PhoneOff } from 'lucide-react';
import { VerdictBadge } from '../ui/VerdictBadge';
import { LiveAlertBanner } from './LiveAlertBanner';
import type { VerdictStatus } from '../../types/verdict';
import type { WsConnectionState } from '../../services/websocket';
import type { ActiveAlert } from '../../hooks/useVerification';

interface LiveVerificationOverlayProps {
  status: VerdictStatus;
  progress: number;
  connectionState: WsConnectionState;
  cameraActive: boolean;
  micActive: boolean;
  audioLevel: number;
  activeAlert: ActiveAlert | null;
  onDismissAlert?: () => void;
  onAskOtherPerson: () => void;
  onEndVerification: () => void;
  inviteCopied?: boolean;
  isChecking: boolean;
}

export function LiveVerificationOverlay({
  status,
  progress,
  connectionState,
  cameraActive,
  micActive,
  audioLevel,
  activeAlert,
  onDismissAlert,
  onAskOtherPerson,
  onEndVerification,
  inviteCopied = false,
  isChecking,
}: LiveVerificationOverlayProps) {
  const connected = connectionState === 'connected';
  const connectionLabel =
    connectionState === 'connected'
      ? 'Stream connected'
      : connectionState === 'connecting'
        ? 'Connecting'
        : connectionState === 'error'
          ? 'Connection issue'
          : 'Disconnected';

  return (
    <div className="pointer-events-none absolute inset-0 flex flex-col justify-between p-4 sm:p-5">
      {/* Top overlay row: Verdict badge + Connection / Media status */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="pointer-events-auto flex items-center gap-2.5">
          <VerdictBadge status={status} tone="dark" variant="solid" size="md" />
          <span className="inline-flex items-center gap-1.5 rounded-md bg-black/65 px-2.5 py-1.5 text-xs font-medium text-white backdrop-blur-md">
            {connected ? (
              <Wifi className="h-3.5 w-3.5 text-[#4ade80]" aria-hidden="true" />
            ) : (
              <WifiOff className="h-3.5 w-3.5 text-[#fbbf24]" aria-hidden="true" />
            )}
            <span className="whitespace-nowrap">{connectionLabel}</span>
          </span>
        </div>

        <div className="pointer-events-auto flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-md bg-black/65 px-2.5 py-1.5 text-xs text-white backdrop-blur-md whitespace-nowrap">
            {cameraActive ? (
              <Camera className="h-3.5 w-3.5 text-white" aria-hidden="true" />
            ) : (
              <CameraOff className="h-3.5 w-3.5 text-[#f87171]" aria-hidden="true" />
            )}
            <span>{cameraActive ? 'Camera on' : 'Camera off'}</span>
          </span>

          <span className="inline-flex items-center gap-1.5 rounded-md bg-black/65 px-2.5 py-1.5 text-xs text-white backdrop-blur-md whitespace-nowrap">
            {micActive ? (
              <Mic className="h-3.5 w-3.5 text-white" aria-hidden="true" />
            ) : (
              <MicOff className="h-3.5 w-3.5 text-[#f87171]" aria-hidden="true" />
            )}
            <span>{micActive ? 'Mic on' : 'Mic muted'}</span>
            {micActive && (
              <span className="inline-flex items-end gap-0.5 h-3 ml-0.5" aria-hidden="true">
                {[25, 50, 75].map((threshold) => (
                  <span
                    key={threshold}
                    className={`w-0.5 rounded-full transition-all duration-100 ${
                      audioLevel >= threshold ? 'bg-[#4ade80] h-3' : 'bg-white/30 h-1.5'
                    }`}
                  />
                ))}
              </span>
            )}
          </span>
        </div>
      </div>

      {/* Bottom overlay stack: Live alert banner + progress + call action buttons */}
      <div className="pointer-events-auto space-y-3">
        {activeAlert && (
          <LiveAlertBanner
            signal={activeAlert.signal}
            message={activeAlert.message}
            severity={activeAlert.severity}
            timestamp={activeAlert.timestamp}
            tone="dark"
            onDismiss={onDismissAlert}
          />
        )}

        <div className="rounded-xl bg-black/75 border border-white/15 backdrop-blur-md p-3.5 sm:p-4 flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex-1 min-w-0 max-w-sm">
            <div className="flex items-center justify-between text-xs text-white/80 mb-1.5">
              <span>{isChecking ? 'Live verification progress' : 'Verification progress'}</span>
              <span className="font-mono tabular-nums">{Math.min(100, Math.round(progress))}%</span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-white/15 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{
                  width: `${Math.min(100, Math.max(0, progress))}%`,
                  backgroundColor:
                    status === 'REJECT' ? '#dc2626' : status === 'REVIEW' ? '#d97706' : '#16a34a',
                }}
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={onAskOtherPerson}
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/25 bg-white/10 px-3.5 py-2 text-xs sm:text-sm font-medium text-white hover:bg-white/20 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Share2 className="h-4 w-4" aria-hidden="true" />
              <span>{inviteCopied ? 'Invite link copied' : 'Ask the Other Person to Verify'}</span>
            </button>

            <button
              type="button"
              onClick={onEndVerification}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#dc2626] px-3.5 py-2 text-xs sm:text-sm font-medium text-white hover:bg-[#b91c1c] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <PhoneOff className="h-4 w-4" aria-hidden="true" />
              <span>End Verification</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
