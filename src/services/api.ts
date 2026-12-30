import type {
  AdminSessionsResponse,
  ApiMode,
  ApiVerdictVerifyResponse,
  ConsentRequestPayload,
  ConsentResponsePayload,
  ConsentWithdrawRequestPayload,
  ConsentWithdrawResponsePayload,
  FallbackInitResponse,
  FallbackVerifyResponse,
  LiveDetectionChunkResponse,
  LivenessChallenge,
  LivenessSubmissionResult,
  LivenessTaskTiming,
  MessageCheckPayload,
  MessageCheckResponse,
  VerdictVerifyRequest,
} from '../types/api';
import type { DemoScenarioId } from '../types/verdict';
import { mockApi } from './mockApi';

const DEFAULT_TIMEOUT_MS = 10_000;

function getApiBaseUrl(): string {
  return ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '').trim().replace(/\/$/, '');
}

async function fetchJson<T>(
  path: string,
  options: RequestInit = {},
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<T> {
  const baseUrl = getApiBaseUrl();
  if (!baseUrl) {
    throw new Error('Core API URL (VITE_API_BASE_URL) is not configured for Live API mode.');
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const isFormData = options.body instanceof FormData;
    const headers: HeadersInit = isFormData
      ? { ...(options.headers || {}) }
      : {
          'Content-Type': 'application/json',
          ...(options.headers || {}),
        };

    const res = await fetch(`${baseUrl}${path}`, {
      ...options,
      signal: controller.signal,
      headers,
    });

    if (!res.ok) {
      const errorText = await res.text().catch(() => '');
      let detail = errorText.trim();
      if (detail) {
        try {
          const parsed = JSON.parse(detail) as { detail?: unknown; message?: unknown };
          if (typeof parsed.detail === 'string') detail = parsed.detail;
          else if (typeof parsed.message === 'string') detail = parsed.message;
        } catch {
          // Keep raw error text
        }
      }
      throw new Error(
        detail
          ? `Verification API error (${res.status}): ${detail}`
          : `Verification API request failed with HTTP ${res.status}.`
      );
    }

    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('Request timed out while waiting for the verification API.');
    }
    throw err instanceof Error ? err : new Error('Unable to reach the verification API.');
  } finally {
    window.clearTimeout(timeout);
  }
}

