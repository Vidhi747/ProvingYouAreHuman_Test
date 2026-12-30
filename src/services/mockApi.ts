import type {
  AdminSessionsResponse,
  ConsentRequestPayload,
  ConsentResponsePayload,
  ConsentWithdrawRequestPayload,
  ConsentWithdrawResponsePayload,
  FallbackInitResponse,
  FallbackVerifyResponse,
  LiveDetectionChunkResponse,
  LivenessChallenge,
  LivenessSubmissionResult,
  MessageCheckPayload,
  MessageCheckResponse,
  VerdictVerifyRequest,
  WsVerificationMessage,
} from '../types/api';
import type { DemoScenarioId, RiskLevel, SignedVerdict, VerdictStatus, VerdictValidationResult } from '../types/verdict';
import type { DetectionSignalEvent, VerificationSessionRecord } from '../types/session';

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const makeId = (prefix: string) =>
  `${prefix}-${Math.random().toString(36).slice(2, 6).toUpperCase()}-${Date.now().toString(36).slice(-4).toUpperCase()}`;

function createSignedToken(verdict: Omit<SignedVerdict, 'token' | 'signature'>): SignedVerdict {
  const payload = btoa(
    JSON.stringify({
      vid: verdict.verdictId,
      sid: verdict.sessionId,
      st: verdict.status,
      rk: verdict.riskLevel,
      rs: verdict.reasons,
      iat: verdict.issuedAt,
      exp: verdict.expiresAt,
      mth: verdict.method,
      iss: verdict.issuer,
    })
  );
  const sigSeed = `${verdict.verdictId}:${verdict.status}:${verdict.issuedAt}`;
  let hash = 2166136261;
  for (let i = 0; i < sigSeed.length; i++) {
    hash ^= sigSeed.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const signature = `ed25519_demo_${Math.abs(hash).toString(16).padStart(8, '0')}`;
  return {
    ...verdict,
    signature,
    token: `pyah.v1.${payload}.${signature}`,
  };
}

const now = Date.now();
const minsAgo = (m: number) => new Date(now - m * 60_000).toISOString();
const hoursAgo = (h: number) => new Date(now - h * 3_600_000).toISOString();

const INITIAL_SESSIONS: VerificationSessionRecord[] = [
  {
    sessionId: 'SES-9482-FIN',
    createdAt: minsAgo(4),
    updatedAt: minsAgo(3),
    verdict: 'REJECT',
    riskLevel: 'HIGH',
    reasons: ['Lip movements do not match the audio.', 'Unusual audio pattern detected.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'finance',
    durationSeconds: 38,
    verdictId: 'VRD-8812-A',
    signedToken: '',
    participantLabel: 'External vendor finance desk',
    channelLabel: 'Treasury video call',
    demoMode: true,
  },
  {
    sessionId: 'SES-9481-HR',
    createdAt: minsAgo(11),
    updatedAt: minsAgo(10),
    verdict: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['Natural facial motion and audio alignment observed.', 'Liveness prompt completed within countdown.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'hiring',
    durationSeconds: 44,
    verdictId: 'VRD-8811-B',
    signedToken: '',
    participantLabel: 'Senior backend finalist',
    channelLabel: 'Interview room 4',
    demoMode: true,
  },
  {
    sessionId: 'SES-9480-IT',
    createdAt: minsAgo(19),
    updatedAt: minsAgo(17),
    verdict: 'REVIEW',
    riskLevel: 'MEDIUM',
    reasons: ['Unusual audio pattern detected.', 'Verification requires additional review.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'helpdesk',
    durationSeconds: 52,
    verdictId: 'VRD-8810-C',
    signedToken: '',
    participantLabel: 'Remote branch contractor',
    channelLabel: 'MFA reset hotline',
    demoMode: true,
  },
  {
    sessionId: 'SES-9479-HR',
    createdAt: minsAgo(32),
    updatedAt: minsAgo(30),
    verdict: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['One-time non-biometric verification code accepted.'],
    status: 'fallback_completed',
    method: 'non_biometric_code',
    scenario: 'hiring',
    durationSeconds: 26,
    verdictId: 'VRD-8809-D',
    signedToken: '',
    participantLabel: 'Product design candidate',
    channelLabel: 'Fallback code route',
    demoMode: true,
  },
  {
    sessionId: 'SES-9478-FIN',
    createdAt: minsAgo(47),
    updatedAt: minsAgo(46),
    verdict: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['Consistent lip-sync and ambient audio profile.', 'Randomized liveness prompt passed.'],
    status: 'completed',
    method: 'liveness_challenge',
    scenario: 'finance',
    durationSeconds: 31,
    verdictId: 'VRD-8808-E',
    signedToken: '',
    participantLabel: 'Regional controller',
    channelLabel: 'Wire approval bridge',
    demoMode: true,
  },
  {
    sessionId: 'SES-9477-IT',
    createdAt: hoursAgo(2),
    updatedAt: hoursAgo(2),
    verdict: 'REJECT',
    riskLevel: 'HIGH',
    reasons: ['Suspicious link domain impersonates internal portal.', 'Urgency language pattern flagged by screening service.'],
    status: 'completed',
    method: 'message_check',
    scenario: 'helpdesk',
    durationSeconds: 4,
    verdictId: 'VRD-8807-F',
    signedToken: '',
    participantLabel: 'Inbound support message',
    channelLabel: 'Message check portal',
    demoMode: true,
  },
  {
    sessionId: 'SES-9476-FIN',
    createdAt: hoursAgo(3),
    updatedAt: hoursAgo(3),
    verdict: 'REVIEW',
    riskLevel: 'MEDIUM',
    reasons: ['Low lighting reduced facial landmark certainty.', 'Verification requires additional review.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'finance',
    durationSeconds: 61,
    verdictId: 'VRD-8806-G',
    signedToken: '',
    participantLabel: 'Partner billing contact',
    channelLabel: 'Invoice verification call',
    demoMode: true,
  },
  {
    sessionId: 'SES-9475-HR',
    createdAt: hoursAgo(5),
    updatedAt: hoursAgo(5),
    verdict: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['Live video stream remained consistent across session.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'hiring',
    durationSeconds: 49,
    verdictId: 'VRD-8805-H',
    signedToken: '',
    participantLabel: 'Security analyst candidate',
    channelLabel: 'Technical screen',
    demoMode: true,
  },
  {
    sessionId: 'SES-9474-IT',
    createdAt: hoursAgo(8),
    updatedAt: hoursAgo(8),
    verdict: 'REVIEW',
    riskLevel: 'MEDIUM',
    reasons: ['Liveness challenge expired before submission.', 'Caller invited to retry challenge.'],
    status: 'expired',
    method: 'liveness_challenge',
    scenario: 'helpdesk',
    durationSeconds: 20,
    verdictId: 'VRD-8804-I',
    signedToken: '',
    participantLabel: 'Field sales representative',
    channelLabel: 'Device unlock queue',
    demoMode: true,
  },
  {
    sessionId: 'SES-9473-FIN',
    createdAt: hoursAgo(14),
    updatedAt: hoursAgo(14),
    verdict: 'REJECT',
    riskLevel: 'HIGH',
    reasons: ['Frame interpolation artifacts detected near jaw line.', 'Lip movements do not match the audio.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'finance',
    durationSeconds: 27,
    verdictId: 'VRD-8803-J',
    signedToken: '',
    participantLabel: 'Unverified executive caller',
    channelLabel: 'Treasury video call',
    demoMode: true,
  },
  {
    sessionId: 'SES-9472-HR',
    createdAt: hoursAgo(26),
    updatedAt: hoursAgo(26),
    verdict: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['Natural speech rhythm and micro-motion verified.'],
    status: 'completed',
    method: 'live_call',
    scenario: 'hiring',
    durationSeconds: 39,
    verdictId: 'VRD-8802-K',
    signedToken: '',
    participantLabel: 'Frontend architect finalist',
    channelLabel: 'Panel interview',
    demoMode: true,
  },
  {
    sessionId: 'SES-9471-IT',
    createdAt: hoursAgo(40),
    updatedAt: hoursAgo(40),
    verdict: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['One-time code fallback verified without biometrics.'],
    status: 'fallback_completed',
    method: 'non_biometric_code',
    scenario: 'helpdesk',
    durationSeconds: 18,
    verdictId: 'VRD-8801-L',
    signedToken: '',
    participantLabel: 'Remote support specialist',
    channelLabel: 'Fallback code route',
    demoMode: true,
  },
];

// Populate signed demo tokens for every sample session
const seededSessions: VerificationSessionRecord[] = INITIAL_SESSIONS.map((s) => {
  const signed = createSignedToken({
    verdictId: s.verdictId,
    sessionId: s.sessionId,
    status: s.verdict,
    riskLevel: s.riskLevel,
    reasons: s.reasons,
    issuedAt: s.updatedAt,
    expiresAt: new Date(new Date(s.updatedAt).getTime() + 24 * 3_600_000).toISOString(),
    method: s.method,
    issuer: 'Proving You Are Human (Demo Issuer)',
    scenario: s.scenario,
    demoMode: true,
  });
  return { ...s, signedToken: signed.token };
});

const seededLogs: DetectionSignalEvent[] = [
  {
    id: 'LOG-101',
    sessionId: 'SES-9482-FIN',
    timestamp: minsAgo(3),
    signal: 'Lip-sync coherence',
    message: 'Lip movements do not match the audio.',
    status: 'REJECT',
    severity: 'critical',
    channel: 'video',
  },
  {
    id: 'LOG-102',
    sessionId: 'SES-9482-FIN',
    timestamp: minsAgo(4),
    signal: 'Vocal cadence',
    message: 'Unusual audio pattern detected.',
    status: 'REVIEW',
    severity: 'warning',
    channel: 'audio',
  },
  {
    id: 'LOG-103',
    sessionId: 'SES-9481-HR',
    timestamp: minsAgo(10),
    signal: 'Challenge liveness',
    message: 'Liveness prompt completed within countdown.',
    status: 'VERIFY',
    severity: 'info',
    channel: 'liveness',
  },
  {
    id: 'LOG-104',
    sessionId: 'SES-9480-IT',
    timestamp: minsAgo(17),
    signal: 'Vocal cadence',
    message: 'Unusual audio pattern detected.',
    status: 'REVIEW',
    severity: 'warning',
    channel: 'audio',
  },
  {
    id: 'LOG-105',
    sessionId: 'SES-9477-IT',
    timestamp: hoursAgo(2),
    signal: 'Domain screening',
    message: 'Suspicious link domain impersonates internal portal.',
    status: 'REJECT',
    severity: 'critical',
    channel: 'message',
  },
  {
    id: 'LOG-106',
    sessionId: 'SES-9476-FIN',
    timestamp: hoursAgo(3),
    signal: 'Frame integrity',
    message: 'Low lighting reduced facial landmark certainty.',
    status: 'REVIEW',
    severity: 'warning',
    channel: 'video',
  },
  {
    id: 'LOG-107',
    sessionId: 'SES-9473-FIN',
    timestamp: hoursAgo(14),
    signal: 'Frame integrity',
    message: 'Frame interpolation artifacts detected near jaw line.',
    status: 'REJECT',
    severity: 'critical',
    channel: 'video',
  },
];

// In-memory store only (never localStorage or sessionStorage)
let mockSessions: VerificationSessionRecord[] = [...seededSessions];
let mockLogs: DetectionSignalEvent[] = [...seededLogs];
let mockConsentRecords: Array<{
  consentId: string;
  sessionId: string;
  decision: 'accepted' | 'declined' | 'withdrawn';
  noticeVersion: string;
  recordedAt: string;
}> = [];

const MOCK_CHALLENGE_POOL: Array<{ prompt: string; instruction: string; durationSeconds: number }> = [
  {
    prompt: 'Slowly turn your head to the left, then look back at the camera.',
    instruction: 'Keep your face within the frame and move naturally at your own pace until the timer completes.',
    durationSeconds: 12,
  },
  {
    prompt: 'Say the three digits 7 — 4 — 2 clearly out loud.',
    instruction: 'Speak in your normal voice near your microphone while facing the camera.',
    durationSeconds: 10,
  },
  {
    prompt: 'Hold three fingers up near your shoulder for two seconds.',
    instruction: 'Keep your hand clearly visible next to your face without covering your eyes.',
    durationSeconds: 12,
  },
  {
    prompt: 'Blink twice and nod once toward the lens.',
    instruction: 'Stay centered in steady light so the live check can confirm natural motion.',
    durationSeconds: 10,
  },
];

export const SAMPLE_DEMO_TOKENS = {
  validVerify: seededSessions[1].signedToken,
  validReject: seededSessions[0].signedToken,
  expired: createSignedToken({
    verdictId: 'VRD-7102-EXP',
    sessionId: 'SES-8102-HR',
    status: 'VERIFY',
    riskLevel: 'LOW',
    reasons: ['Live video and audio signals aligned during check.'],
    issuedAt: new Date(Date.now() - 48 * 3_600_000).toISOString(),
    expiresAt: new Date(Date.now() - 2 * 3_600_000).toISOString(),
    method: 'live_call',
    issuer: 'Proving You Are Human (Demo Issuer)',
    demoMode: true,
  }).token,
  tampered: `${seededSessions[1].signedToken.slice(0, -6)}XXXXXX`,
};

export function getDemoSeedSessions(): VerificationSessionRecord[] {
  return [...mockSessions];
}

export const mockApi = {
  async recordConsent(payload: ConsentRequestPayload): Promise<ConsentResponsePayload> {
    await sleep(320);
    const sessionId = payload.sessionId || makeId('SES');
    const consentId = makeId('CNS');
    const recordedAt = new Date().toISOString();
    mockConsentRecords = [
      ...mockConsentRecords.filter((rec) => rec.sessionId !== sessionId),
      {
        consentId,
        sessionId,
        decision: payload.decision,
        noticeVersion: payload.noticeVersion,
        recordedAt,
      },
    ];
    return {
      consentId,
      sessionId,
      decision: payload.decision,
      noticeVersion: payload.noticeVersion,
      recordedAt,
      fallbackRequired: payload.decision === 'declined',
      demoMode: true,
    };
  },

  async withdrawConsent(
    payload: ConsentWithdrawRequestPayload
  ): Promise<ConsentWithdrawResponsePayload> {
    await sleep(220);
    const beforeSessions = mockSessions.length;
    const beforeLogs = mockLogs.length;
    mockSessions = mockSessions.filter((s) => s.sessionId !== payload.sessionId);
    mockLogs = mockLogs.filter((l) => l.sessionId !== payload.sessionId);
    const deletedSessions = beforeSessions - mockSessions.length;
    const deletedLogs = beforeLogs - mockLogs.length;
    const consentId = payload.consentId || makeId('CNS');
    const withdrawnAt = new Date().toISOString();
    // Retain only the minimal consent record needed to document withdrawal
    mockConsentRecords = [
      ...mockConsentRecords.filter((rec) => rec.sessionId !== payload.sessionId),
      {
        consentId,
        sessionId: payload.sessionId,
        decision: 'withdrawn',
        noticeVersion: payload.noticeVersion,
        recordedAt: withdrawnAt,
      },
    ];
    return {
      consentId,
      sessionId: payload.sessionId,
      decision: 'withdrawn',
      noticeVersion: payload.noticeVersion,
      withdrawnAt,
      deletedRecords: {
        sessions: deletedSessions,
        logs: deletedLogs,
        challenges: 0,
        verdicts: deletedSessions,
      },
      demoMode: true,
    };
  },

  async sendLiveChunk(
    sessionId: string,
    step: number,
    scenario: DemoScenarioId = 'hiring'
  ): Promise<LiveDetectionChunkResponse> {
    await sleep(280);
    const progress = Math.min(100, step * 25);
    let status: VerdictStatus = 'VERIFY';
    let reasons: string[] = ['Natural facial motion and audio alignment observed.'];
    let alert: LiveDetectionChunkResponse['alert'] = undefined;

    if (scenario === 'finance') {
      if (step === 1) {
        status = 'VERIFY';
        reasons = ['Initial baseline captured; continuing live checks.'];
      } else if (step === 2) {
        status = 'REVIEW';
        alert = {
          signal: 'Vocal cadence',
          message: 'Unusual audio pattern detected.',
          severity: 'warning',
        };
        reasons = ['Unusual audio pattern detected.', 'Verification requires additional review.'];
      } else {
        status = 'REJECT';
        alert = {
          signal: 'Lip-sync coherence',
          message: 'Lip movements do not match the audio.',
          severity: 'critical',
        };
        reasons = ['Lip movements do not match the audio.', 'Unusual audio pattern detected.'];
      }
    } else if (scenario === 'helpdesk') {
      if (step <= 1) {
        status = 'VERIFY';
        reasons = ['Audio and video tracks connected; evaluating cadence.'];
      } else {
        status = 'REVIEW';
        alert = {
          signal: 'Vocal cadence',
          message: 'Unusual audio pattern detected.',
          severity: 'warning',
        };
        reasons = ['Unusual audio pattern detected.', 'Verification requires additional review.'];
      }
    } else {
      status = 'VERIFY';
      reasons =
        step < 4
          ? ['Live frame and voice alignment remain within expected human range.']
          : ['Natural facial motion and audio alignment observed.', 'No suspicious audio or frame anomalies returned.'];
    }

    const completed = progress >= 100;
    let signedVerdict: SignedVerdict | undefined;

    if (completed) {
      const riskLevel: RiskLevel = status === 'REJECT' ? 'HIGH' : status === 'REVIEW' ? 'MEDIUM' : 'LOW';
      const issuedAt = new Date().toISOString();
      signedVerdict = createSignedToken({
        verdictId: makeId('VRD'),
        sessionId,
        status,
        riskLevel,
        reasons,
        issuedAt,
        expiresAt: new Date(Date.now() + 24 * 3_600_000).toISOString(),
        method: 'live_call',
        issuer: 'Proving You Are Human (Demo Issuer)',
        scenario,
        demoMode: true,
      });

      const newRecord: VerificationSessionRecord = {
        sessionId,
        createdAt: issuedAt,
        updatedAt: issuedAt,
        verdict: status,
        riskLevel,
        reasons,
        status: 'completed',
        method: 'live_call',
        scenario,
        durationSeconds: 18 + Math.floor(Math.random() * 20),
        verdictId: signedVerdict.verdictId,
        signedToken: signedVerdict.token,
        participantLabel:
          scenario === 'finance'
            ? 'Demo wire caller'
            : scenario === 'helpdesk'
              ? 'Demo help-desk caller'
              : 'Demo interview candidate',
        channelLabel: 'Interactive demo session',
        demoMode: true,
      };
      mockSessions = [newRecord, ...mockSessions].slice(0, 40);
      if (alert) {
        const channel: DetectionSignalEvent['channel'] = alert.signal.toLowerCase().includes('audio') ? 'audio' : 'video';
        mockLogs = [
          {
            id: makeId('LOG'),
            sessionId,
            timestamp: issuedAt,
            signal: alert.signal,
            message: alert.message,
            status,
            severity: alert.severity,
            channel,
          },
          ...mockLogs,
        ].slice(0, 60);
      }
    }

    return {
      sessionId,
      status,
      progress,
      alert,
      reasons,
      timestamp: new Date().toISOString(),
      completed,
      signedVerdict,
      demoMode: true,
    };
  },

  async fetchLivenessChallenge(sessionId: string): Promise<LivenessChallenge> {
    await sleep(360);
    const shuffled = [...MOCK_CHALLENGE_POOL].sort(() => Math.random() - 0.5);
    const first = shuffled[0];
    const second = shuffled[1] ?? shuffled[0];
    const totalDuration = 30;
    const issuedAt = new Date().toISOString();
    return {
      challengeId: makeId('CHL'),
      sessionId,
      prompt: `${first.prompt} and then ${second.prompt}`,
      instruction: 'Complete both challenges in order while staying inside the frame.',
      tasks: [
        { module: 'MOTION', task: first.prompt, instruction: first.prompt },
        { module: 'SPEECH', task: second.prompt, instruction: second.prompt },
      ],
      durationSeconds: totalDuration,
      issuedAt,
      expiresAt: new Date(Date.now() + totalDuration * 1000).toISOString(),
      demoMode: true,
    };
  },

  async submitLivenessChallenge(
    challengeId: string,
    outcome: 'complete' | 'timeout' | 'review'
  ): Promise<LivenessSubmissionResult> {
    await sleep(600);
    if (outcome === 'timeout') {
      return {
        challengeId,
        passed: false,
        status: 'REVIEW',
        message: 'Challenge expired before completion.',
        reasons: ['Liveness prompt timed out.', 'Please request a new challenge and try again.'],
        checkedAt: new Date().toISOString(),
        demoMode: true,
      };
    }
    if (outcome === 'review') {
      return {
        challengeId,
        passed: false,
        status: 'REVIEW',
        message: 'Verification requires additional review.',
        reasons: ['Motion clarity was too low to confirm the prompt.', 'Retry in steadier lighting or use fallback.'],
        checkedAt: new Date().toISOString(),
        demoMode: true,
      };
    }
    return {
      challengeId,
      passed: false,
      status: 'REJECT',
      message: 'Verification rejected — no signed live API response available.',
      reasons: ['Simulated liveness success has been disabled.', 'Use the live API with camera enabled to verify.'],
      checkedAt: new Date().toISOString(),
      demoMode: true,
    };
  },

  async initFallback(sessionId: string): Promise<FallbackInitResponse> {
    await sleep(350);
    return {
      fallbackId: makeId('FBK'),
      sessionId,
      methodName: 'One-time security code',
      instructions:
        'Enter the 6-digit verification code supplied by the backend out-of-band channel. No face or voice data is collected.',
      destinationHint: 'Issued to your registered contact channel (demo mode)',
      expiresInSeconds: 300,
      demoCodeHint: '482916',
      demoMode: true,
    };
  },

  async verifyFallbackCode(
    fallbackId: string,
    sessionId: string,
    code: string
  ): Promise<FallbackVerifyResponse> {
    await sleep(550);
    const cleaned = code.replace(/\s+/g, '');
    if (cleaned === '482916') {
      const issuedAt = new Date().toISOString();
      const signedVerdict = createSignedToken({
        verdictId: makeId('VRD'),
        sessionId,
        status: 'VERIFY',
        riskLevel: 'LOW',
        reasons: ['Completed non-biometric one-time code verification.'],
        issuedAt,
        expiresAt: new Date(Date.now() + 24 * 3_600_000).toISOString(),
        method: 'non_biometric_code',
        issuer: 'Proving You Are Human (Demo Issuer)',
        demoMode: true,
      });
      mockSessions = [
        {
          sessionId,
          createdAt: issuedAt,
          updatedAt: issuedAt,
          verdict: 'VERIFY',
          riskLevel: 'LOW',
          reasons: signedVerdict.reasons,
          status: 'fallback_completed',
          method: 'non_biometric_code',
          scenario: 'hiring',
          durationSeconds: 22,
          verdictId: signedVerdict.verdictId,
          signedToken: signedVerdict.token,
          participantLabel: 'Fallback demo participant',
          channelLabel: 'Fallback code route',
          demoMode: true,
        },
        ...mockSessions,
      ];
      return {
        fallbackId,
        sessionId,
        status: 'VERIFY',
        verified: true,
        message: 'Non-biometric verification completed.',
        reasons: ['One-time code matched the active backend challenge.'],
        signedVerdict,
        demoMode: true,
      };
    }

    return {
      fallbackId,
      sessionId,
      status: 'REVIEW',
      verified: false,
      message: 'Code did not match. Please check and try again.',
      reasons: ['Entered code does not match the active demo code (482916).'],
      demoMode: true,
    };
  },

  async checkMessage(payload: MessageCheckPayload): Promise<MessageCheckResponse> {
    await sleep(750);
    const combined = `${payload.text ?? ''} ${payload.url ?? ''} ${payload.fileName ?? ''}`.toLowerCase();

    const highRiskTerms = ['wire', 'urgent', 'gift card', 'reset password', 'bit.ly', 'verify-now', 'login-secure', 'bank change', 'deepfake', 'otp'];
    const mediumRiskTerms = ['invoice', 'payment', 'click', 'link', 'update account', 'confirm', 'http://'];

    let status: VerdictStatus = 'VERIFY';
    let riskLevel: RiskLevel = 'LOW';
    let headline = 'No high-risk signals returned for this submission.';
    let reasons = ['Submitted content did not trigger known impersonation or urgency flags (demo mode).'];
    let signals: MessageCheckResponse['signals'] = [
      { name: 'Domain pattern', detail: 'No deceptive lookalike domain pattern matched.', severity: 'info' },
      { name: 'Language profile', detail: 'No urgent credential or transfer demand detected.', severity: 'info' },
    ];

    if (highRiskTerms.some((term) => combined.includes(term))) {
      status = 'REJECT';
      riskLevel = 'HIGH';
      headline = 'Suspicious fraud or impersonation signals detected.';
      reasons = [
        'Message combines urgency cues with account, payment, or credential action requests.',
        'Link or attachment metadata requires out-of-band confirmation before trusting.',
      ];
      signals = [
        { name: 'Urgency & coercion cue', detail: 'Detected high-pressure financial or credential phrasing.', severity: 'critical' },
        { name: 'Destination risk', detail: 'URL or sender pattern resembles known impersonation flows.', severity: 'critical' },
      ];
    } else if (mediumRiskTerms.some((term) => combined.includes(term)) || (payload.fileName && payload.fileType?.startsWith('image/'))) {
      status = 'REVIEW';
      riskLevel = 'MEDIUM';
      headline = 'Verification requires additional review.';
      reasons = [
        'Submitted content references an external action or media file requiring secondary inspection.',
        'Confirm sender identity through a trusted channel before acting.',
      ];
      signals = [
        { name: 'Action request check', detail: 'Content references billing, links, or account confirmation.', severity: 'warning' },
        { name: 'Attachment screening', detail: payload.fileName ? `Queued ${payload.fileName} metadata check (demo mode).` : 'No suspicious executable extension found.', severity: 'info' },
      ];
    }

    const issuedAt = new Date().toISOString();
    const signedVerdict = createSignedToken({
      verdictId: makeId('VRD'),
      sessionId: makeId('MSG'),
      status,
      riskLevel,
      reasons,
      issuedAt,
      expiresAt: new Date(Date.now() + 24 * 3_600_000).toISOString(),
      method: 'message_check',
      issuer: 'Proving You Are Human (Demo Issuer)',
      demoMode: true,
    });

    return {
      checkId: makeId('CHK'),
      status,
      riskLevel,
      headline,
      reasons,
      signals,
      checkedAt: issuedAt,
      signedVerdict,
      demoMode: true,
    };
  },

  async verifyVerdict(req: VerdictVerifyRequest): Promise<VerdictValidationResult> {
    await sleep(480);
    const trimmed = req.token.trim();
    if (!trimmed.startsWith('pyah.v1.')) {
      return {
        outcome: 'INVALID_SIGNATURE',
        message: 'Signature format is invalid or was not issued by an authorized signer.',
        checkedAt: new Date().toISOString(),
        demoMode: true,
      };
    }

    const parts = trimmed.split('.');
    if (parts.length !== 4) {
      return {
        outcome: 'INVALID_SIGNATURE',
        message: 'Signed verdict token is malformed or incomplete.',
        checkedAt: new Date().toISOString(),
        demoMode: true,
      };
    }

    try {
      const parsed = JSON.parse(atob(parts[2]));
      const sigSeed = `${parsed.vid}:${parsed.st}:${parsed.iat}`;
      let hash = 2166136261;
      for (let i = 0; i < sigSeed.length; i++) {
        hash ^= sigSeed.charCodeAt(i);
        hash = Math.imul(hash, 16777619);
      }
      const expectedSig = `ed25519_demo_${Math.abs(hash).toString(16).padStart(8, '0')}`;

      if (parts[3] !== expectedSig) {
        return {
          outcome: 'INVALID_SIGNATURE',
          message: 'Cryptographic signature mismatch. This verdict payload may have been altered.',
          checkedAt: new Date().toISOString(),
          demoMode: true,
        };
      }

      if (new Date(parsed.exp).getTime() < Date.now()) {
        return {
          outcome: 'EXPIRED',
          message: 'This verdict signature is authentic, but the validity window has expired.',
          verdict: {
            verdictId: parsed.vid,
            sessionId: parsed.sid,
            status: parsed.st,
            riskLevel: parsed.rk,
            reasons: parsed.rs || [],
            issuedAt: parsed.iat,
            expiresAt: parsed.exp,
            method: parsed.mth,
            issuer: parsed.iss,
          },
          checkedAt: new Date().toISOString(),
          demoMode: true,
        };
      }

      return {
        outcome: 'VALID',
        message: 'Signed verdict matches the issuer signature and is within its validity window.',
        verdict: {
          verdictId: parsed.vid,
          sessionId: parsed.sid,
          status: parsed.st,
          riskLevel: parsed.rk,
          reasons: parsed.rs || [],
          issuedAt: parsed.iat,
          expiresAt: parsed.exp,
          method: parsed.mth,
          issuer: parsed.iss,
        },
        checkedAt: new Date().toISOString(),
        demoMode: true,
      };
    } catch {
      return {
        outcome: 'INVALID_SIGNATURE',
        message: 'Unable to decode the verdict payload. Confirm you pasted the full token.',
        checkedAt: new Date().toISOString(),
        demoMode: true,
      };
    }
  },

  async listSessions(): Promise<AdminSessionsResponse> {
    await sleep(340);
    return {
      sessions: [...mockSessions],
      recentLogs: [...mockLogs],
      fetchedAt: new Date().toISOString(),
      demoMode: true,
    };
  },

  simulateIncomingSession(): { session: VerificationSessionRecord; log: DetectionSignalEvent } {
    const scenarios: DemoScenarioId[] = ['finance', 'hiring', 'helpdesk'];
    const scenario = scenarios[Math.floor(Math.random() * scenarios.length)];
    const roll = Math.random();
    const verdict: VerdictStatus = roll < 0.56 ? 'VERIFY' : roll < 0.84 ? 'REVIEW' : 'REJECT';
    const riskLevel: RiskLevel = verdict === 'VERIFY' ? 'LOW' : verdict === 'REVIEW' ? 'MEDIUM' : 'HIGH';
    const signal =
      verdict === 'REJECT'
        ? 'Lip-sync coherence'
        : verdict === 'REVIEW'
          ? 'Vocal cadence'
          : 'Challenge liveness';
    const message =
      verdict === 'REJECT'
        ? 'Lip movements do not match the audio.'
        : verdict === 'REVIEW'
          ? 'Unusual audio pattern detected.'
          : 'Natural facial motion and audio alignment observed.';
    const issuedAt = new Date().toISOString();
    const sessionId = makeId('SES');
    const verdictId = makeId('VRD');
    const signed = createSignedToken({
      verdictId,
      sessionId,
      status: verdict,
      riskLevel,
      reasons: [message],
      issuedAt,
      expiresAt: new Date(Date.now() + 24 * 3_600_000).toISOString(),
      method: scenario === 'helpdesk' && roll > 0.7 ? 'liveness_challenge' : 'live_call',
      issuer: 'Proving You Are Human (Demo Issuer)',
      scenario,
      demoMode: true,
    });
    const session: VerificationSessionRecord = {
      sessionId,
      createdAt: issuedAt,
      updatedAt: issuedAt,
      verdict,
      riskLevel,
      reasons: [message],
      status: 'completed',
      method: signed.method,
      scenario,
      durationSeconds: 18 + Math.floor(Math.random() * 40),
      verdictId,
      signedToken: signed.token,
      participantLabel:
        scenario === 'finance'
          ? 'Treasury wire caller'
          : scenario === 'hiring'
            ? 'Remote interview candidate'
            : 'IT support caller',
      channelLabel:
        scenario === 'finance'
          ? 'Treasury video call'
          : scenario === 'hiring'
            ? 'Interview room'
            : 'MFA reset hotline',
      demoMode: true,
    };
    const log: DetectionSignalEvent = {
      id: makeId('LOG'),
      sessionId,
      timestamp: issuedAt,
      signal,
      message,
      status: verdict,
      severity: verdict === 'REJECT' ? 'critical' : verdict === 'REVIEW' ? 'warning' : 'info',
      channel: signal.includes('Vocal') ? 'audio' : signal.includes('Lip') ? 'video' : 'liveness',
    };
    mockSessions = [session, ...mockSessions].slice(0, 40);
    mockLogs = [log, ...mockLogs].slice(0, 60);
    return { session, log };
  },

  buildMockWsSequence(sessionId: string, scenario: DemoScenarioId): WsVerificationMessage[] {
    const nowIso = () => new Date().toISOString();
    if (scenario === 'finance') {
      return [
        { type: 'progress', sessionId, timestamp: nowIso(), status: 'VERIFY', progress: 22, message: 'Baseline stream received.' },
        {
          type: 'alert',
          sessionId,
          timestamp: nowIso(),
          status: 'REVIEW',
          progress: 52,
          signal: 'Vocal cadence',
          severity: 'warning',
          message: 'Unusual audio pattern detected.',
          reasons: ['Unusual audio pattern detected.'],
        },
        {
          type: 'alert',
          sessionId,
          timestamp: nowIso(),
          status: 'REJECT',
          progress: 82,
          signal: 'Lip-sync coherence',
          severity: 'critical',
          message: 'Lip movements do not match the audio.',
          reasons: ['Lip movements do not match the audio.', 'Unusual audio pattern detected.'],
        },
      ];
    }
    if (scenario === 'helpdesk') {
      return [
        { type: 'progress', sessionId, timestamp: nowIso(), status: 'VERIFY', progress: 25, message: 'Audio and camera tracks connected.' },
        {
          type: 'alert',
          sessionId,
          timestamp: nowIso(),
          status: 'REVIEW',
          progress: 60,
          signal: 'Vocal cadence',
          severity: 'warning',
          message: 'Unusual audio pattern detected.',
          reasons: ['Unusual audio pattern detected.', 'Verification requires additional review.'],
        },
        {
          type: 'progress',
          sessionId,
          timestamp: nowIso(),
          status: 'REVIEW',
          progress: 86,
          message: 'Verification requires additional review.',
          reasons: ['Unusual audio pattern detected.', 'Verification requires additional review.'],
        },
      ];
    }
    return [
      { type: 'progress', sessionId, timestamp: nowIso(), status: 'VERIFY', progress: 28, message: 'Checking facial motion and audio sync.' },
      { type: 'progress', sessionId, timestamp: nowIso(), status: 'VERIFY', progress: 62, message: 'Consistent natural signals observed.' },
      { type: 'progress', sessionId, timestamp: nowIso(), status: 'VERIFY', progress: 88, message: 'Preparing signed verdict summary.' },
    ];
  },
};
