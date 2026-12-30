export type VerdictStatus = 'VERIFY' | 'REVIEW' | 'REJECT';

export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH';

export type VerificationMethod = 'live_call' | 'liveness_challenge' | 'non_biometric_code' | 'message_check' | 'image_check';

export type DemoScenarioId = 'finance' | 'hiring' | 'helpdesk';

export interface SignedVerdict {
  verdictId: string;
  sessionId: string;
  status: VerdictStatus;
  riskLevel: RiskLevel;
  reasons: string[];
  issuedAt: string;
  expiresAt: string;
  method: VerificationMethod;
  signature: string;
  issuer: string;
  token: string;
  scenario?: DemoScenarioId;
  demoMode?: boolean;
}

export type VerdictValidationOutcome =
  | 'VALID'
  | 'INVALID_SIGNATURE'
  | 'EXPIRED'
  | 'UNAVAILABLE';

export interface VerdictValidationResult {
  outcome: VerdictValidationOutcome;
  message: string;
  verdict?: {
    verdictId: string;
    sessionId: string;
    status: VerdictStatus;
    riskLevel: RiskLevel;
    reasons: string[];
    issuedAt: string;
    expiresAt: string;
    method: VerificationMethod;
    issuer: string;
  };
  checkedAt: string;
  demoMode?: boolean;
}
