import type { ReactNode } from 'react';
import { useAppContext } from '../../context/AppContext';
import {
  BlushDivider,
  CloverMark,
  EditorialCharcoalSplit,
  EditorialDarkFooter,
  EditorialHeader,
  EditorialProofBand,
  OliveGlobeSwitch,
  PinkOutlineMark,
  RulerTicks,
} from './EditorialPrimitives';

export interface EditorialPageShellProps {
  kicker: string;
  headlineBlush?: string;
  headlineInk: string;
  headlineMuted?: string;
  description: string;
  ribbonItems?: string[];
  rightMeta?: ReactNode;
  children: ReactNode;
  maxWidthClass?: string;
  bgMotif?: string;
  splitImage?: string;
  splitImageAlt?: string;
  splitLabel?: string;
  splitHeadline?: string[];
  splitMeta?: string;
  splitCtaLabel?: string;
  splitCtaTo?: string;
  splitBottomLead?: string;
  splitBottomStrong?: string;
  proofValue?: string;
  proofCaption?: string;
  showEditorialBands?: boolean;
}

export function EditorialPageShell({
  kicker,
  headlineBlush,
  headlineInk,
  headlineMuted,
  description,
  ribbonItems,
  rightMeta,
  children,
  maxWidthClass = 'max-w-[1400px]',
  bgMotif = '01V',
  splitImage = '/src/assets/images/inline_voice_call_1798017954298.jpg',
  splitImageAlt = 'Live human verification session',
  splitLabel = '[PROTOCOL]',
  splitHeadline = ['the', 'live', 'human', 'check'],
  splitMeta = 'CONSENT · LIVENESS · VERDICT',
  splitCtaLabel = 'RUN LIVE CHECK',
  splitCtaTo = '/consent',
  splitBottomLead = 'Real-time checks,',
  splitBottomStrong = '24/7 — Zero storage',
  proofValue = '0',
  proofCaption = 'RAW FRAMES STORED',
  showEditorialBands = true,
}: EditorialPageShellProps) {
  const { apiMode } = useAppContext();

  const ribbon = ribbonItems ?? [
    'PROVING YOU ARE HUMAN',
    apiMode === 'mock' ? 'DEMO MODE ACTIVE' : 'LIVE API MODE',
    'EXPLICIT CONSENT REQUIRED',
    'ZERO RAW BIOMETRICS STORED',
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#f8f7f2] text-[#151513] relative">
      {/* Subtle architectural background vertical guide lines */}
      <div
        className="pointer-events-none fixed inset-0 z-0 hidden xl:flex justify-center"
        aria-hidden="true"
      >
        <div className={`w-full ${maxWidthClass} h-full grid grid-cols-4`}>
          <div className="border-r border-[#e4e0d4]" />
          <div className="border-r border-[#e4e0d4]" />
          <div className="border-r border-[#e4e0d4]" />
          <div />
        </div>
      </div>

      {/* Header */}
      <EditorialHeader maxWidthClass={maxWidthClass} />

      {/* Graduated Typography Hero Band with Ruler Ticks, Faint Motif, Olive Globe & Pink Mark */}
      <section className="relative z-10 border-b border-[#d9d5c8] overflow-hidden">
        {/* Faint oversized background alphanumeric motif */}
        <span
          className="pointer-events-none select-none absolute -right-4 top-2 font-display font-bold text-[clamp(7rem,16vw,14rem)] tracking-[-0.06em] leading-none text-[#ece9dc]"
          aria-hidden="true"
        >
          {bgMotif}
        </span>

        <div
          className={`relative mx-auto ${maxWidthClass} px-5 sm:px-8 lg:px-10 py-10 sm:py-14 grid grid-cols-1 lg:grid-cols-12 gap-8 items-end`}
        >
          <div className="lg:col-span-8 space-y-5 relative">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="inline-flex items-center gap-2.5 text-[11px] font-mono tracking-[0.06em] text-[#5a5850]">
                <CloverMark variant="outline-badge" color="#82c0d8" className="h-6 w-6 shrink-0" />
                <span>({kicker})</span>
              </div>
              <OliveGlobeSwitch />
            </div>

            <h1 className="font-display text-[clamp(2.45rem,5.8vw,4.85rem)] font-medium tracking-[-0.045em] leading-[0.94]">
              {headlineBlush && (
                <span className="block text-[#f0b8ca]">{headlineBlush}</span>
              )}
              <span className="inline-flex items-center gap-3 flex-wrap text-[#151513]">
                <span>{headlineInk}</span>
                <CloverMark
                  variant="outline-badge"
                  color="#82c0d8"
                  className="h-9 w-9 sm:h-11 sm:w-11 shrink-0"
                />
              </span>
              {headlineMuted && (
                <span className="block text-[#9e9b91]">{headlineMuted}</span>
              )}
            </h1>
          </div>

          <div className="lg:col-span-4 lg:border-l lg:border-[#d9d5c8] lg:pl-8 flex flex-col justify-between gap-6 relative">
            <div className="flex items-start justify-between gap-4">
              <p className="text-sm text-[#4f4d46] leading-relaxed max-w-xs">
                {description}
              </p>
              <PinkOutlineMark className="h-16 w-16 hidden sm:flex" label="V" />
            </div>
            {rightMeta && (
              <div className="pt-3 border-t border-[#e4e0d4] flex items-center justify-between gap-4">
                {rightMeta}
              </div>
            )}
            <RulerTicks count={5} className="hidden lg:flex absolute -left-5 top-0 bottom-0" />
          </div>
        </div>
      </section>

      {/* Sage-Olive Ribbon Strip */}
      <div className="relative z-10 bg-[#a4a174] border-b border-[#8b885e] text-[#151513]">
        <div
          className={`mx-auto ${maxWidthClass} px-5 sm:px-8 lg:px-10 py-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 font-mono text-[10px] sm:text-[11px] tracking-[0.06em]`}
        >
          {ribbon.map((item) => (
            <span key={item} className="whitespace-nowrap">
              {item}
            </span>
          ))}
        </div>
      </div>

      {/* Main Interactive Workspace */}
      <main
        className={`relative z-10 flex-1 w-full mx-auto ${maxWidthClass} px-5 sm:px-8 lg:px-10 py-10 sm:py-14`}
      >
        {children}
      </main>

      {/* Blush Divider Strip with Square Sage-Olive + */}
      <BlushDivider to="/dashboard" label="Open dashboard" />

      {/* Editorial Charcoal Split + Giant Blush Metric Proof Band */}
      {showEditorialBands && (
        <>
          <EditorialCharcoalSplit
            imageSrc={splitImage}
            imageAlt={splitImageAlt}
            bracketLabel={splitLabel}
            headlineLines={splitHeadline}
            metaRight={splitMeta}
            ctaLabel={splitCtaLabel}
            ctaTo={splitCtaTo}
            bottomLead={splitBottomLead}
            bottomStrong={splitBottomStrong}
            maxWidthClass={maxWidthClass}
          />
          <EditorialProofBand
            metricValue={proofValue}
            metricCaption={proofCaption}
            maxWidthClass={maxWidthClass}
          />
        </>
      )}

      {/* Deep Charcoal Closing CTA + Footer Band */}
      <EditorialDarkFooter maxWidthClass={maxWidthClass} />
    </div>
  );
}
