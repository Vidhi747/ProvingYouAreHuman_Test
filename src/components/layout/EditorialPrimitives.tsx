import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowRight, Globe, Menu, Plus, X } from 'lucide-react';
import { useAppContext } from '../../context/AppContext';

export const EDITORIAL_NAV_LINKS = [
  { to: '/check-message', label: 'Message Check' },
  { to: '/liveness', label: 'Liveness' },
  { to: '/verdict', label: 'Verify Verdict' },
  { to: '/dashboard', label: 'Dashboard' },
];

export function CloverMark({
  className = 'h-7 w-7',
  variant = 'outline-badge',
  color = '#82c0d8',
}: {
  className?: string;
  variant?: 'outline-badge' | 'solid' | 'ring';
  color?: string;
}) {
  if (variant === 'solid') {
    return (
      <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
        <circle cx="13" cy="13" r="8" fill={color} />
        <circle cx="27" cy="13" r="8" fill={color} />
        <circle cx="13" cy="27" r="8" fill={color} />
        <circle cx="27" cy="27" r="8" fill={color} />
        <circle cx="20" cy="20" r="4" fill={color} />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true">
      {variant === 'outline-badge' && (
        <circle cx="24" cy="24" r="22" fill={color} fillOpacity="0.16" stroke={color} strokeWidth="2" />
      )}
      {variant === 'ring' && (
        <circle cx="24" cy="24" r="22" fill="none" stroke={color} strokeWidth="2" />
      )}
      <circle cx="17.5" cy="17.5" r="7" fill={color} />
      <circle cx="30.5" cy="17.5" r="7" fill={color} />
      <circle cx="17.5" cy="30.5" r="7" fill={color} />
      <circle cx="30.5" cy="30.5" r="7" fill={color} />
      <circle cx="24" cy="24" r="2.2" fill="#f8f7f2" />
    </svg>
  );
}

export function PinkOutlineMark({
  className = 'h-20 w-20',
  label = 'V',
}: {
  className?: string;
  label?: string;
}) {
  return (
    <div
      className={`rounded-full border-[3px] border-[#efb0d4] flex items-center justify-center select-none shrink-0 ${className}`}
      aria-hidden="true"
    >
      <span className="font-display font-bold text-[#efb0d4] text-4xl leading-none tracking-tight">
        {label}
      </span>
    </div>
  );
}

export function OliveGlobeSwitch({ className = '' }: { className?: string }) {
  const { apiMode, setApiMode } = useAppContext();
  const isLive = apiMode === 'live';

  return (
    <button
      type="button"
      onClick={() => setApiMode(isLive ? 'mock' : 'live')}
      title={`Switch API mode (currently ${isLive ? 'Live API' : 'Demo mode'})`}
      aria-label={`Switch API mode. Currently ${isLive ? 'Live API' : 'Demo mode'}`}
      className={`group inline-flex items-center gap-1 rounded-full bg-[#6f6d4c] border border-[#1a1916] p-1 transition-colors hover:bg-[#5f5d3f] cursor-pointer shrink-0 ${className}`}
    >
      <span
        className={`h-6 w-6 rounded-full flex items-center justify-center transition-colors ${
          !isLive ? 'bg-[#a8a578] text-[#151513]' : 'text-[#e8e5d8]/75'
        }`}
      >
        <Globe className="h-3.5 w-3.5" aria-hidden="true" />
      </span>
      <span
        className={`h-6 w-6 rounded-full flex items-center justify-center transition-colors ${
          isLive ? 'bg-[#151513] ring-1 ring-[#a8a578]' : 'bg-[#151513]/75'
        }`}
      >
        <span
          className={`h-2 w-2 rounded-full transition-colors ${
            isLive ? 'bg-[#4ade80]' : 'bg-[#151513]'
          }`}
          aria-hidden="true"
        />
      </span>
      <span className="sr-only">{isLive ? 'Live API' : 'Demo mode'}</span>
    </button>
  );
}

export function RulerTicks({
  count = 14,
  label,
  className = '',
}: {
  count?: number;
  label?: string;
  className?: string;
}) {
  return (
    <div
      className={`hidden md:flex flex-col items-center justify-between py-2 select-none pointer-events-none ${className}`}
      aria-hidden="true"
    >
      {Array.from({ length: count }).map((_, idx) => {
        const isMajor = idx === Math.floor(count / 2) || idx === 0 || idx === count - 1;
        return (
          <div key={idx} className="relative flex items-center justify-center w-10">
            <span
              className={`block h-px bg-[#cfc9b8] ${isMajor ? 'w-10 bg-[#b5ae9a]' : 'w-3.5'}`}
            />
            {label && idx === Math.floor(count / 2) && (
              <span className="absolute left-full ml-3 whitespace-nowrap font-mono text-[9px] tracking-[0.08em] text-[#5a5850]">
                ({label})
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

export function BlushDivider({
  to = '/dashboard',
  label = 'Open dashboard',
}: {
  to?: string;
  label?: string;
}) {
  return (
    <div className="relative w-full h-3.5 bg-[#f7e2e9] flex items-center justify-center my-0 border-y border-[#ecd2dc]">
      <Link
        to={to}
        aria-label={label}
        title={label}
        className="h-7 w-7 bg-[#9e9b6e] text-[#f8f7f2] flex items-center justify-center border border-[#7c7a52] hover:bg-[#151513] transition-colors z-10"
      >
        <Plus className="h-4 w-4" aria-hidden="true" />
      </Link>
    </div>
  );
}

export function EditorialHeader({ maxWidthClass = 'max-w-[1400px]' }: { maxWidthClass?: string }) {
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="relative z-40 sticky top-0 bg-[#f8f7f2]/95 backdrop-blur-sm border-b border-[#d9d5c8]">
      <div className={`mx-auto ${maxWidthClass} grid grid-cols-[auto_1fr_auto] items-stretch h-16 sm:h-[72px]`}>
        {/* Left Wordmark Cell */}
        <Link
          to="/"
          className="px-4 sm:px-7 flex items-center gap-2 border-r border-[#d9d5c8] hover:opacity-75 transition-opacity shrink-0"
        >
          <span className="relative inline-flex items-start">
            <span className="font-display text-sm sm:text-[17px] font-bold tracking-[-0.045em] leading-none text-[#151513] whitespace-nowrap">
              Proving You Are Human
            </span>
            <CloverMark
              variant="ring"
              color="#78bad4"
              className="h-3.5 w-3.5 -mt-1 ml-0.5 shrink-0 hidden sm:block"
            />
          </span>
        </Link>

        {/* Center Nav Cell */}
        <nav
          className="hidden md:flex items-center justify-between gap-6 px-6 lg:px-10"
          aria-label="Primary"
        >
          <span className="hidden xl:flex items-center gap-2.5 max-w-[260px] text-[9.5px] font-mono leading-[1.28] tracking-[0.03em] text-[#5a5850]">
            <CloverMark variant="solid" color="#efb0d4" className="h-3 w-3 shrink-0" />
            <span>CONSENT-FIRST VERIFICATION FOR REAL CALLS, MESSAGES &amp; VERDICTS.</span>
          </span>

          <div className="flex items-center gap-5 lg:gap-7 ml-auto">
            {EDITORIAL_NAV_LINKS.map((link) => {
              const active = location.pathname === link.to;
              return (
                <Link
                  key={link.to}
                  to={link.to}
                  className={`text-xs font-medium tracking-wide whitespace-nowrap shrink-0 transition-colors flex items-center gap-1.5 ${
                    active ? 'text-[#151513] font-semibold' : 'text-[#5a5850] hover:text-[#151513]'
                  }`}
                >
                  {active && (
                    <span className="h-1.5 w-1.5 rounded-full bg-[#151513]" aria-hidden="true" />
                  )}
                  <span>{link.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>

        <div className="md:hidden" />

        {/* Right Action Cell */}
        <div className="flex items-center border-l border-[#d9d5c8]">
          <Link
            to="/dashboard"
            className="hidden sm:inline-flex items-center gap-2 h-full px-6 text-[11px] font-mono font-semibold tracking-[0.06em] uppercase text-[#151513] hover:bg-[#151513] hover:text-[#f8f7f2] transition-colors whitespace-nowrap shrink-0"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
            <span>Start Check</span>
          </Link>
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            className="md:hidden h-full px-5 flex items-center justify-center text-[#151513] hover:bg-[#efede5] cursor-pointer"
            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {menuOpen && (
        <div className="md:hidden border-t border-[#d9d5c8] bg-[#f8f7f2] divide-y divide-[#e4e0d4]">
          {EDITORIAL_NAV_LINKS.map((link) => (
            <Link
              key={link.to}
              to={link.to}
              onClick={() => setMenuOpen(false)}
              className="flex items-center justify-between px-5 py-3.5 text-sm font-medium text-[#151513] hover:bg-[#efede5]"
            >
              <span>{link.label}</span>
              <Plus className="h-3.5 w-3.5 text-[#8f8d85]" />
            </Link>
          ))}
          <Link
            to="/consent"
            onClick={() => setMenuOpen(false)}
            className="block px-5 py-3.5 text-sm font-semibold bg-[#151513] text-[#f8f7f2] text-center"
          >
            Start Verification
          </Link>
        </div>
      )}
    </header>
  );
}

export function EditorialCharcoalSplit({
  imageSrc,
  imageAlt,
  portraitSrc = '/src/assets/images/footer_human_medallion_1798017953021.jpg',
  bracketLabel = '[PROTOCOL]',
  headlineLines = ['the', 'live', 'human', 'check'],
  metaRight = 'CONSENT · LIVENESS · VERDICT',
  ctaLabel = 'RUN LIVE CHECK',
  ctaTo = '/consent',
  bottomLead = 'Real-time checks,',
  bottomStrong = '24/7 — Zero storage',
  maxWidthClass = 'max-w-[1400px]',
}: {
  imageSrc: string;
  imageAlt: string;
  portraitSrc?: string;
  bracketLabel?: string;
  headlineLines?: string[];
  metaRight?: string;
  ctaLabel?: string;
  ctaTo?: string;
  bottomLead?: string;
  bottomStrong?: string;
  maxWidthClass?: string;
}) {
  return (
    <section className="relative z-10 border-t border-b border-[#1b1a18] bg-[#f8f7f2]">
      {/* Top Accent Portrait Strip (matches reference top strip above charcoal split) */}
      <div className={`mx-auto ${maxWidthClass} grid grid-cols-[96px_1fr_96px] sm:grid-cols-[120px_1fr_140px] items-stretch h-24 sm:h-28 border-b border-[#d9d5c8]`}>
        <div className="bg-[#e4e4e2] overflow-hidden border-r border-[#d9d5c8]">
          <img
            src={portraitSrc}
            alt="Participant portrait preview"
            referrerPolicy="no-referrer"
            className="h-full w-full object-cover scale-[1.12]"
          />
        </div>
        <div className="relative flex items-center justify-between px-5 sm:px-8 overflow-hidden">
          <div className="pointer-events-none absolute -bottom-16 left-1/4 h-48 w-48 rounded-full bg-[#e9e6d9]/65" aria-hidden="true" />
          <Link
            to="/dashboard"
            aria-label="Open dashboard"
            title="Open dashboard"
            className="relative z-10 h-11 w-11 sm:h-12 sm:w-12 rounded-full bg-[#151513] text-[#f8f7f2] flex items-center justify-center hover:bg-[#6f6d4c] transition-colors shrink-0"
          >
            <Plus className="h-5 w-5" aria-hidden="true" />
          </Link>
          <span className="relative z-10 font-display text-lg sm:text-2xl font-bold tracking-[-0.04em] text-[#151513]">
            ©{new Date().getFullYear()}
          </span>
        </div>
        <div className="bg-[#e4e4e2] border-l border-[#d9d5c8] p-3.5 flex items-start justify-end">
          <CloverMark variant="solid" color="#151513" className="h-5 w-5" />
        </div>
      </div>

      {/* Main 50/50 Photo / Charcoal Split */}
      <div className={`mx-auto ${maxWidthClass} grid grid-cols-1 lg:grid-cols-2`}>
        <div className="relative aspect-[4/3] lg:aspect-auto lg:min-h-[520px] bg-[#dcdad2] overflow-hidden">
          <img
            src={imageSrc}
            alt={imageAlt}
            referrerPolicy="no-referrer"
            className="h-full w-full object-cover object-center"
          />
        </div>

        <div className="relative bg-[#151412] text-[#f8f7f2] p-7 sm:p-10 lg:p-12 flex flex-col justify-between gap-10 overflow-hidden">
          {/* Top Headline + Bracket Label + Overlapping Sky-Blue Clover */}
          <div className="relative">
            <span className="absolute top-1 right-0 font-mono text-[10px] tracking-[0.08em] text-[#f8f7f2]/55">
              {bracketLabel}
            </span>
            <h2 className="font-display text-[clamp(2.85rem,5.4vw,4.65rem)] font-medium tracking-[-0.045em] leading-[0.88] text-[#f8f7f2] pr-14">
              {headlineLines.map((line, idx) => (
                <span key={`${line}-${idx}`} className="block relative">
                  {line}
                  {idx === headlineLines.length - 1 && (
                    <CloverMark
                      variant="outline-badge"
                      color="#82c0d8"
                      className="inline-block h-11 w-11 sm:h-14 sm:w-14 ml-2 -mt-2 align-middle"
                    />
                  )}
                </span>
              ))}
            </h2>
          </div>

          {/* Hairline Metadata Bar */}
          <div className="space-y-7">
            <div className="border-t border-white/15 pt-3 flex items-center justify-end">
              <span className="font-mono text-[10px] tracking-[0.08em] text-white/80">
                {metaRight}
              </span>
            </div>

            <Link
              to={ctaTo}
              className="inline-flex items-center gap-2.5 rounded-full bg-[#3f3e2d] hover:bg-[#a2a072] hover:text-[#151513] border border-[#6f6d4c] px-5 py-2.5 font-mono text-[10px] sm:text-[11px] font-semibold tracking-[0.08em] text-[#f8f7f2] transition-colors"
            >
              <span>{ctaLabel}</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>

            <div className="pt-2 space-y-0.5">
              <p className="font-display text-[clamp(1.6rem,3vw,2.35rem)] font-light tracking-[-0.03em] leading-none text-white/85">
                {bottomLead}
              </p>
              <p className="font-display text-[clamp(1.6rem,3vw,2.35rem)] font-semibold tracking-[-0.035em] leading-none text-white">
                {bottomStrong}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Olive Ribbon */}
      <div className="bg-[#a4a174] border-t border-[#8b885e] text-[#151513]">
        <div className={`mx-auto ${maxWidthClass} px-5 sm:px-8 lg:px-10 py-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 font-mono text-[10px] tracking-[0.06em]`}>
          <span>PROVING YOU ARE HUMAN</span>
          <span>EXPLICIT CONSENT</span>
          <span>SIGNED VERDICTS</span>
          <span>ZERO RAW STORAGE</span>
        </div>
      </div>
    </section>
  );
}

export function EditorialProofBand({
  metricValue = '0',
  metricCaption = 'RAW FRAMES SAVED',
  statOneValue = '3',
  statOneLabel = 'VERDICT / STATES',
  statTwoValue = '4',
  statTwoLabel = 'VERIFY / TOOLS',
  noteText = 'EXPLICIT CONSENT RUNS BEFORE EVERY CAMERA OR MICROPHONE PROMPT. DECLINING ROUTES DIRECTLY TO CODE FALLBACK.',
  maxWidthClass = 'max-w-[1400px]',
}: {
  metricValue?: string;
  metricCaption?: string;
  statOneValue?: string;
  statOneLabel?: string;
  statTwoValue?: string;
  statTwoLabel?: string;
  noteText?: string;
  maxWidthClass?: string;
}) {
  return (
    <section className="relative z-10 bg-[#f8f7f2] border-b border-[#d9d5c8] overflow-hidden">
      <div className={`mx-auto ${maxWidthClass}`}>
        {/* Row 1: Giant Blush Numeral + Ruler + Olive Globe Switch */}
        <div className="grid grid-cols-1 lg:grid-cols-12 border-b border-[#d9d5c8]">
          <div className="lg:col-span-9 px-5 sm:px-8 lg:px-10 pt-10 pb-8 lg:border-r border-[#d9d5c8] relative">
            <p className="font-mono text-[10px] tracking-[0.08em] text-[#5a5850] mb-3">
              ({metricCaption})
            </p>
            <div className="flex items-end justify-between gap-6">
              <p className="font-display text-[clamp(4.75rem,14vw,11.5rem)] font-medium tracking-[-0.055em] leading-[0.82] text-[#e7aec0] tabular-nums select-none">
                {metricValue}
              </p>
              <RulerTicks count={7} label="2026" className="hidden lg:flex h-36 -mr-10 pr-2" />
            </div>
          </div>

          <div className="lg:col-span-3 px-5 sm:px-8 py-8 flex lg:flex-col items-center justify-between lg:justify-center gap-4 border-t lg:border-t-0 border-[#d9d5c8]">
            <OliveGlobeSwitch />
            <span className="font-mono text-[10px] tracking-[0.06em] text-[#5a5850] text-center">
              (TOGGLE DEMO / LIVE API)
            </span>
          </div>
        </div>

        {/* Row 2: Portraits + Dark Circle + Thick Black Rule + Staggered Stats */}
        <div className="grid grid-cols-1 lg:grid-cols-12 items-stretch">
          <div className="lg:col-span-5 px-5 sm:px-8 lg:px-10 py-10 flex items-center justify-between gap-6 border-b lg:border-b-0 lg:border-r border-[#d9d5c8]">
            <div className="flex items-center -space-x-2">
              <div className="h-14 w-14 rounded-full overflow-hidden border-2 border-[#f8f7f2] bg-[#e4e4e2]">
                <img
                  src="/src/assets/images/footer_human_medallion_1798017953021.jpg"
                  alt="Verified human participant"
                  referrerPolicy="no-referrer"
                  className="h-full w-full object-cover scale-[1.12]"
                />
              </div>
              <CloverMark variant="outline-badge" color="#82c0d8" className="h-14 w-14" />
            </div>

            <div className="flex items-center gap-2.5">
              <div className="h-12 w-12 overflow-hidden bg-[#e4e4e2] border border-[#d9d5c8]">
                <img
                  src="/src/assets/images/hero_human_portrait_1798017951398.jpg"
                  alt="Studio verification frame"
                  referrerPolicy="no-referrer"
                  className="h-full w-full object-cover"
                />
              </div>
              <Link
                to="/dashboard"
                aria-label="Open dashboard"
                title="Open dashboard"
                className="h-12 w-12 rounded-full bg-[#151513] text-[#f8f7f2] flex items-center justify-center hover:bg-[#6f6d4c] transition-colors shrink-0"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div className="lg:col-span-7 px-5 sm:px-8 lg:px-10 py-10 flex flex-col justify-between gap-8">
            <div className="h-[3px] w-full bg-[#151513]" aria-hidden="true" />
            <div className="grid grid-cols-2 gap-8">
              <div className="flex items-baseline gap-3">
                <span className="font-display text-4xl sm:text-5xl font-semibold tracking-[-0.04em] text-[#151513] tabular-nums">
                  {statOneValue}
                  <span className="text-[#8f8c5f] font-normal">+</span>
                </span>
                <span className="font-mono text-[10px] leading-tight tracking-[0.05em] text-[#5a5850]">
                  {statOneLabel}
                </span>
              </div>
              <div className="flex items-baseline gap-3">
                <span className="font-display text-4xl sm:text-5xl font-semibold tracking-[-0.04em] text-[#151513] tabular-nums">
                  {statTwoValue}
                  <span className="text-[#8f8c5f] font-normal">+</span>
                </span>
                <span className="font-mono text-[10px] leading-tight tracking-[0.05em] text-[#5a5850]">
                  {statTwoLabel}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Row 3: Soft Grey Corner Note Block (matches image_f47a86fd bottom left) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 border-t border-[#d9d5c8]">
          <div className="lg:col-span-4 bg-[#e4e4e2] p-6 sm:p-7 flex flex-col justify-between gap-6 border-b lg:border-b-0 lg:border-r border-[#d9d5c8]">
            <div className="flex items-start gap-2.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#151513] mt-1 shrink-0" aria-hidden="true" />
              <p className="font-mono text-[10.5px] leading-[1.45] tracking-[0.02em] text-[#151513]">
                {noteText}
              </p>
            </div>
            <div className="flex items-center justify-between">
              <CloverMark variant="solid" color="#151513" className="h-5 w-5" />
              <span className="font-mono text-[10px] text-[#5a5850]">(PRIVACY FIRST)</span>
            </div>
          </div>

          <div className="lg:col-span-8 p-6 sm:p-8 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <p className="font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
                (UNIFIED STATUS SYSTEM)
              </p>
              <p className="text-sm text-[#4f4d46]">
                Every route reports one consistent outcome set: Verify (green), Review (amber), or Reject (red).
              </p>
            </div>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 border border-[#151513] px-4 py-2 font-mono text-[10px] font-semibold tracking-[0.06em] text-[#151513] hover:bg-[#151513] hover:text-[#f8f7f2] transition-colors whitespace-nowrap"
            >
              <span>OPEN DASHBOARD</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}

export function EditorialDarkFooter({
  maxWidthClass = 'max-w-[1400px]',
}: {
  maxWidthClass?: string;
}) {
  return (
    <footer className="relative z-10 bg-[#12110f] text-[#f8f7f2] overflow-hidden">
      <div className={`mx-auto ${maxWidthClass} px-5 sm:px-8 lg:px-10 pt-14 sm:pt-20 pb-12 space-y-16`}>
        {/* Top Row: Graduated Headline + Twin Giant Blush & Olive Circles (image_32caa7ef) */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-10">
          <h2 className="font-display text-[clamp(2.85rem,6.5vw,5.5rem)] font-medium tracking-[-0.045em] leading-[0.9]">
            <span className="block text-[#f2bccd]">ready to</span>
            <span className="block">
              <span className="text-[#f8f7f2]">verify </span>
              <span className="text-[#4a4842]">the</span>
            </span>
            <span className="block text-[#4a4842]">human?</span>
          </h2>

          <div className="flex items-center shrink-0">
            <Link
              to="/verdict"
              aria-label="Verify a signed verdict"
              className="relative h-28 w-28 sm:h-36 sm:w-36 rounded-full bg-[#f2bccd] flex items-center justify-center hover:scale-[1.03] transition-transform"
            >
              <span className="h-[74%] w-[74%] rounded-full border border-[#12110f]/35" aria-hidden="true" />
            </Link>
            <Link
              to="/dashboard"
              aria-label="Open dashboard"
              title="Open dashboard"
              className="-ml-3 h-28 w-28 sm:h-36 sm:w-36 rounded-full bg-[#9e9b6e] text-[#12110f] flex items-center justify-center hover:bg-[#b5b284] hover:scale-[1.03] transition-all"
            >
              <ArrowRight className="h-9 w-9 sm:h-11 sm:w-11 stroke-[2]" aria-hidden="true" />
            </Link>
          </div>
        </div>

        {/* Middle Row: Right-aligned micro note + 3-column link grid */}
        <div className="space-y-10 border-t border-white/10 pt-10">
          <div className="flex flex-wrap items-center justify-between gap-6">
            <OliveGlobeSwitch />
            <p className="font-mono text-[10px] leading-[1.5] tracking-[0.04em] text-white/70 max-w-xs lg:text-right">
              EXPLICIT CONSENT, TRANSIENT MEDIA PROCESSING, AND TAMPER-EVIDENT VERDICTS WITH ZERO BROWSER STORAGE.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-8 font-mono text-[11px] tracking-[0.05em]">
            <div className="space-y-3">
              <p className="text-white/40">(VERIFY)</p>
              <ul className="space-y-2 text-white/80">
                <li><Link to="/dashboard" className="hover:text-[#f2bccd] transition-colors">START CHECK</Link></li>
                <li><Link to="/live-check" className="hover:text-[#f2bccd] transition-colors">LIVE CALL</Link></li>
                <li><Link to="/liveness" className="hover:text-[#f2bccd] transition-colors">LIVENESS</Link></li>
                <li><Link to="/fallback" className="hover:text-[#f2bccd] transition-colors">CODE FALLBACK</Link></li>
              </ul>
            </div>

            <div className="space-y-3">
              <p className="text-white/40">(TOOLS)</p>
              <ul className="space-y-2 text-white/80">
                <li><Link to="/check-message" className="hover:text-[#f2bccd] transition-colors">MESSAGE CHECK</Link></li>
                <li><Link to="/verdict" className="hover:text-[#f2bccd] transition-colors">VERIFY VERDICT</Link></li>
                <li><Link to="/" className="hover:text-[#f2bccd] transition-colors">DEMO LAUNCHER</Link></li>
              </ul>
            </div>

            <div className="space-y-3 col-span-2 sm:col-span-1">
              <p className="text-white/40">(PLATFORM)</p>
              <ul className="space-y-2 text-white/80">
                <li><Link to="/dashboard" className="hover:text-[#f2bccd] transition-colors">ADMIN DASHBOARD ↗</Link></li>
                <li><Link to="/consent?scenario=finance" className="hover:text-[#f2bccd] transition-colors">FINANCE DEMO ↗</Link></li>
                <li><Link to="/consent?scenario=hiring" className="hover:text-[#f2bccd] transition-colors">HIRING DEMO ↗</Link></li>
                <li><Link to="/consent?scenario=helpdesk" className="hover:text-[#f2bccd] transition-colors">HELP-DESK DEMO ↗</Link></li>
              </ul>
            </div>
          </div>
        </div>

        {/* Oversized Bottom Bar (matches image_32caa7ef bottom split bar without fake contact info) */}
        <div className="pt-8 border-t border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
          <Link
            to="/"
            className="font-display text-2xl sm:text-4xl font-semibold tracking-[-0.04em] text-[#f8f7f2] hover:text-[#f2bccd] transition-colors"
          >
            Proving You Are Human
          </Link>

          <Link
            to="/dashboard"
            aria-label="Open dashboard"
            title="Open dashboard"
            className="h-9 w-9 bg-[#9e9b6e] text-[#12110f] flex items-center justify-center hover:bg-[#f2bccd] transition-colors shrink-0 self-start sm:self-center"
          >
            <Plus className="h-5 w-5" aria-hidden="true" />
          </Link>

          <Link
            to="/verdict"
            className="font-display text-2xl sm:text-4xl font-medium tracking-[-0.04em] text-[#f8f7f2]/85 hover:text-[#f2bccd] transition-colors"
          >
            Verify a verdict →
          </Link>
        </div>
      </div>
    </footer>
  );
}
