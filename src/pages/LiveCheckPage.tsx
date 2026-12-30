import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, Camera, Shield, RotateCcw, Copy, Check } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { LiveVerificationOverlay } from '../components/verification/LiveVerificationOverlay';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { StatusState } from '../components/ui/StatusState';
import { CONSENT_NOTICE_VERSION, useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import { useMediaStream } from '../hooks/useMediaStream';
import { useVerification } from '../hooks/useVerification';
import { DEMO_SCENARIOS } from '../utils/status';
import { formatTimeOnly } from '../utils/formatters';
import type { DemoScenarioId } from '../types/verdict';

export function LiveCheckPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const {
    apiMode,
    consentDecision,
    consentId,
    activeSessionId,
    activeScenario,
    setActiveScenario,
    setLatestVerdict,
    withdrawConsentState,
  } = useAppContext();

  const media = useMediaStream();
  const verification = useVerification(apiMode, activeSessionId, activeScenario);

  const [dismissedAlertKey, setDismissedAlertKey] = useState<string | null>(null);
  const [simulatedPreview, setSimulatedPreview] = useState(false);
  const [sessionEnded, setSessionEnded] = useState(false);
  const [inviteCopied, setInviteCopied] = useState(false);
  const [tokenCopied, setTokenCopied] = useState(false);
  const [isWithdrawing, setIsWithdrawing] = useState(false);
  const [withdrawError, setWithdrawError] = useState<string | null>(null);

  useEffect(() => {
    const param = searchParams.get('scenario');
    if (param === 'finance' || param === 'hiring' || param === 'helpdesk') {
      setActiveScenario(param);
    }
  }, [searchParams, setActiveScenario]);

  useEffect(() => {
    if (verification.signedVerdict) {
      setLatestVerdict(verification.signedVerdict);
    }
  }, [verification.signedVerdict, setLatestVerdict]);

  const activeAlert =
    verification.activeAlert && verification.activeAlert.timestamp !== dismissedAlertKey
      ? verification.activeAlert
      : null;

  const handleRequestCameraAndStart = async () => {
    setSessionEnded(false);
    setSimulatedPreview(false);
    const granted = await media.requestMedia();
    if (granted) {
      void verification.startSession();
    }
  };

  const handleStartSimulatedDemo = () => {
    setSessionEnded(false);
    setSimulatedPreview(true);
    void verification.startSession();
  };

  const handleEndVerification = () => {
    verification.stopSession();
    media.stopStream();
    setSimulatedPreview(false);
    setSessionEnded(true);
  };

  const handleWithdrawConsent = async () => {
    setIsWithdrawing(true);
    setWithdrawError(null);
    verification.resetSession();
    media.stopStream();
    setSimulatedPreview(false);
    setSessionEnded(true);
    setDismissedAlertKey(null);
    try {
      const res = await apiService.withdrawConsent(apiMode, {
        sessionId: activeSessionId,
        consentId,
        noticeVersion: CONSENT_NOTICE_VERSION,
      });
      withdrawConsentState(res.consentId, res.withdrawnAt);
      navigate('/consent?status=withdrawn');
    } catch (err) {
      if (apiMode === 'mock') {
        withdrawConsentState();
        navigate('/consent?status=withdrawn');
      } else {
        setWithdrawError(
          err instanceof Error
            ? err.message
            : 'Could not withdraw consent on the verification API.'
        );
      }
    } finally {
      setIsWithdrawing(false);
    }
  };

  const handleAskOtherPerson = async () => {
    const inviteUrl = `${window.location.origin}/consent?scenario=${activeScenario}&session=${encodeURIComponent(activeSessionId)}`;
    try {
      await navigator.clipboard.writeText(inviteUrl);
    } catch {
      // Clipboard may be blocked in sandboxed preview
    }
    setInviteCopied(true);
    window.setTimeout(() => setInviteCopied(false), 2600);
  };

  const handleCopyVerdictToken = async () => {
    if (!verification.signedVerdict) return;
    try {
      await navigator.clipboard.writeText(verification.signedVerdict.token);
    } catch {
      // Ignore clipboard failures
    }
    setTokenCopied(true);
    window.setTimeout(() => setTokenCopied(false), 2400);
  };

  const streamReady = media.permissionState === 'granted' || simulatedPreview;
  const scenario = DEMO_SCENARIOS[activeScenario];

  return (
    <EditorialPageShell
      kicker="/detect/* · WebSocket Stream"
      headlineBlush="live session"
      headlineInk="human check"
      headlineMuted="with real-time alerts."
      description="Transient webcam and audio streams are evaluated strictly by the authorized API. All media tracks close automatically when you end or leave."
      bgMotif="LIVE"
      splitImage="/src/assets/images/inline_voice_call_1798017954298.jpg"
      splitImageAlt="Real-time call verification"
      splitLabel="[STREAM]"
      splitHeadline={['live', 'signal', 'alert', 'overlay']}
      splitMeta="LIP-SYNC · AUDIO · LIVENESS"
      splitCtaLabel="TRY LIVENESS"
      splitCtaTo="/liveness"
      splitBottomLead="Tracks close,"
      splitBottomStrong="the moment you exit"
      proofValue="0"
      proofCaption="RAW FRAMES SAVED LOCALLY"
      rightMeta={
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="font-mono text-[11px] text-[#5a5850]">{activeSessionId}</span>
          <Link
            to="/liveness"
            className="inline-flex items-center gap-1.5 font-semibold text-[#151513] underline underline-offset-4"
          >
            <span>Liveness prompt</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          {consentDecision === 'accepted' && (
            <button
              type="button"
              disabled={isWithdrawing}
              onClick={() => void handleWithdrawConsent()}
              className="font-mono text-[10.5px] font-semibold text-[#5a5850] hover:text-[#151513] underline underline-offset-4 cursor-pointer disabled:opacity-50"
            >
              {isWithdrawing ? 'Withdrawing...' : 'Withdraw consent'}
            </button>
          )}
        </div>
      }
    >
      <div className="space-y-6">
        {withdrawError && (
          <StatusState
            phase="failed"
            title="Consent withdrawal failed"
            description={`${withdrawError} Local camera and microphone tracks were stopped.`}
            onRetry={() => void handleWithdrawConsent()}
            retryLabel="Retry withdrawal"
          />
        )}
        {apiMode === 'mock' && (
          <div className="flex flex-wrap items-center justify-between gap-3 border border-[#d9d5c8] bg-white px-5 py-3.5">
            <span className="font-mono text-[11px] tracking-wide text-[#5a5850]">
              ACTIVE DEMO SCENARIO
            </span>
            <div className="flex flex-wrap items-center border border-[#151513]">
              {(['finance', 'hiring', 'helpdesk'] as DemoScenarioId[]).map((id) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => {
                    verification.stopSession();
                    setActiveScenario(id);
                    if (streamReady) setSessionEnded(false);
                  }}
                  className={`px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    activeScenario === id
                      ? 'bg-[#151513] text-[#f8f7f2]'
                      : 'bg-white text-[#151513] hover:bg-[#f3f1ea]'
                  }`}
                >
                  {DEMO_SCENARIOS[id].shortTitle}
                </button>
              ))}
            </div>
          </div>
        )}

        {consentDecision !== 'accepted' ? (
          <div className="border border-[#d9d5c8] bg-white p-8 sm:p-10 space-y-6">
            <div className="flex items-start gap-4">
              <Shield className="h-6 w-6 text-[#151513] shrink-0 mt-1" />
              <div className="space-y-2 max-w-2xl">
                <p className="font-mono text-[11px] text-[#5a5850]">CONSENT REQUIRED</p>
                <h2 className="font-display text-2xl sm:text-3xl font-semibold tracking-tight text-[#151513]">
                  Review the consent notice before camera or microphone access.
                </h2>
                <p className="text-sm text-[#5a5850] leading-relaxed">
                  We never activate your webcam or microphone automatically, and you can always
                  choose the non-biometric fallback code instead.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-[#e4e0d4]">
              <button
                type="button"
                onClick={() => navigate(`/consent?scenario=${activeScenario}`)}
                className="inline-flex items-center justify-center bg-[#151513] px-6 py-3 text-xs font-semibold tracking-wide text-[#f8f7f2] hover:bg-[#2c2b26] cursor-pointer"
              >
                Review consent notice
              </button>
              <Link
                to="/fallback"
                className="inline-flex items-center justify-center border border-[#151513] bg-white px-6 py-3 text-xs font-semibold tracking-wide text-[#151513] hover:bg-[#f3f1ea]"
              >
                Use non-biometric fallback
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 border border-[#d9d5c8] bg-[#f8f7f2]">
            {/* Video Stage */}
            <div className="lg:col-span-8 p-4 sm:p-6 border-b lg:border-b-0 lg:border-r border-[#d9d5c8] space-y-4">
              <div className="relative aspect-video w-full overflow-hidden bg-[#151513] border border-[#151513]">
                {media.permissionState === 'granted' ? (
                  <video
                    ref={media.videoRef}
                    autoPlay
                    muted
                    playsInline
                    className={`h-full w-full object-cover scale-x-[-1] ${
                      media.cameraActive ? 'opacity-100' : 'opacity-20'
                    }`}
                  />
                ) : simulatedPreview ? (
                  <div className="h-full w-full relative flex flex-col items-center justify-center bg-[#151513] text-white p-6 text-center">
                    <img
                      src="/src/assets/images/inline_voice_call_1798017954298.jpg"
                      alt="Demo mode simulated call participant"
                      referrerPolicy="no-referrer"
                      className="absolute inset-0 h-full w-full object-cover opacity-55"
                    />
                    <div className="relative z-10 bg-black/70 px-4 py-2 font-mono text-[11px] text-white/90">
                      DEMO STREAM PREVIEW · NO LIVE CAMERA FRAMES CAPTURED
                    </div>
                  </div>
                ) : (
                  <div className="h-full w-full flex flex-col items-center justify-center px-6 text-center space-y-5 text-[#f8f7f2]">
                    <div className="h-14 w-14 border border-white/25 flex items-center justify-center">
                      <Camera className="h-6 w-6 text-white/85" aria-hidden="true" />
                    </div>
                    <div className="space-y-1.5 max-w-md">
                      <h2 className="font-display text-xl font-semibold">
                        {media.permissionState === 'requesting'
                          ? 'Waiting for camera and microphone permission'
                          : media.permissionState === 'denied' || media.permissionState === 'unavailable'
                            ? 'Camera or microphone unavailable'
                            : sessionEnded
                              ? 'Verification ended — media tracks stopped'
                              : 'Ready to begin live verification'}
                      </h2>
                      <p className="text-sm text-white/70 leading-relaxed">
                        {media.errorMessage ??
                          'Grant browser permission to stream transient signals to the verification API.'}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center justify-center gap-3">
                      <button
                        type="button"
                        onClick={() => void handleRequestCameraAndStart()}
                        className="bg-[#f8f7f2] px-5 py-2.5 text-xs font-semibold text-[#151513] hover:bg-white cursor-pointer"
                      >
                        {media.permissionState === 'denied' || media.permissionState === 'unavailable'
                          ? 'Retry camera permission'
                          : 'Enable camera & start check'}
                      </button>

                      {apiMode === 'mock' && (
                        <button
                          type="button"
                          onClick={handleStartSimulatedDemo}
                          className="border border-white/40 px-4 py-2.5 text-xs font-semibold text-white hover:bg-white/10 cursor-pointer"
                        >
                          Run demo stream without camera
                        </button>
                      )}
                    </div>
                  </div>
                )}

                {streamReady && (
                  <LiveVerificationOverlay
                    status={verification.status}
                    progress={verification.progress}
                    connectionState={verification.connectionState}
                    cameraActive={media.cameraActive || simulatedPreview}
                    micActive={media.micActive || simulatedPreview}
                    audioLevel={simulatedPreview ? 58 : media.audioLevel}
                    activeAlert={activeAlert}
                    onDismissAlert={() =>
                      setDismissedAlertKey(verification.activeAlert?.timestamp ?? null)
                    }
                    onAskOtherPerson={() => void handleAskOtherPerson()}
                    onEndVerification={handleEndVerification}
                    inviteCopied={inviteCopied}
                    isChecking={verification.runState === 'checking'}
                  />
                )}
              </div>

              {media.permissionState === 'granted' && (
                <div className="flex flex-wrap items-center justify-between gap-3 border border-[#d9d5c8] bg-white px-4 py-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={media.toggleCamera}
                      className="border border-[#151513] px-3.5 py-1.5 text-xs font-semibold text-[#151513] hover:bg-[#f3f1ea] cursor-pointer"
                    >
                      {media.cameraActive ? 'Turn camera off' : 'Turn camera on'}
                    </button>
                    <button
                      type="button"
                      onClick={media.toggleMic}
                      className="border border-[#151513] px-3.5 py-1.5 text-xs font-semibold text-[#151513] hover:bg-[#f3f1ea] cursor-pointer"
                    >
                      {media.micActive ? 'Mute microphone' : 'Unmute microphone'}
                    </button>
                  </div>
                  <p className="font-mono text-[10px] text-[#5a5850]">
                    TRACKS STOP ON EXIT
                  </p>
                </div>
              )}

              {(verification.runState === 'error' || verification.runState === 'timeout') && (
                <StatusState
                  phase={verification.runState === 'timeout' ? 'timeout' : 'failed'}
                  title={
                    verification.runState === 'timeout'
                      ? 'Verification API timed out'
                      : 'Unable to reach verification API'
                  }
                  description={
                    verification.errorMessage ??
                    'Check that the verification API is reachable and try again.'
                  }
                  onRetry={() => void verification.startSession()}
                  retryLabel="Retry session"
                />
              )}
            </div>

            {/* Right Ledger Panel */}
            <aside className="lg:col-span-4 bg-white divide-y divide-[#d9d5c8]">
              <div className="p-6 space-y-4">
                <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#e4e0d4]">
                  <span className="font-mono text-[11px] text-[#5a5850]">CURRENT VERDICT</span>
                  <VerdictBadge status={verification.status} size="sm" />
                </div>

                <div className="space-y-1.5">
                  <p className="font-display text-lg font-semibold text-[#151513]">
                    {apiMode === 'mock' ? scenario.title : 'Live stream assessment'}
                  </p>
                  <p className="text-xs text-[#5a5850] leading-relaxed">
                    {verification.runState === 'checking'
                      ? 'Evaluating incoming video and audio signals from the authorized API.'
                      : verification.runState === 'completed'
                        ? 'Session completed and signed verdict is ready to share.'
                        : 'Waiting for media stream start.'}
                  </p>
                </div>

                {verification.reasons.length > 0 && (
                  <div className="space-y-2 pt-3 border-t border-[#e4e0d4]">
                    <p className="font-mono text-[10px] text-[#5a5850]">REPORTED REASONS</p>
                    <ul className="space-y-1.5 text-xs text-[#151513] list-disc list-inside leading-relaxed">
                      {verification.reasons.map((reason, idx) => (
                        <li key={`${reason}-${idx}`}>{reason}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {verification.signedVerdict && (
                  <div className="pt-4 border-t border-[#e4e0d4] space-y-2.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono text-[10px] text-[#5a5850]">VERDICT ID</span>
                      <span className="font-mono font-medium text-[#151513]">
                        {verification.signedVerdict.verdictId}
                      </span>
                    </div>
                    {apiMode === 'live' && verification.signedVerdict.demoMode && (
                      <p className="font-mono text-[10.5px] text-[#b45309]">
                        Note: The backend marked this verdict as demo/simulated data.
                      </p>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <Link
                        to={`/verdict?token=${encodeURIComponent(verification.signedVerdict.token)}`}
                        className="inline-flex flex-1 items-center justify-center bg-[#151513] px-3.5 py-2 text-xs font-semibold text-[#f8f7f2] hover:bg-[#2c2b26] whitespace-nowrap"
                      >
                        Open verdict page
                      </Link>
                      <button
                        type="button"
                        onClick={() => void handleCopyVerdictToken()}
                        className="inline-flex items-center justify-center gap-1.5 border border-[#151513] px-3 py-2 text-xs font-semibold text-[#151513] hover:bg-[#f3f1ea] cursor-pointer"
                      >
                        {tokenCopied ? <Check className="h-3.5 w-3.5 text-[#15803d]" /> : <Copy className="h-3.5 w-3.5" />}
                        <span>{tokenCopied ? 'Copied' : 'Copy'}</span>
                      </button>
                    </div>
                  </div>
                )}

                {streamReady && verification.runState === 'completed' && (
                  <button
                    type="button"
                    onClick={() => void verification.startSession()}
                    className="inline-flex w-full items-center justify-center gap-2 border border-[#151513] px-3.5 py-2 text-xs font-semibold text-[#151513] hover:bg-[#f3f1ea] cursor-pointer"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    <span>Run check again</span>
                  </button>
                )}
              </div>

              <div className="p-6 space-y-3">
                <div className="flex items-center justify-between">
                  <p className="font-mono text-[11px] text-[#5a5850]">SIGNAL LEDGER</p>
                  <span className="font-mono text-[10px] text-[#8f8d85]">LIVE UPDATES</span>
                </div>
                {verification.eventLog.length === 0 ? (
                  <p className="text-xs text-[#5a5850] py-2">
                    No signals received yet. Start the live stream to view real-time updates.
                  </p>
                ) : (
                  <ul className="divide-y divide-[#e4e0d4]">
                    {verification.eventLog.map((entry) => (
                      <li key={entry.id} className="py-2.5 space-y-1">
                        <div className="flex items-center justify-between gap-2 text-[11px]">
                          <VerdictBadge status={entry.status} variant="inline" size="sm" />
                          <span className="font-mono text-[#5a5850] tabular-nums">
                            {formatTimeOnly(entry.time)}
                          </span>
                        </div>
                        <p className="text-xs text-[#151513] leading-snug">{entry.text}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </aside>
          </div>
        )}
      </div>
    </EditorialPageShell>
  );
}
