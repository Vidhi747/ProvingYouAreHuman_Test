import { ShieldCheck, AlertTriangle, ShieldX } from 'lucide-react';
import type { VerdictStatus } from '../../types/verdict';
import { VERDICT_META } from '../../utils/status';

export interface VerdictBadgeProps {
  status: VerdictStatus;
  tone?: 'light' | 'dark';
  size?: 'sm' | 'md' | 'lg';
  variant?: 'solid' | 'subtle' | 'inline';
  labelOverride?: string;
}

export function VerdictBadge({
  status,
  tone = 'light',
  size = 'md',
  variant = 'subtle',
  labelOverride,
}: VerdictBadgeProps) {
  const meta = VERDICT_META[status];
  const Icon =
    status === 'VERIFY' ? ShieldCheck : status === 'REVIEW' ? AlertTriangle : ShieldX;

  const iconSize = size === 'sm' ? 'h-3.5 w-3.5' : size === 'lg' ? 'h-5 w-5' : 'h-4 w-4';
  const textSize = size === 'sm' ? 'text-xs' : size === 'lg' ? 'text-sm' : 'text-xs';
  const padding =
    variant === 'inline'
      ? ''
      : size === 'sm'
        ? 'px-2.5 py-1'
        : size === 'lg'
          ? 'px-4 py-2'
          : 'px-3 py-1.5';

  let colorClasses = '';
  if (variant === 'inline') {
    colorClasses = tone === 'dark' ? meta.textDark : meta.textLight;
  } else if (variant === 'solid') {
    colorClasses =
      status === 'VERIFY'
        ? 'bg-[#16a34a] text-white border border-[#16a34a]'
        : status === 'REVIEW'
          ? 'bg-[#d97706] text-white border border-[#d97706]'
          : 'bg-[#dc2626] text-white border border-[#dc2626]';
  } else {
    colorClasses =
      tone === 'dark'
        ? `${meta.surfaceDark} ${meta.textDark} border ${meta.borderDark}`
        : `${meta.surfaceLight} ${meta.textLight} border ${meta.borderLight}`;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-semibold tracking-wide whitespace-nowrap shrink-0 rounded-md ${textSize} ${padding} ${colorClasses}`}
      data-verdict={status}
    >
      <Icon className={iconSize} aria-hidden="true" />
      <span>{labelOverride ?? meta.label}</span>
    </span>
  );
}
