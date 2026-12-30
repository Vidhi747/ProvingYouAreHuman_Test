import type { RiskLevel, VerdictStatus, VerdictStyleMeta } from './types';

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
