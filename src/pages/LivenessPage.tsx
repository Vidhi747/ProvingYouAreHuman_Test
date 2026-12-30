import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Camera, CheckCircle2, Shield } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { CountdownPrompt } from '../components/verification/CountdownPrompt';
import { StatusState } from '../components/ui/StatusState';
import { CONSENT_NOTICE_VERSION, useAppContext } from '../context/AppContext';
import { useMediaStream } from '../hooks/useMediaStream';
import { apiService } from '../services/api';
import type { LivenessChallenge, LivenessSubmissionResult, LivenessTaskTiming } from '../types/api';
import type { VerdictStatus } from '../types/verdict';

function roundSeconds(ms: number): number {
  return Math.max(0, Math.round((ms / 1000) * 100) / 100);
}

function formatSec(value: number): string {
  return `${value.toFixed(2)}s`;
}

function extractLivenessSignature(res: LivenessSubmissionResult): string | null {
  const candidate =
    res.signature ??
    res.signedVerdict?.signature ??
    res.signedVerdict?.token ??
    res.token;
  if (typeof candidate !== 'string') return null;
  const trimmed = candidate.trim();
  return trimmed.length > 0 ? trimmed : null;
}

export function LivenessPage() {
  const navigate = useNavigate();
  const { apiMode, activeSessionId, consentDecision, consentId, withdrawConsentState } =
    useAppContext();
  const media = useMediaStream();

  const [isWithdrawing, setIsWithdrawing] = useState(false);
  const [withdrawError, setWithdrawError] = useState<string | null>(null);
  const [challenge, setChallenge] = useState<LivenessChallenge | null>(null);
  const [loadState, setLoadState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [loadError, setLoadError] = useState<string | null>(null);

  const [promptState, setPromptState] = useState<
    'ready' | 'running' | 'checking' | 'passed' | 'expired' | 'failed'
  >('ready');
  const [secondsLeft, setSecondsLeft] = useState(30);
  const [activeTaskIndex, setActiveTaskIndex] = useState(0);
  const [isRecording, setIsRecording] = useState(false);
  const [resultStatus, setResultStatus] = useState<VerdictStatus | undefined>(undefined);
  const [resultMessage, setResultMessage] = useState<string | undefined>(undefined);
  const [resultReasons, setResultReasons] = useState<string[]>([]);
  const [resultSignature, setResultSignature] = useState<string | null>(null);
  const [recordedTimings, setRecordedTimings] = useState<LivenessTaskTiming[]>([]);
  const [activeTaskStartSec, setActiveTaskStartSec] = useState<number | null>(null);
  const [isStartingRecorder, setIsStartingRecorder] = useState(false);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const challengeStartMsRef = useRef<number | null>(null);
  const taskStartSecRef = useRef<number>(0);
  const timingsRef = useRef<LivenessTaskTiming[]>([]);
  const activeTaskIndexRef = useRef<number>(0);
  const isAdvancingRef = useRef<boolean>(false);
  const recordingAttemptedRef = useRef<boolean>(false);
  const recordingErrorRef = useRef<string | null>(null);

  const getElapsedSeconds = useCallback((): number => {
    if (challengeStartMsRef.current === null) return taskStartSecRef.current;
    return roundSeconds(performance.now() - challengeStartMsRef.current);
  }, []);

  const clearRecordingBuffer = useCallback(() => {
    chunksRef.current = [];
    timingsRef.current = [];
    challengeStartMsRef.current = null;
    taskStartSecRef.current = 0;
    activeTaskIndexRef.current = 0;
    isAdvancingRef.current = false;
    recordingAttemptedRef.current = false;
    recordingErrorRef.current = null;
    setRecordedTimings([]);
    setActiveTaskStartSec(null);
    setIsStartingRecorder(false);
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      try {
        recorderRef.current.stop();
      } catch {
        // Ignore teardown errors
      }
    }
    recorderRef.current = null;
    setIsRecording(false);
  }, []);

  const stopRecorderAndBuildBlob = useCallback(async (): Promise<Blob | null> => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === 'inactive') {
      const existing = chunksRef.current;
      chunksRef.current = [];
      recorderRef.current = null;
      setIsRecording(false);
      if (existing.length === 0) return null;
      return new Blob(existing, { type: existing[0].type || 'video/webm' });
    }

    return new Promise<Blob | null>((resolve) => {
      recorder.onstop = () => {
        const type = recorder.mimeType || chunksRef.current[0]?.type || 'video/webm';
        const blob = chunksRef.current.length > 0 ? new Blob(chunksRef.current, { type }) : null;
        chunksRef.current = [];
        recorderRef.current = null;
        setIsRecording(false);
        resolve(blob);
      };
      recorder.onerror = () => {
        recordingErrorRef.current = 'Video/audio recording failed before submission.';
        chunksRef.current = [];
        recorderRef.current = null;
        setIsRecording(false);
        resolve(null);
      };
      try {
        recorder.stop();
      } catch {
        recordingErrorRef.current = 'Could not finalize the recorded liveness clip.';
        chunksRef.current = [];
        recorderRef.current = null;
        setIsRecording(false);
        resolve(null);
      }
    });
  }, []);

  const startRecording = useCallback(async (): Promise<boolean> => {
    recordingAttemptedRef.current = true;
    recordingErrorRef.current = null;
    if (!media.stream) {
      recordingErrorRef.current = 'Camera and microphone stream is unavailable.';
      setIsRecording(false);
      return false;
    }
    if (typeof MediaRecorder === 'undefined') {
      recordingErrorRef.current = 'This browser does not support video/audio recording (MediaRecorder).';
      setIsRecording(false);
      return false;
    }
    const hasLiveVideo = media.stream
      .getVideoTracks()
      .some((t) => t.readyState === 'live' && t.enabled);
    const hasLiveAudio = media.stream
      .getAudioTracks()
      .some((t) => t.readyState === 'live' && t.enabled);
    if (!hasLiveVideo || !hasLiveAudio) {
      recordingErrorRef.current =
        'Both camera and microphone must be active to record the liveness challenge.';
      setIsRecording(false);
      return false;
    }
    return new Promise<boolean>((resolve) => {
      let settled = false;
      const finish = (ok: boolean) => {
        if (settled) return;
        settled = true;
        resolve(ok);
      };

      try {
        chunksRef.current = [];
        const preferredTypes = ['video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4'];
        const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported?.(t));
        const recorder = mimeType
          ? new MediaRecorder(media.stream!, { mimeType })
          : new MediaRecorder(media.stream!);

        const startTimeout = window.setTimeout(() => {
          if (recorder.state === 'recording' && challengeStartMsRef.current === null) {
            challengeStartMsRef.current = performance.now();
            taskStartSecRef.current = 0;
            setIsRecording(true);
            finish(true);
          } else if (recorder.state !== 'recording') {
            recordingErrorRef.current = 'Recording did not start in time. Please retry.';
            setIsRecording(false);
            finish(false);
          }
        }, 1500);

        recorder.onstart = () => {
          window.clearTimeout(startTimeout);
          // Anchor timestamp 0.00s strictly to when video recording begins
          challengeStartMsRef.current = performance.now();
          taskStartSecRef.current = 0;
          setIsRecording(true);
          finish(true);
        };
        recorder.ondataavailable = (evt) => {
          if (evt.data && evt.data.size > 0) {
            chunksRef.current.push(evt.data);
          }
        };
        recorder.onerror = () => {
          window.clearTimeout(startTimeout);
          recordingErrorRef.current = 'Video/audio recording encountered an error.';
          setIsRecording(false);
          finish(false);
        };
        recorder.start(250);
        recorderRef.current = recorder;
      } catch {
        recordingErrorRef.current = 'Unable to start camera and microphone recording.';
        recorderRef.current = null;
        setIsRecording(false);
        finish(false);
      }
    });
  }, [media.stream]);

  const loadChallenge = useCallback(async (): Promise<LivenessChallenge | null> => {
    if (consentDecision !== 'accepted') {
      clearRecordingBuffer();
      setChallenge(null);
      setLoadError(null);
      setLoadState('ready');
      return null;
    }
    clearRecordingBuffer();
    setLoadState('loading');
    setLoadError(null);
    setPromptState('ready');
    setActiveTaskIndex(0);
    setResultStatus(undefined);
    setResultMessage(undefined);
    setResultReasons([]);
    setResultSignature(null);
    try {
      const next = await apiService.getLivenessChallenge(apiMode, activeSessionId);
      setChallenge(next);
      const remaining = Math.max(
        1,
        Math.min(
          next.durationSeconds,
          Math.floor((Date.parse(next.expiresAt) - Date.now()) / 1000) || next.durationSeconds
        )
      );
      setSecondsLeft(remaining);
      setLoadState('ready');
      return next;
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Unable to fetch a liveness challenge.');
      setLoadState('error');
      return null;
    }
  }, [apiMode, activeSessionId, clearRecordingBuffer, consentDecision]);

  useEffect(() => {
    void loadChallenge();
  }, [loadChallenge]);

  useEffect(() => {
    return () => {
      clearRecordingBuffer();
      media.stopStream();
    };
  }, [clearRecordingBuffer, media.stopStream]);

  const tasks = challenge?.tasks ?? [];
  const hasMultipleTasks = tasks.length > 1;
  const activeTask = tasks[activeTaskIndex];

  const hasLiveCameraAndMic = Boolean(
    media.permissionState === 'granted' &&
      media.stream &&
      media.stream.getVideoTracks().some((t) => t.readyState === 'live' && t.enabled) &&
      media.stream.getAudioTracks().some((t) => t.readyState === 'live' && t.enabled)
  );

  const handleStartChallenge = async () => {
    if (!challenge || consentDecision !== 'accepted' || isStartingRecorder) return;

    // Strict rule: no camera = no check
    if (!hasLiveCameraAndMic) {
      setResultStatus('REJECT');
      setResultMessage('Camera required.');
      setResultReasons(['Enable your camera and microphone before starting the liveness check.']);
      setResultSignature(null);
      setPromptState('failed');
      return;
    }

    setIsStartingRecorder(true);
    setResultStatus(undefined);
    setResultMessage(undefined);
    setResultReasons([]);
    setResultSignature(null);

    try {
      // Ensure the single-use challenge still has ample time left before recording starts
      let activeChallenge = challenge;
      const msLeft = Date.parse(activeChallenge.expiresAt) - Date.now();
      if (!Number.isFinite(msLeft) || msLeft < 15_000) {
        const refreshed = await loadChallenge();
        if (!refreshed) return;
        activeChallenge = refreshed;
      }

      const syncedRemaining = Math.max(
        1,
        Math.min(
          activeChallenge.durationSeconds,
          Math.floor((Date.parse(activeChallenge.expiresAt) - Date.now()) / 1000) ||
            activeChallenge.durationSeconds
        )
      );

      setSecondsLeft(syncedRemaining);
      setActiveTaskIndex(0);
      activeTaskIndexRef.current = 0;
      isAdvancingRef.current = false;
      timingsRef.current = [];
      setRecordedTimings([]);
      setActiveTaskStartSec(null);
      recordingAttemptedRef.current = false;
      recordingErrorRef.current = null;
      challengeStartMsRef.current = null;
      taskStartSecRef.current = 0;

      // Wait until MediaRecorder actually starts so Challenge 1 begins at exact video 0.00s
      const started = await startRecording();
      if (!started) {
        setResultStatus('REJECT');
        setResultMessage(recordingErrorRef.current ?? 'Camera required.');
        setResultReasons(['Ensure both camera and microphone are active, then retry.']);
        setResultSignature(null);
        setPromptState('failed');
        return;
      }
      setActiveTaskStartSec(0);
      setPromptState('running');
    } finally {
      setIsStartingRecorder(false);
    }
  };

  const submitChallenge = useCallback(
    async (outcome: 'complete' | 'timeout' | 'review') => {
      if (!challenge) return;
      setPromptState('checking');

      const nowSec = getElapsedSeconds();
      const finalTimings: LivenessTaskTiming[] = [...timingsRef.current];
      const expectedCount = Math.max(1, tasks.length);

      // Stamp the final active task's end timestamp right before stopping the recorder
      if (finalTimings.length < expectedCount) {
        const start = finalTimings.length > 0
          ? finalTimings[finalTimings.length - 1].end_time
          : taskStartSecRef.current;
        finalTimings.push({
          start_time: roundSeconds(start * 1000),
          end_time: Math.max(roundSeconds(start * 1000) + 0.1, nowSec),
        });
      }

      // Preserve the exact submitted timestamp ranges in UI state for visibility
      setRecordedTimings(finalTimings);
      setActiveTaskStartSec(null);

      const wasRecordingAttempted = recordingAttemptedRef.current;
      const videoBlob = await stopRecorderAndBuildBlob();
      const recordingErr = recordingErrorRef.current;
      // Immediately clear timing refs after capturing snapshot
      timingsRef.current = [];
      challengeStartMsRef.current = null;
      isAdvancingRef.current = false;
      recordingAttemptedRef.current = false;
      recordingErrorRef.current = null;

      if (!wasRecordingAttempted || !videoBlob || videoBlob.size === 0 || recordingErr) {
        chunksRef.current = [];
        media.stopStream();
        setResultStatus('REJECT');
        setResultMessage(recordingErr ?? 'Camera required — no video was recorded.');
        setResultReasons(['No check can complete without a live camera recording.']);
        setResultSignature(null);
        setPromptState('failed');
        return;
      }

      const timingsValid =
        finalTimings.length === expectedCount &&
        finalTimings.every(
          (t) =>
            Number.isFinite(t.start_time) &&
            Number.isFinite(t.end_time) &&
            t.start_time >= 0 &&
            t.end_time > t.start_time
        );

      if (outcome === 'complete' && !timingsValid) {
        chunksRef.current = [];
        media.stopStream();
        setResultStatus('REJECT');
        setResultMessage('Missing timestamp ranges for each liveness challenge.');
        setResultReasons([
          `Expected ${expectedCount} valid challenge timestamp range(s), captured ${finalTimings.length}.`,
        ]);
        setResultSignature(null);
        setPromptState('failed');
        return;
      }

      try {
        const res = await apiService.submitLivenessResponse(apiMode, challenge.challengeId, outcome, {
          videoBlob,
          timings: finalTimings,
        });
        const signature = extractLivenessSignature(res);
        const isVerifiedWithSignature =
          !res.demoMode &&
          res.passed === true &&
          res.status === 'VERIFY' &&
          signature !== null;

        if (outcome === 'timeout') {
          setResultStatus('REJECT');
          setResultMessage(res.message || 'Challenge expired before verification completed.');
          setResultReasons(
            res.reasons.length > 0
              ? res.reasons
              : ['Liveness challenge timed out before a signed verdict was returned.']
          );
          setResultSignature(null);
          setPromptState('expired');
        } else if (isVerifiedWithSignature) {
          setResultStatus('VERIFY');
          setResultMessage(res.message || 'Liveness verified with a valid API signature.');
          setResultReasons(res.reasons);
          setResultSignature(signature);
          setPromptState('passed');
        } else {
          const failureMessage = res.demoMode
            ? 'Simulated verification rejected — live API signature required.'
            : res.status === 'VERIFY' && !signature
              ? 'API returned VERIFY without a signature — rejected.'
              : res.message || 'Liveness verification rejected.';
          const failureReasons =
            res.status === 'VERIFY' && !signature
              ? ['Missing cryptographic signature in the verification API response.', ...res.reasons]
              : res.reasons.length > 0
                ? res.reasons
                : ['Verification did not return VERIFY with a signature.'];
          setResultStatus('REJECT');
          setResultMessage(failureMessage);
          setResultReasons(failureReasons);
          setResultSignature(null);
          setPromptState('failed');
        }
      } catch (err) {
        setResultStatus('REJECT');
        setResultMessage(err instanceof Error ? err.message : 'Liveness verification failed.');
        setResultReasons(['Verification API did not return a signed VERIFY response.']);
        setResultSignature(null);
        setPromptState('failed');
      } finally {
        // Never retain raw recording after submission
        chunksRef.current = [];
        if (wasRecordingAttempted || videoBlob) {
          media.stopStream();
        }
      }
    },
    [apiMode, challenge, getElapsedSeconds, media.stopStream, stopRecorderAndBuildBlob, tasks.length]
  );

  const handleAdvanceOrComplete = () => {
    if (isAdvancingRef.current || promptState !== 'running') return;
    isAdvancingRef.current = true;

    const currentIdx = activeTaskIndexRef.current;
    if (hasMultipleTasks && currentIdx < tasks.length - 1) {
      const start = timingsRef.current.length > 0
        ? timingsRef.current[timingsRef.current.length - 1].end_time
        : taskStartSecRef.current;
      const nowSec = getElapsedSeconds();
      const end = Math.max(roundSeconds(start * 1000) + 0.1, nowSec);
      const nextTimings: LivenessTaskTiming[] = [
        ...timingsRef.current,
        { start_time: roundSeconds(start * 1000), end_time: end },
      ];
      timingsRef.current = nextTimings;
      setRecordedTimings(nextTimings);
      taskStartSecRef.current = end;
      setActiveTaskStartSec(end);
      const nextIndex = currentIdx + 1;
      activeTaskIndexRef.current = nextIndex;
      setActiveTaskIndex(nextIndex);
      window.setTimeout(() => {
        isAdvancingRef.current = false;
      }, 150);
      return;
    }

    void submitChallenge('complete');
  };

  useEffect(() => {
    if (promptState !== 'running') return;
    if (secondsLeft <= 0) {
      void submitChallenge('timeout');
      return;
    }
    const timer = window.setTimeout(() => {
      setSecondsLeft((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [promptState, secondsLeft, submitChallenge]);

  const handleWithdrawConsent = async () => {
    setIsWithdrawing(true);
    setWithdrawError(null);
    clearRecordingBuffer();
    media.stopStream();
    setChallenge(null);
    setResultStatus(undefined);
    setResultMessage(undefined);
    setResultReasons([]);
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

  return (
    <EditorialPageShell
      kicker="/liveness/*"
      headlineBlush="randomized"
      headlineInk="liveness check"
      headlineMuted="with live countdown."
      description="Follow the randomized tasks issued by the backend before the countdown expires. Camera and microphone access are required — recorded clips and task timings are sent directly to the API and cleared immediately afterward."
      bgMotif="LVN"
      splitImage="/src/assets/images/inline_voice_call_1798017954298.jpg"
      splitImageAlt="Participant completing a live liveness prompt"
      splitLabel="[LIVENESS]"
      splitHeadline={['real', 'presence', 'on', 'cue']}
      splitMeta="RANDOM TASKS · VIDEO + TIMINGS"
      splitCtaLabel="OPEN LIVE CALL"
      splitCtaTo="/live-check"
      splitBottomLead="Timed prompts,"
      splitBottomStrong="retry anytime"
      proofValue={String(challenge?.durationSeconds ?? 30)}
      proofCaption="SECONDS PER CHALLENGE"
      rightMeta={
        <div className="flex flex-wrap items-center gap-4 text-xs font-medium">
          <Link
            to="/live-check"
            className="inline-flex items-center gap-1.5 text-[#151513] underline underline-offset-4"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to live call</span>
          </Link>
          {challenge && (
            <span className="font-mono text-[11px] text-[#5a5850]">{challenge.challengeId}</span>
          )}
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
      <div className="border border-[#d9d5c8] bg-white">
        <div className="grid grid-cols-1 lg:grid-cols-12">
          <div className="lg:col-span-9 p-6 sm:p-8 lg:p-10 border-b lg:border-b-0 lg:border-r border-[#d9d5c8] space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#e4e0d4] pb-3">
              <span className="font-mono text-[11px] text-[#5a5850]">01 / ACTIVE CHALLENGE</span>
              <span className="font-mono text-[11px] text-[#5a5850]">
                SESSION {activeSessionId}
              </span>
            </div>

            {withdrawError && (
              <StatusState
                phase="failed"
                title="Consent withdrawal failed"
                description={`${withdrawError} Local recording buffers and media tracks were cleared.`}
                onRetry={() => void handleWithdrawConsent()}
                retryLabel="Retry withdrawal"
              />
            )}

            {consentDecision !== 'accepted' ? (
              <div className="border border-[#d9d5c8] bg-[#f8f7f2] p-6 sm:p-8 space-y-5">
                <div className="flex items-start gap-4">
                  <Shield className="h-6 w-6 text-[#6f6d4c] shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="space-y-1.5 max-w-2xl">
                    <p className="font-mono text-[11px] tracking-[0.06em] text-[#5a5850]">
                      {consentDecision === 'declined'
                        ? 'CONSENT DECLINED — VERIFICATION NOT STARTED'
                        : 'CONSENT REQUIRED'}
                    </p>
                    <h2 className="font-display text-2xl sm:text-3xl font-medium tracking-tight text-[#151513]">
                      Review the consent notice before starting a liveness check.
                    </h2>
                    <p className="text-sm text-[#4f4d46] leading-relaxed">
                      The backend requires accepted consent before issuing a randomized liveness
                      challenge or activating your camera and microphone. Declining routes calmly to
                      the non-biometric fallback.
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-3 pt-4 border-t border-[#e4e0d4]">
                  <Link
                    to="/consent?next=liveness"
                    className="inline-flex items-center justify-center rounded-full bg-[#151513] hover:bg-[#6f6d4c] px-6 py-2.5 font-mono text-[11px] font-semibold tracking-[0.06em] uppercase text-[#f8f7f2] transition-colors"
                  >
                    Review consent notice
                  </Link>
                  <Link
                    to="/fallback"
                    className="inline-flex items-center justify-center rounded-full border border-[#151513] bg-white px-5 py-2.5 font-mono text-[11px] font-semibold tracking-[0.05em] uppercase text-[#151513] hover:bg-[#f3f1ea] transition-colors"
                  >
                    Alternative method
                  </Link>
                  <Link
                    to="/"
                    className="font-mono text-[11px] font-semibold text-[#5a5850] hover:text-[#151513] underline underline-offset-4 px-2"
                  >
                    Exit
                  </Link>
                </div>
              </div>
            ) : (
              <>
            {loadState === 'loading' && (
              <StatusState
                phase="checking"
                title="Fetching randomized challenge"
                description="Requesting a fresh liveness prompt from the verification endpoint..."
              />
            )}

            {loadState === 'error' && (
              <StatusState
                phase="failed"
                title="Could not load liveness challenge"
                description={loadError ?? 'The liveness endpoint is unavailable right now.'}
                onRetry={() => void loadChallenge()}
              />
            )}

            {loadState === 'ready' && challenge && (
              <div className="space-y-6">
                {/* Required live camera preview */}
                <div
                  className={`border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                    hasLiveCameraAndMic
                      ? 'border-[#d9d5c8] bg-[#f8f7f2]'
                      : 'border-[#fecaca] bg-[#fef2f2]'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    {media.permissionState === 'granted' ? (
                      <video
                        ref={media.videoRef}
                        autoPlay
                        muted
                        playsInline
                        className="h-16 w-24 object-cover scale-x-[-1] border border-[#151513] bg-[#151513] shrink-0"
                      />
                    ) : (
                      <div className="h-16 w-24 border border-[#fecaca] bg-white flex items-center justify-center shrink-0">
                        <Camera className="h-5 w-5 text-[#b91c1c]" aria-hidden="true" />
                      </div>
                    )}
                    <div className="space-y-0.5 min-w-0">
                      <p
                        className={`font-mono text-[10.5px] font-semibold ${
                          hasLiveCameraAndMic ? 'text-[#151513]' : 'text-[#b91c1c]'
                        }`}
                      >
                        {isRecording
                          ? 'RECORDING IN MEMORY — STOPS ON FINISH'
                          : hasLiveCameraAndMic
                            ? 'CAMERA & MIC READY FOR VERIFICATION'
                            : 'CAMERA REQUIRED'}
                      </p>
                      <p className="text-xs text-[#5a5850]">
                        {media.errorMessage ??
                          (hasLiveCameraAndMic
                            ? 'Recorded clips are sent only to /liveness/verify and never saved in browser storage.'
                            : 'No camera = no check. Enable both camera and microphone to run liveness verification.')}
                      </p>
                    </div>
                  </div>

                  {!hasLiveCameraAndMic &&
                    promptState !== 'running' &&
                    promptState !== 'checking' && (
                      <button
                        type="button"
                        onClick={() => {
                          setPromptState('ready');
                          setResultStatus(undefined);
                          setResultMessage(undefined);
                          setResultReasons([]);
                          setResultSignature(null);
                          void media.requestMedia();
                        }}
                        className="inline-flex items-center justify-center rounded-full border border-[#151513] bg-white px-4 py-2 font-mono text-[10.5px] font-semibold text-[#151513] hover:bg-[#151513] hover:text-[#f8f7f2] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
                      >
                        Enable camera &amp; mic
                      </button>
                    )}
                </div>

                {/* Real tasks list returned by GET /liveness/challenge with live start/end timestamps */}
                {tasks.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {tasks.map((task, idx) => {
                      const recorded = recordedTimings[idx];
                      const isDone =
                        promptState === 'passed' ||
                        (recorded !== undefined && (promptState !== 'running' || idx < activeTaskIndex));
                      const isCurrent = promptState === 'running' && idx === activeTaskIndex;
                      return (
                        <div
                          key={`${task.module}-${idx}`}
                          className={`border p-4 space-y-1.5 transition-colors ${
                            isCurrent
                              ? 'border-[#151513] bg-[#f8f7f2]'
                              : isDone && promptState === 'passed'
                                ? 'border-[#bbf7d0] bg-[#ecfdf3]'
                                : 'border-[#d9d5c8] bg-white'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
                            <span>
                              TASK 0{idx + 1} · {task.module}
                            </span>
                            {recorded ? (
                              <span className="inline-flex items-center gap-1 tabular-nums text-[#151513]">
                                <CheckCircle2
                                  className="h-3.5 w-3.5 text-[#15803d]"
                                  aria-hidden="true"
                                />
                                {formatSec(recorded.start_time)} – {formatSec(recorded.end_time)}
                              </span>
                            ) : isCurrent && activeTaskStartSec !== null ? (
                              <span className="tabular-nums text-[#151513]">
                                Started {formatSec(activeTaskStartSec)}
                              </span>
                            ) : null}
                          </div>
                          <p className="text-sm font-medium text-[#151513] leading-snug">
                            {task.instruction}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                )}

                <CountdownPrompt
                  prompt={
                    promptState === 'running' && activeTask
                      ? `Task ${activeTaskIndex + 1} of ${tasks.length}: ${activeTask.instruction}`
                      : challenge.prompt
                  }
                  instruction={challenge.instruction}
                  secondsLeft={secondsLeft}
                  totalSeconds={challenge.durationSeconds}
                  state={promptState}
                  resultStatus={resultStatus}
                  resultMessage={resultMessage}
                  startDisabled={!hasLiveCameraAndMic || isStartingRecorder}
                  startLabel={
                    !hasLiveCameraAndMic
                      ? 'CAMERA REQUIRED'
                      : isStartingRecorder
                        ? 'STARTING CAMERA...'
                        : 'START COUNTDOWN'
                  }
                  startHint={
                    hasLiveCameraAndMic
                      ? undefined
                      : 'Enable camera & mic above to start this check.'
                  }
                  completeLabel={
                    hasMultipleTasks && activeTaskIndex < tasks.length - 1
                      ? `COMPLETE TASK ${activeTaskIndex + 1} → NEXT`
                      : tasks.length > 0
                        ? `COMPLETE TASK ${activeTaskIndex + 1} & VERIFY`
                        : 'COMPLETE & VERIFY'
                  }
                  onStart={() => void handleStartChallenge()}
                  onComplete={handleAdvanceOrComplete}
                  onRetry={() => void loadChallenge()}
                />
              </div>
            )}

            {recordedTimings.length > 0 && promptState !== 'ready' && promptState !== 'running' && (
              <div className="border border-[#d9d5c8] bg-[#f8f7f2] p-5 space-y-2">
                <p className="font-mono text-[11px] text-[#5a5850]">
                  CHALLENGE TIMESTAMPS SENT WITH VIDEO
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 font-mono text-xs text-[#151513] tabular-nums">
                  {recordedTimings.map((range, idx) => (
                    <div key={`timing-${idx}`} className="border border-[#e4e0d4] bg-white px-3 py-2 flex items-center justify-between gap-2">
                      <span className="text-[#5a5850]">
                        TASK 0{idx + 1}{tasks[idx]?.module ? ` · ${tasks[idx].module}` : ''}
                      </span>
                      <span className="font-semibold">
                        {formatSec(range.start_time)} – {formatSec(range.end_time)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {resultSignature && promptState === 'passed' && (
              <div className="border border-[#bbf7d0] bg-[#ecfdf3] p-5 space-y-2">
                <p className="font-mono text-[11px] text-[#15803d]">SIGNED VERIFICATION PROOF</p>
                <p className="font-mono text-xs text-[#151513] break-all">{resultSignature}</p>
              </div>
            )}

            {resultReasons.length > 0 && (
              <div className="border border-[#d9d5c8] bg-[#f8f7f2] p-5 space-y-2">
                <p className="font-mono text-[11px] text-[#5a5850]">API RESPONSE REASONS</p>
                <ul className="space-y-1 text-sm text-[#151513] list-disc list-inside">
                  {resultReasons.map((reason, idx) => (
                    <li key={`${reason}-${idx}`}>{reason}</li>
                  ))}
                </ul>
              </div>
            )}
              </>
            )}
          </div>

          <aside className="lg:col-span-3 p-6 sm:p-8 bg-[#f3f1ea] flex flex-col justify-between gap-8">
            <div className="space-y-4">
              <p className="font-mono text-[11px] text-[#5a5850]">02 / GUIDELINES</p>
              <ol className="space-y-3 text-xs text-[#4f4d46] leading-relaxed list-decimal list-inside">
                <li>Enable your camera and microphone — no check runs without a live camera.</li>
                <li>Tap Complete after each task so its exact start and end timestamp are sent with the video.</li>
                <li>VERIFY is shown only when the API returns VERIFY with a valid signature.</li>
              </ol>
            </div>

            <div className="pt-4 border-t border-[#d9d5c8] space-y-3">
              <p className="text-xs text-[#5a5850]">Prefer not to use camera or voice cues?</p>
              <Link
                to="/fallback"
                className="inline-flex w-full items-center justify-between border border-[#151513] bg-white px-4 py-2.5 text-xs font-semibold text-[#151513] hover:bg-[#151513] hover:text-[#f8f7f2] transition-colors"
              >
                <span>Use code fallback</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </aside>
        </div>
      </div>
    </EditorialPageShell>
  );
}
