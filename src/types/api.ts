import type { DemoScenarioId, RiskLevel, SignedVerdict, VerdictStatus, VerdictValidationResult } from './verdict';
import type { DetectionSignalEvent, VerificationSessionRecord } from './session';

export type ApiMode = 'mock' | 'live';

export interface ConsentRequestPayload {
  decision: 'accepted' | 'declined';
  scenario?: DemoScenarioId;
  sessionId?: string;
  noticeVersion: string;
}

export interface ConsentResponsePayload {
  consentId: string;
  sessionId: string;
  decision: 'accepted' | 'declined';
  noticeVersion: string;
  recordedAt: string;
  fallbackRequired: boolean;
  demoMode?: boolean;
}

export interface ConsentWithdrawRequestPayload {
  sessionId: string;
  consentId?: string | null;
  noticeVersion: string;
}

export interface ConsentWithdrawResponsePayload {
  consentId: string;
  sessionId: string;
  decision: 'withdrawn';
  noticeVersion: string;
  withdrawnAt: string;
  deletedRecords: {
    sessions: number;
    logs: number;
    challenges: number;
    verdicts: number;
  };
  demoMode?: boolean;
}

export interface LiveDetectionChunkResponse {
  sessionId: string;
  status: VerdictStatus;
  progress: number;
  alert?: {
    signal: string;
    message: string;
    severity: 'info' | 'warning' | 'critical';
  };
  reasons: string[];
  timestamp: string;
  completed?: boolean;
  signedVerdict?: SignedVerdict;
  demoMode?: boolean;
}

export interface LivenessTask {
  module: string;
  task: string;
  instruction: string;
}

export interface LivenessTaskTiming {
  start_time: number;
  end_time: number;
}

export interface LivenessChallenge {
  challengeId: string;
  sessionId: string;
  prompt: string;
  instruction: string;
  tasks?: LivenessTask[];
  durationSeconds: number;
  issuedAt: string;
  expiresAt: string;
  demoMode?: boolean;
}

export interface LivenessSubmissionResult {
  challengeId: string;
  passed: boolean;
  status: VerdictStatus;
  message: string;
  reasons: string[];
  checkedAt: string;
  signature?: string;
  token?: string;
  signedVerdict?: SignedVerdict;
  demoMode?: boolean;
}

export interface FallbackInitResponse {
  fallbackId: string;
  sessionId: string;
  methodName: string;
  instructions: string;
  destinationHint: string;
  expiresInSeconds: number;
  demoCodeHint?: string;
  demoMode?: boolean;
}

export interface FallbackVerifyResponse {
  fallbackId: string;
  sessionId: string;
  status: VerdictStatus;
  verified: boolean;
  message: string;
  reasons: string[];
  signedVerdict?: SignedVerdict;
  demoMode?: boolean;
}

export interface MessageCheckPayload {
  text?: string;
  url?: string;
  fileName?: string;
  fileType?: string;
  fileSizeBytes?: number;
}

export interface MessageCheckResponse {
  checkId: string;
  status: VerdictStatus;
  riskLevel: RiskLevel;
  headline: string;
  reasons: string[];
  signals: Array<{
    name: string;
    detail: string;
    severity: 'info' | 'warning' | 'critical';
  }>;
  checkedAt: string;
  signedVerdict?: SignedVerdict;
  demoMode?: boolean;
}

export interface AdminSessionsResponse {
  sessions: VerificationSessionRecord[];
  recentLogs: DetectionSignalEvent[];
  fetchedAt: string;
  demoMode?: boolean;
}

export interface VerdictVerifyRequest {
  token: string;
}

export type ApiVerdictVerifyResponse = VerdictValidationResult;

export interface WsVerificationMessage {
  type: 'status_update' | 'alert' | 'progress' | 'final_verdict' | 'heartbeat';
  sessionId: string;
  timestamp: string;
  status?: VerdictStatus;
  progress?: number;
  signal?: string;
  message?: string;
  severity?: 'info' | 'warning' | 'critical';
  reasons?: string[];
  verdict?: SignedVerdict;
}