export const apiService = {
  hasLiveEndpoint(): boolean {
    return Boolean(getApiBaseUrl());
  },

  async submitConsent(mode: ApiMode, payload: ConsentRequestPayload): Promise<ConsentResponsePayload> {
    if (mode === 'mock') return mockApi.recordConsent(payload);
    const res = await fetchJson<Partial<ConsentResponsePayload> & {
      consentId: string;
      sessionId: string;
      decision: 'accepted' | 'declined';
      recordedAt: string;
      fallbackRequired: boolean;
    }>('/consent', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    return {
      ...res,
      noticeVersion: res.noticeVersion ?? payload.noticeVersion,
    };
  },

  async withdrawConsent(
    mode: ApiMode,
    payload: ConsentWithdrawRequestPayload
  ): Promise<ConsentWithdrawResponsePayload> {
    if (mode === 'mock') return mockApi.withdrawConsent(payload);
    const params = new URLSearchParams({
      session_id: payload.sessionId,
      notice_version: payload.noticeVersion,
    });
    const res = await fetchJson<
      Partial<ConsentWithdrawResponsePayload> & {
        session_id?: string;
        status?: string;
        records_deleted?: boolean;
      }
    >(`/consent/withdraw?${params.toString()}`, {
      method: 'POST',
    });
    const deleted = res.records_deleted ? 1 : 0;
    return {
      consentId: res.consentId ?? payload.consentId ?? '',
      sessionId: res.sessionId ?? res.session_id ?? payload.sessionId,
      decision: 'withdrawn',
      noticeVersion: res.noticeVersion ?? payload.noticeVersion,
      withdrawnAt: res.withdrawnAt ?? new Date().toISOString(),
      deletedRecords: res.deletedRecords ?? {
        sessions: deleted,
        logs: deleted,
        challenges: deleted,
        verdicts: deleted,
      },
      demoMode: res.demoMode ?? false,
    };
  },

  async sendDetectionChunk(
    mode: ApiMode,
    sessionId: string,
    step: number,
    scenario: DemoScenarioId
  ): Promise<LiveDetectionChunkResponse> {
    if (mode === 'mock') return mockApi.sendLiveChunk(sessionId, step, scenario);
    return fetchJson<LiveDetectionChunkResponse>(`/detect/${encodeURIComponent(sessionId)}`, {
      method: 'POST',
      body: JSON.stringify({ step, scenario }),
    });
  },

  async getLivenessChallenge(mode: ApiMode, sessionId: string): Promise<LivenessChallenge> {
    if (mode === 'mock') return mockApi.fetchLivenessChallenge(sessionId);
    return fetchJson<LivenessChallenge>(
      `/liveness/challenge?sessionId=${encodeURIComponent(sessionId)}`,
      {
        method: 'GET',
      },
      30_000
    );
  },

  async submitLivenessResponse(
    mode: ApiMode,
    challengeId: string,
    demoOutcome: 'complete' | 'timeout' | 'review' = 'complete',
    options?: {
      videoBlob?: Blob | null;
      timings?: LivenessTaskTiming[];
    }
  ): Promise<LivenessSubmissionResult> {
    if (mode === 'mock') return mockApi.submitLivenessChallenge(challengeId, demoOutcome);
    const formData = new FormData();
    if (options?.videoBlob && options.videoBlob.size > 0) {
      const mimeType = options.videoBlob.type || 'video/webm';
      const extension = mimeType.includes('mp4') ? 'mp4' : 'webm';
      formData.append('video', options.videoBlob, `liveness.${extension}`);
    }
    if (options?.timings && options.timings.length > 0) {
      const normalizedTimings: LivenessTaskTiming[] = options.timings.map((t) => {
        const start = Math.max(0, Math.round(t.start_time * 100) / 100);
        const end = Math.max(start + 0.1, Math.round(t.end_time * 100) / 100);
        return { start_time: start, end_time: end };
      });
      formData.append('timings', JSON.stringify(normalizedTimings));
    }
    return fetchJson<LivenessSubmissionResult>(
      `/liveness/${encodeURIComponent(challengeId)}/verify`,
      {
        method: 'POST',
        body: formData,
      },
      120_000
    );
  },

  async initNonBiometricFallback(mode: ApiMode, sessionId: string): Promise<FallbackInitResponse> {
    if (mode === 'mock') return mockApi.initFallback(sessionId);
    return fetchJson<FallbackInitResponse>('/fallback/init', {
      method: 'POST',
      body: JSON.stringify({ sessionId }),
    });
  },

  async verifyFallbackCode(
    mode: ApiMode,
    fallbackId: string,
    sessionId: string,
    code: string
  ): Promise<FallbackVerifyResponse> {
    if (mode === 'mock') return mockApi.verifyFallbackCode(fallbackId, sessionId, code);
    return fetchJson<FallbackVerifyResponse>('/fallback/verify', {
      method: 'POST',
      body: JSON.stringify({ fallbackId, sessionId, code }),
    });
  },

  async checkMessage(mode: ApiMode, payload: MessageCheckPayload): Promise<MessageCheckResponse> {
    if (mode === 'mock') return mockApi.checkMessage(payload);
    return fetchJson<MessageCheckResponse>('/check/message', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async verifyVerdict(mode: ApiMode, req: VerdictVerifyRequest): Promise<ApiVerdictVerifyResponse> {
    if (mode === 'mock') return mockApi.verifyVerdict(req);
    return fetchJson<ApiVerdictVerifyResponse>('/verdict/verify', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  },

  async listAdminSessions(mode: ApiMode): Promise<AdminSessionsResponse> {
    if (mode === 'mock') return mockApi.listSessions();
    return fetchJson<AdminSessionsResponse>('/verdict', {
      method: 'GET',
    });
  },
};
