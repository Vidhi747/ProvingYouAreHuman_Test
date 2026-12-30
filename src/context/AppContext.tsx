import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';
import type { ApiMode } from '../types/api';
import type { DemoScenarioId, SignedVerdict } from '../types/verdict';

export const CONSENT_NOTICE_VERSION = '2026-01-draft';

export type ConsentDecisionState = 'none' | 'accepted' | 'declined' | 'withdrawn';

interface AppContextValue {
  apiMode: ApiMode;
  setApiMode: (mode: ApiMode) => void;
  consentDecision: ConsentDecisionState;
  consentId: string | null;
  consentNoticeVersion: string | null;
  consentUpdatedAt: string | null;
  activeSessionId: string;
  activeScenario: DemoScenarioId;
  setActiveScenario: (scenario: DemoScenarioId) => void;
  recordConsentState: (
    decision: 'accepted' | 'declined',
    sessionId: string,
    consentId: string,
    noticeVersion?: string,
    recordedAt?: string
  ) => void;
  withdrawConsentState: (consentId?: string, withdrawnAt?: string) => void;
  resetConsent: () => void;
  latestVerdict: SignedVerdict | null;
  setLatestVerdict: (verdict: SignedVerdict | null) => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

function getConfiguredDefaultMode(): ApiMode {
  const raw = import.meta.env.VITE_DEFAULT_API_MODE as string | undefined;
  const normalized = raw?.trim().replace(/^['"]|['"]$/g, '').toLowerCase();
  return normalized === 'live' ? 'live' : 'mock';
}

function getInitialMode(): ApiMode {
  const defaultMode = getConfiguredDefaultMode();
  if (defaultMode === 'live') {
    // Clear any stale saved Demo toggle so VITE_DEFAULT_API_MODE=live always starts in live mode.
    try {
      window.localStorage.removeItem('pyah_api_mode');
      window.localStorage.removeItem('pyah_api_mode_explicit');
    } catch {
      // Ignore storage errors
    }
    return 'live';
  }
  try {
    const explicit = window.localStorage.getItem('pyah_api_mode_explicit') === 'true';
    const saved = window.localStorage.getItem('pyah_api_mode');
    if (explicit && (saved === 'live' || saved === 'mock')) return saved;
  } catch {
    // Ignore storage errors
  }
  return defaultMode;
}

function createInitialSessionId(): string {
  return `SES-${Math.random().toString(36).slice(2, 6).toUpperCase()}-LIVE`;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [apiMode, setApiModeState] = useState<ApiMode>(getInitialMode);
  const [consentDecision, setConsentDecision] = useState<ConsentDecisionState>('none');
  const [consentId, setConsentId] = useState<string | null>(null);
  const [consentNoticeVersion, setConsentNoticeVersion] = useState<string | null>(null);
  const [consentUpdatedAt, setConsentUpdatedAt] = useState<string | null>(null);
  const [activeSessionId, setActiveSessionId] = useState<string>(createInitialSessionId);
  const [activeScenario, setActiveScenario] = useState<DemoScenarioId>('hiring');
  const [latestVerdict, setLatestVerdict] = useState<SignedVerdict | null>(null);

  const setApiMode = useCallback((mode: ApiMode) => {
    setApiModeState(mode);
    try {
      if (getConfiguredDefaultMode() === 'live') {
        // Keep temporary mode switches in memory so reloads/deploys always honor VITE_DEFAULT_API_MODE=live.
        window.localStorage.removeItem('pyah_api_mode');
        window.localStorage.removeItem('pyah_api_mode_explicit');
      } else {
        window.localStorage.setItem('pyah_api_mode', mode);
        window.localStorage.setItem('pyah_api_mode_explicit', 'true');
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const recordConsentState = useCallback(
    (
      decision: 'accepted' | 'declined',
      sessionId: string,
      newConsentId: string,
      noticeVersion = CONSENT_NOTICE_VERSION,
      recordedAt = new Date().toISOString()
    ) => {
      setConsentDecision(decision);
      setActiveSessionId(sessionId);
      setConsentId(newConsentId);
      setConsentNoticeVersion(noticeVersion);
      setConsentUpdatedAt(recordedAt);
      if (decision === 'declined') {
        setLatestVerdict(null);
      }
    },
    []
  );

  const withdrawConsentState = useCallback(
    (newConsentId?: string, withdrawnAt = new Date().toISOString()) => {
      setConsentDecision('withdrawn');
      if (newConsentId) setConsentId(newConsentId);
      setConsentNoticeVersion(CONSENT_NOTICE_VERSION);
      setConsentUpdatedAt(withdrawnAt);
      // Clear any associated in-memory verdict immediately on withdrawal
      setLatestVerdict(null);
    },
    []
  );

  const resetConsent = useCallback(() => {
    setConsentDecision('none');
    setConsentId(null);
    setConsentNoticeVersion(null);
    setConsentUpdatedAt(null);
    setActiveSessionId(createInitialSessionId());
    setLatestVerdict(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        apiMode,
        setApiMode,
        consentDecision,
        consentId,
        consentNoticeVersion,
        consentUpdatedAt,
        activeSessionId,
        activeScenario,
        setActiveScenario,
        recordConsentState,
        withdrawConsentState,
        resetConsent,
        latestVerdict,
        setLatestVerdict,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error('useAppContext must be used inside AppProvider');
  }
  return ctx;
}
