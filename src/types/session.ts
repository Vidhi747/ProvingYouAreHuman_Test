import type { DemoScenarioId, RiskLevel, VerdictStatus, VerificationMethod } from './verdict';

export type SessionLifecycleStatus =
  | 'awaiting_consent'
  | 'in_progress'
  | 'completed'
  | 'fallback_completed'
  | 'expired'
  | 'failed';

export interface DetectionSignalEvent {
  id: string;
  sessionId: string;
  timestamp: string;
  signal: string;
  message: string;
  status: VerdictStatus;
  severity: 'info' | 'warning' | 'critical';
  channel: 'video' | 'audio' | 'liveness' | 'message';
}

export interface VerificationSessionRecord {
  sessionId: string;
  createdAt: string;
  updatedAt: string;
  verdict: VerdictStatus;
  riskLevel: RiskLevel;
  reasons: string[];
  status: SessionLifecycleStatus;
  method: VerificationMethod;
  scenario: DemoScenarioId;
  durationSeconds: number;
  verdictId: string;
  signedToken: string;
  participantLabel: string;
  channelLabel: string;
  demoMode?: boolean;
}

export interface ScenarioScript {
  id: DemoScenarioId;
  title: string;
  shortTitle: string;
  audience: string;
  description: string;
  expectedOutcome: VerdictStatus;
  riskLevel: RiskLevel;
  sampleSignalMessage: string;
  sampleContext: string;
  steps: string[];
}
