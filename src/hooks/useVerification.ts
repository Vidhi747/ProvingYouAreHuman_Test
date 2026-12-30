import { useCallback, useEffect, useRef, useState } from 'react';
import type { ApiMode, WsVerificationMessage } from '../types/api';
import type { DemoScenarioId, SignedVerdict, VerdictStatus } from '../types/verdict';
import { apiService } from '../services/api';
import { useWebSocket } from './useWebSocket';

export type VerificationRunState = 'idle' | 'checking' | 'completed' | 'error' | 'timeout';

export interface ActiveAlert {
  signal: string;
  message: string;
  severity: 'info' | 'warning' | 'critical';
  timestamp: string;
}

export function useVerification(apiMode: ApiMode, sessionId: string, scenario: DemoScenarioId) {
  const { connectionState, wsError, connect, disconnect } = useWebSocket();
  const [runState, setRunState] = useState<VerificationRunState>('idle');
  const [status, setStatus] = useState<VerdictStatus>('VERIFY');
  const [progress, setProgress] = useState(0);
  const [activeAlert, setActiveAlert] = useState<ActiveAlert | null>(null);
  const [reasons, setReasons] = useState<string[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [signedVerdict, setSignedVerdict] = useState<SignedVerdict | null>(null);
  const [eventLog, setEventLog] = useState<Array<{ id: string; time: string; text: string; status: VerdictStatus }>>([]);

  const intervalRef = useRef<number | null>(null);
  const stepRef = useRef(0);
  const runIdRef = useRef(0);

  const clearTimers = useCallback(() => {
    if (intervalRef.current !== null) {
      window.clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  const stopSession = useCallback(() => {
    runIdRef.current += 1;
    clearTimers();
    disconnect();
  }, [clearTimers, disconnect]);

  const resetSession = useCallback(() => {
    runIdRef.current += 1;
    clearTimers();
    disconnect();
    stepRef.current = 0;
    setRunState('idle');
    setStatus('VERIFY');
    setProgress(0);
    setActiveAlert(null);
    setReasons([]);
    setErrorMessage(null);
    setSignedVerdict(null);
    setEventLog([]);
  }, [clearTimers, disconnect]);

  const handleWsMessage = useCallback((msg: WsVerificationMessage) => {
    if (msg.status) setStatus(msg.status);
    if (typeof msg.progress === 'number') {
      setProgress((prev) => Math.max(prev, msg.progress ?? prev));
    }
    if (msg.reasons && msg.reasons.length > 0) {
      setReasons(msg.reasons);
    }
    if (msg.type === 'alert' && msg.signal && msg.message) {
      setActiveAlert({
        signal: msg.signal,
        message: msg.message,
        severity: msg.severity ?? 'warning',
        timestamp: msg.timestamp,
      });
    }
    if (msg.message) {
      setEventLog((prev) => [
        {
          id: `${msg.timestamp}-${prev.length}`,
          time: msg.timestamp,
          text: msg.message ?? '',
          status: msg.status ?? 'VERIFY',
        },
        ...prev,
      ].slice(0, 8));
    }
    if (msg.verdict) {
      setSignedVerdict(msg.verdict);
      setRunState('completed');
    }
  }, []);

  const startSession = useCallback(async () => {
    const activeRunId = runIdRef.current + 1;
    runIdRef.current = activeRunId;
    clearTimers();
    stepRef.current = 0;
    setRunState('checking');
    setStatus('VERIFY');
    setProgress(8);
    setActiveAlert(null);
    setReasons(['Starting live stream verification session...']);
    setErrorMessage(null);
    setSignedVerdict(null);
    setEventLog([]);

    connect(apiMode, sessionId, scenario, handleWsMessage);

    const runChunk = async (): Promise<boolean> => {
      if (runIdRef.current !== activeRunId) return false;
      stepRef.current += 1;
      try {
        const res = await apiService.sendDetectionChunk(apiMode, sessionId, stepRef.current, scenario);
        if (runIdRef.current !== activeRunId) return false;
        setStatus(res.status);
        setProgress(res.progress);
        setReasons(res.reasons);
        if (res.alert) {
          setActiveAlert({
            ...res.alert,
            timestamp: res.timestamp,
          });
        }
        setEventLog((prev) => [
          {
            id: `chk-${stepRef.current}-${res.timestamp}`,
            time: res.timestamp,
            text: res.alert ? `${res.alert.signal}: ${res.alert.message}` : res.reasons[0] ?? 'Stream check active.',
            status: res.status,
          },
          ...prev,
        ].slice(0, 8));

        if (res.completed) {
          runIdRef.current += 1;
          clearTimers();
          if (res.signedVerdict) setSignedVerdict(res.signedVerdict);
          setRunState('completed');
          disconnect();
          return false;
        }
        return true;
      } catch (err) {
        if (runIdRef.current !== activeRunId) return false;
        runIdRef.current += 1;
        clearTimers();
        disconnect();
        const message = err instanceof Error ? err.message : 'Unable to reach the detection API.';
        setErrorMessage(message);
        setRunState(message.toLowerCase().includes('timed out') ? 'timeout' : 'error');
        return false;
      }
    };

    const shouldContinue = await runChunk();
    if (!shouldContinue || runIdRef.current !== activeRunId) return;
    intervalRef.current = window.setInterval(() => {
      void runChunk();
    }, 1850);
  }, [apiMode, clearTimers, connect, disconnect, handleWsMessage, scenario, sessionId]);

  useEffect(() => {
    return () => {
      clearTimers();
      disconnect();
    };
  }, [clearTimers, disconnect]);

  return {
    runState,
    status,
    progress,
    activeAlert,
    reasons,
    errorMessage: errorMessage ?? wsError,
    signedVerdict,
    eventLog,
    connectionState,
    startSession,
    stopSession,
    resetSession,
  };
}
