import type { DemoScenarioId, RiskLevel, VerdictStatus, VerificationMethod } from '../types/verdict';
import type { ScenarioScript, SessionLifecycleStatus } from '../types/session';

export interface VerdictStyleMeta {
  label: string;
  shortLabel: string;
  description: string;
  colorHex: string;
  textLight: string;
  textDark: string;
  surfaceLight: string;
  surfaceDark: string;
  borderLight: string;
  borderDark: string;
}

/**
 * Single authoritative status colour system across every screen.
 * VERIFY -> Green (#16a34a)
 * REVIEW -> Amber (#d97706)
 * REJECT -> Red (#dc2626)
 */
export const VERDICT_META: Record<VerdictStatus, VerdictStyleMeta> = {
  VERIFY: {
    label: 'VERIFY',
    shortLabel: 'Verified',
    description: 'Live signals matched expected human patterns with no active fraud alerts.',
    colorHex: '#16a34a',
    textLight: 'text-[#15803d]',
    textDark: 'text-[#4ade80]',
    surfaceLight: 'bg-[#ecfdf3]',
    surfaceDark: 'bg-[#16a34a]/15',
    borderLight: 'border-[#bbf7d0]',
    borderDark: 'border-[#16a34a]/40',
  },
  REVIEW: {
    label: 'REVIEW',
    shortLabel: 'Needs Review',
    description: 'One or more signals require additional liveness or secondary verification.',
    colorHex: '#d97706',
    textLight: 'text-[#b45309]',
    textDark: 'text-[#fbbf24]',
    surfaceLight: 'bg-[#fffbeb]',
    surfaceDark: 'bg-[#d97706]/15',
    borderLight: 'border-[#fde68a]',
    borderDark: 'border-[#d97706]/40',
  },
  REJECT: {
    label: 'REJECT',
    shortLabel: 'Rejected',
    description: 'High-risk synthetic or spoofed signals were returned by the verification API.',
    colorHex: '#dc2626',
    textLight: 'text-[#b91c1c]',
    textDark: 'text-[#f87171]',
    surfaceLight: 'bg-[#fef2f2]',
    surfaceDark: 'bg-[#dc2626]/15',
    borderLight: 'border-[#fecaca]',
    borderDark: 'border-[#dc2626]/40',
  },
};

export const RISK_LABELS: Record<RiskLevel, { label: string; classNameLight: string; classNameDark: string }> = {
  LOW: {
    label: 'Low risk',
    classNameLight: 'text-[#15803d]',
    classNameDark: 'text-[#4ade80]',
  },
  MEDIUM: {
    label: 'Medium risk',
    classNameLight: 'text-[#b45309]',
    classNameDark: 'text-[#fbbf24]',
  },
  HIGH: {
    label: 'High risk',
    classNameLight: 'text-[#b91c1c]',
    classNameDark: 'text-[#f87171]',
  },
};

export const METHOD_LABELS: Record<VerificationMethod, string> = {
  live_call: 'Live call check',
  liveness_challenge: 'Liveness challenge',
  non_biometric_code: 'Non-biometric code',
  message_check: 'Message check',
  image_check: 'Image check',
};

export const LIFECYCLE_LABELS: Record<SessionLifecycleStatus, string> = {
  awaiting_consent: 'Awaiting consent',
  in_progress: 'Checking',
  completed: 'Completed',
  fallback_completed: 'Fallback completed',
  expired: 'Expired',
  failed: 'Failed',
};

export const DEMO_SCENARIOS: Record<DemoScenarioId, ScenarioScript> = {
  finance: {
    id: 'finance',
    title: 'Finance verification',
    shortTitle: 'Finance',
    audience: 'Treasury & wire approvals',
    description: 'Validate an executive requesting an urgent wire transfer during a live video call before releasing funds.',
    expectedOutcome: 'REJECT',
    riskLevel: 'HIGH',
    sampleSignalMessage: 'Lip movements do not match the audio.',
    sampleContext: 'Urgent vendor bank change request on CFO call',
    steps: [
      'Explicit consent screen presented to caller',
      'Live video and audio stream checked for synthetic drift',
      'Lip-sync mismatch and unusual vocal cadence flagged',
      'Signed REJECT verdict issued for audit record',
    ],
  },
  hiring: {
    id: 'hiring',
    title: 'Hiring verification',
    shortTitle: 'Hiring',
    audience: 'Remote candidate interviews',
    description: 'Confirm a remote finalist is genuinely present during a live interview with optional non-biometric fallback.',
    expectedOutcome: 'VERIFY',
    riskLevel: 'LOW',
    sampleSignalMessage: 'Natural facial motion and audio alignment observed.',
    sampleContext: 'Final-round engineering interview check',
    steps: [
      'Candidate reviews plain-language consent notice',
      'Real-time camera and audio stream verified smoothly',
      'Optional randomized liveness prompt completed on time',
      'Shareable signed VERIFY verdict attached to hiring file',
    ],
  },
  helpdesk: {
    id: 'helpdesk',
    title: 'Help-desk verification',
    shortTitle: 'Help-desk',
    audience: 'Account & MFA resets',
    description: 'Protect IT support desks from voice-cloned callers requesting password resets or new hardware tokens.',
    expectedOutcome: 'REVIEW',
    riskLevel: 'MEDIUM',
    sampleSignalMessage: 'Unusual audio pattern detected.',
    sampleContext: 'Caller requesting urgent MFA device reset',
    steps: [
      'Support agent invites caller to consent screen',
      'Audio stream triggers unusual cadence review banner',
      'Caller routed to randomized liveness check or code fallback',
      'Signed REVIEW verdict logged for supervisor confirmation',
    ],
  },
};

export const SCENARIO_LIST: ScenarioScript[] = [
  DEMO_SCENARIOS.finance,
  DEMO_SCENARIOS.hiring,
  DEMO_SCENARIOS.helpdesk,
];
