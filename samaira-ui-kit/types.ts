export type VerdictStatus = 'VERIFY' | 'REVIEW' | 'REJECT';

export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH';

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
