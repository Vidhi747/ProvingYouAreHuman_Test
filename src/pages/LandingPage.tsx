import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Globe, Minus, Plus } from 'lucide-react';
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
} from '../components/layout/EditorialPrimitives';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { SCENARIO_LIST } from '../utils/status';
import { useAppContext } from '../context/AppContext';
import type { DemoScenarioId } from '../types/verdict';

const HERO_IMG = '/src/assets/images/hero_human_portrait_1798017951398.jpg';
const LENS_IMG = '/src/assets/images/inline_studio_lens_1798017951076.jpg';
const CALL_IMG = '/src/assets/images/inline_voice_call_1798017954298.jpg';
const DEMO_BACKDROP_IMG = '/src/assets/images/demo_band_backdrop_1798017953793.jpg';

const SIGNALS = [
  {
    id: 'lipsync',
    code: '01',
    label: 'Lip-sync coherence',
    detail: 'Flags timing mismatches when lip motion lags behind or drifts from spoken audio.',
    example: 'Lip movements do not match the audio.',
    status: 'REJECT' as const,
  },
  {
    id: 'audio',
    code: '02',
    label: 'Vocal cadence',
    detail: 'Monitors acoustic consistency to surface synthetic speech artifacts during live calls.',
    example: 'Unusual audio pattern detected.',
    status: 'REVIEW' as const,
  },
  {
    id: 'liveness',
    code: '03',
    label: 'Challenge liveness',
    detail: 'Randomized prompts with a live countdown confirm responsive human presence.',
    example: 'Liveness prompt completed within countdown.',
    status: 'VERIFY' as const,
  },
  {
    id: 'integrity',
    code: '04',
    label: 'Frame integrity',
    detail: 'Highlights splicing, unusual compression, or low-light uncertainty before a verdict is finalized.',
    example: 'Verification requires additional review.',
    status: 'REVIEW' as const,
  },
  {
    id: 'fallback',
    code: '05',
    label: 'Non-biometric route',
    detail: 'Gives every participant who declines camera or mic access a code-based alternative.',
    example: 'One-time code fallback verified without biometrics.',
    status: 'VERIFY' as const,
  },
];

const FAQS = [
  {
    q: 'Are webcam frames or voice recordings stored in my browser?',
    a: 'No. Proving You Are Human never saves raw video frames or microphone audio in localStorage, sessionStorage, or the admin dashboard. Media tracks are stopped immediately when you leave or end verification.',
  },
  {
    q: 'What happens if someone declines biometric verification?',
    a: 'Nobody is blocked. Declining consent immediately routes the participant to the non-biometric fallback screen to complete verification using the backend-supplied one-time code method.',
  },
  {
    q: 'Does a valid signed verdict guarantee a person’s identity?',
    a: 'No. A valid cryptographic signature establishes that the issued verdict is authentic and unaltered within its validity window. It should be evaluated alongside the verdict status, risk level, and listed reasons.',
  },
  {
    q: 'Can we demonstrate the full workflow before connecting our backend?',
    a: 'Yes. Demo mode uses a separate mock API layer covering consent, live stream alerts, liveness prompts, message screening, signed verdict validation, and real-time admin analytics.',
  },
  {
    q: 'How are the three verification states used across the platform?',
    a: 'Every screen uses one consistent color and label system: VERIFY (green) for expected human signals, REVIEW (amber) when additional confirmation is needed, and REJECT (red) for high-risk synthetic or spoofed signals.',
  },
];

export function LandingPage() {
  const navigate = useNavigate();
  const { apiMode, setActiveScenario } = useAppContext();
  const [activeSignalId, setActiveSignalId] = useState<string>('lipsync');
  const [openFaq, setOpenFaq] = useState<number>(0);

  const activeSignal = SIGNALS.find((s) => s.id === activeSignalId) ?? SIGNALS[0];

  const handleLaunchScenario = (scenarioId: DemoScenarioId) => {
    setActiveScenario(scenarioId);
    navigate(`/consent?scenario=${scenarioId}`);
  };

  return (
    <div className="min-h-screen bg-[#f8f7f2] text-[#151513] relative">
      {/* Subtle architectural background vertical guide lines */}
      <div
        className="pointer-events-none fixed inset-0 z-0 hidden xl:flex justify-center"
        aria-hidden="true"
      >
        <div className="w-full max-w-[1400px] h-full grid grid-cols-4">
          <div className="border-r border-[#e4e0d4]" />
          <div className="border-r border-[#e4e0d4]" />
          <div className="border-r border-[#e4e0d4]" />
          <div />
        </div>
      </div>

      {/* 1. STRUCTURAL IVORY HEADER */}
      <EditorialHeader maxWidthClass="max-w-[1400px]" />

      {/* 2. FULL-BLEED EDITORIAL PORTRAIT HERO WITH FLOATING WHITE CALLOUT CARD (image_34c13d9f) */}
      <section className="relative z-10 border-b border-[#d9d5c8] bg-[#e9e5d8] overflow-hidden">
        <div className="relative mx-auto max-w-[1400px] min-h-[72vh] max-h-[760px] flex flex-col justify-end">
          <img
            src={HERO_IMG}
            alt="Real person bathed in soft natural light"
            referrerPolicy="no-referrer"
            className="absolute inset-0 h-full w-full object-cover object-center"
          />
          {/* Subtle olive-ivory edge veil for editorial warmth */}
          <div
            className="absolute inset-0 bg-gradient-to-t from-[#151513]/45 via-transparent to-[#d6d1b0]/25"
            aria-hidden="true"
          />

          {/* Top-left subtle bracket label */}
          <div className="relative z-10 mb-auto p-5 sm:p-8 lg:p-10 flex items-start justify-between gap-4">
            <span className="inline-flex items-center gap-2 bg-[#f8f7f2]/92 backdrop-blur-sm border border-[#d9d5c8] px-3 py-1.5 font-mono text-[10px] tracking-[0.08em] text-[#151513]">
              <CloverMark variant="solid" color="#efb0d4" className="h-3 w-3" />
              <span>(HUMAN VERIFICATION PLATFORM)</span>
            </span>
            <OliveGlobeSwitch className="shadow-sm" />
          </div>

          {/* Floating Bottom-Right Editorial White Callout Card (exact layout of reference) */}
          <div className="relative z-10 px-5 sm:px-8 lg:px-10 pb-8 sm:pb-12 flex flex-col lg:flex-row lg:items-end justify-between gap-8">
            <h1 className="font-display text-[clamp(2.85rem,6.5vw,5.4rem)] font-semibold tracking-[-0.045em] leading-[0.88] text-[#f8f7f2] drop-shadow-[0_2px_16px_rgba(0,0,0,0.28)] max-w-2xl">
              <span className="block text-[#f6c8d7]">human,</span>
              <span className="block">verified.</span>
            </h1>

            <div className="w-full max-w-[440px] bg-[#f8f7f2] border border-[#151513]/15 grid grid-cols-[1fr_118px] sm:grid-cols-[1fr_138px] shadow-[0_14px_38px_rgba(21,21,19,0.16)] overflow-hidden shrink-0">
              <div className="p-5 sm:p-6 flex flex-col justify-between gap-6">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-mono text-[10px] leading-[1.45] tracking-[0.03em] text-[#151513]">
                    DEEPFAKES SOUND REAL. VERIFY LIVE CALLS, MESSAGES, AND SIGNED VERDICTS WITH ZERO RAW STORAGE.
                  </p>
                  <Globe className="h-4 w-4 text-[#8e8b80] shrink-0 mt-0.5" aria-hidden="true" />
                </div>

                <div className="flex items-center justify-between gap-3 pt-2 border-t border-[#e4e0d4]">
                  <span className="font-display text-sm font-bold tracking-[-0.04em] text-[#151513]">
                    Pyah<span className="text-[#82c0d8]">·</span>
                  </span>
                  <Link
                    to="/consent"
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#6f6d4c] hover:bg-[#151513] px-4 py-1.5 font-mono text-[9.5px] font-semibold tracking-[0.07em] text-[#f8f7f2] transition-colors whitespace-nowrap"
                  >
                    <span>START CHECK</span>
                    <ArrowRight className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </div>
              </div>

              <div className="relative bg-[#1f1e1a] border-l border-[#d9d5c8] overflow-hidden">
                <img
                  src={LENS_IMG}
                  alt="Optical camera verification lens"
                  referrerPolicy="no-referrer"
                  className="h-full w-full object-cover grayscale contrast-125 opacity-90"
                />
                <span
                  className="absolute bottom-2 left-2 font-mono text-[8.5px] tracking-[0.08em] text-white/85"
                >
                  VER / 01
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Sage-Olive Ribbon Strip */}
        <div className="bg-[#a4a174] border-t border-[#8b885e] text-[#151513]">
          <div className="mx-auto max-w-[1400px] px-5 sm:px-8 lg:px-10 py-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 font-mono text-[10px] sm:text-[11px] tracking-[0.06em]">
            <span>PROVING YOU ARE HUMAN</span>
            <span>{apiMode === 'mock' ? 'DEMO MODE ACTIVE' : 'LIVE API MODE'}</span>
            <span>EXPLICIT CONSENT REQUIRED</span>
            <span>ZERO RAW BIOMETRICS STORED</span>
          </div>
        </div>
      </section>

      {/* 3. OVERSIZED GRADUATED TYPOGRAPHY MANIFESTO WITH RULER TICKS & MOTIF (image_34c13d9f bottom-left & right) */}
      <section className="relative z-10 border-b border-[#d9d5c8] overflow-hidden">
        <span
          className="pointer-events-none select-none absolute right-2 top-8 font-display font-bold text-[clamp(8rem,18vw,17rem)] tracking-[-0.06em] leading-none text-[#ece9dc]"
          aria-hidden="true"
        >
          2L4
        </span>

        <div className="relative mx-auto max-w-[1400px] px-5 sm:px-8 lg:px-10 py-14 sm:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
          <div className="lg:col-span-8">
            <h2 className="font-display text-[clamp(2.5rem,5.9vw,5rem)] font-medium tracking-[-0.045em] leading-[0.94]">
              <span className="block text-[#f0b8ca]">collection of</span>
              <span className="block text-[#f0b8ca]">live signals,</span>
              <span className="block text-[#151513]">checks and verdicts</span>
              <span className="inline-flex items-center gap-3 flex-wrap text-[#151513]">
                <span>that prove</span>
                <CloverMark variant="outline-badge" color="#82c0d8" className="h-10 w-10 sm:h-12 sm:w-12" />
              </span>
              <span className="block text-[#8c897f]">synthetic deepfakes</span>
              <span className="block text-[#b8b5ab]">cannot impersonate</span>
              <span className="block text-[#cac7be]">real people.</span>
            </h2>
          </div>

          <div className="lg:col-span-4 flex flex-col justify-between gap-12 lg:pl-6 lg:min-h-[420px] relative">
            <div className="flex items-start justify-between gap-6">
              <RulerTicks count={15} label="EXPLICIT CONSENT" className="h-[340px]" />
              <div className="flex flex-col items-end gap-12 ml-auto pt-4">
                <OliveGlobeSwitch />
                <PinkOutlineMark className="h-24 w-24 sm:h-28 sm:w-28" label="V" />
                <div className="text-right space-y-1.5 pt-2">
                  <p className="font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
                    (QUICK ROUTES)
                  </p>
                  <div className="flex flex-col items-end gap-1.5 text-xs font-medium text-[#151513]">
                    <Link to="/check-message" className="hover:underline underline-offset-4">Message Check ↗</Link>
                    <Link to="/liveness" className="hover:underline underline-offset-4">Liveness Prompt ↗</Link>
                    <Link to="/verdict" className="hover:underline underline-offset-4">Verify Verdict ↗</Link>
                    <Link to="/dashboard" className="hover:underline underline-offset-4">Admin Dashboard ↗</Link>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Blush Divider with Square Sage-Olive + */}
      <BlushDivider to="/dashboard" label="Open dashboard" />

      {/* 4. INDEX STRIP ©2026 */}
      <section className="relative z-10 border-b border-[#d9d5c8] bg-[#f8f7f2]">
        <div className="mx-auto max-w-[1400px] px-5 sm:px-8 lg:px-10 py-6 grid grid-cols-2 md:grid-cols-4 gap-6 items-start">
          <div>
            <p className="font-mono text-[10px] tracking-[0.08em] text-[#5a5850]">(THE PLATFORM)</p>
            <p className="font-display text-2xl sm:text-3xl font-bold tracking-[-0.04em] text-[#151513] mt-1">
              ©{new Date().getFullYear()}
            </p>
          </div>
          <div className="space-y-1 font-mono text-[10.5px] tracking-[0.04em] text-[#4f4d46]">
            <Link to="/consent" className="block hover:text-[#151513]">01 / CONSENT</Link>
            <Link to="/live-check" className="block hover:text-[#151513]">02 / LIVE CHECK</Link>
            <Link to="/liveness" className="block hover:text-[#151513]">03 / LIVENESS</Link>
          </div>
          <div className="space-y-1 font-mono text-[10.5px] tracking-[0.04em] text-[#4f4d46]">
            <Link to="/fallback" className="block hover:text-[#151513]">04 / CODE FALLBACK</Link>
            <Link to="/check-message" className="block hover:text-[#151513]">05 / MESSAGE CHECK</Link>
            <Link to="/verdict" className="block hover:text-[#151513]">06 / SIGNED VERDICT</Link>
          </div>
          <div className="space-y-1 font-mono text-[10.5px] tracking-[0.04em] text-[#4f4d46] md:text-right">
            <Link to="/dashboard" className="block hover:text-[#151513] font-semibold text-[#151513]">ADMIN DASHBOARD ↗</Link>
            <span className="block text-[#8c897f]">ZERO RAW STORAGE</span>
          </div>
        </div>
      </section>

      {/* 5. PHILOSOPHY PORTRAIT + BLUSH/INK HEADLINE BAND (image_34c13d9f top-right panel) */}
      <section className="relative z-10 border-b border-[#d9d5c8] bg-[#f8f7f2] overflow-hidden">
        <div className="mx-auto max-w-[1400px] px-5 sm:px-8 lg:px-10 py-14 sm:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5 space-y-5">
            <div className="flex items-center gap-2.5 font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
              <CloverMark variant="outline-badge" color="#82c0d8" className="h-5 w-5" />
              <span>(OUR PRINCIPLE)</span>
            </div>
            <div className="relative aspect-[4/3] bg-[#e4e4e2] border border-[#d9d5c8] overflow-hidden">
              <img
                src={CALL_IMG}
                alt="Participant speaking during a live video call"
                referrerPolicy="no-referrer"
                className="h-full w-full object-cover"
              />
            </div>
            <div className="flex items-start gap-2.5 max-w-sm">
              <span className="h-2.5 w-2.5 rounded-full bg-[#151513] mt-1 shrink-0" aria-hidden="true" />
              <p className="font-mono text-[10px] leading-[1.45] text-[#4f4d46]">
                EXPLICIT CONSENT, TRANSIENT SIGNALS, AND AN ALWAYS-OPEN NON-BIOMETRIC CODE FALLBACK.
              </p>
            </div>
          </div>

          <div className="lg:col-span-7 flex flex-col justify-between gap-10 lg:pl-8">
            <h2 className="font-display text-[clamp(2.5rem,5.4vw,4.65rem)] font-medium tracking-[-0.045em] leading-[0.94]">
              <span className="block text-[#f0b8ca]">human</span>
              <span className="block text-[#151513]">is the only</span>
              <span className="block text-[#151513]">signal that</span>
              <span className="inline-flex items-center gap-2 text-[#151513]">
                <span>outlasts</span>
                <span className="inline-flex h-10 w-10 sm:h-12 sm:w-12 rounded-full border-2 border-[#7b7a4f] text-[#7b7a4f] items-center justify-center font-display text-lg font-bold">
                  V
                </span>
              </span>
              <span className="block text-[#b5b2a7]">every spoof,</span>
              <span className="block text-[#cdcac0]">every call.</span>
            </h2>

            <div className="flex items-center justify-between pt-6 border-t border-[#d9d5c8]">
              <span className="font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
                (RULE NO. 01 — PRIVACY BY DESIGN)
              </span>
              <Link
                to="/dashboard"
                aria-label="Open dashboard"
                title="Open dashboard"
                className="h-10 w-10 flex items-center justify-center text-[#151513] hover:bg-[#151513] hover:text-[#f8f7f2] transition-colors"
              >
                <Plus className="h-6 w-6" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* 6. BOLD 50/50 CHARCOAL SPLIT BAND (image_15a2a772) */}
      <EditorialCharcoalSplit
        imageSrc={DEMO_BACKDROP_IMG}
        imageAlt="Modern verification workspace"
        bracketLabel="[VERIFICATION DESK]"
        headlineLines={['the', 'live', 'human', 'check']}
        metaRight="WEBCAM · AUDIO · LIVENESS"
        ctaLabel="START LIVE CHECK"
        ctaTo="/consent"
        bottomLead="Real-time checks,"
        bottomStrong="24/7 — Zero storage"
      />

      {/* 7. INTERACTIVE DEMO LAUNCHER + SIGNAL INSPECTOR (SWISS GRID) */}
      <section className="relative z-10 border-b border-[#d9d5c8] bg-[#f8f7f2]">
        <div className="mx-auto max-w-[1400px] px-5 sm:px-8 lg:px-10 py-14 sm:py-20 space-y-14">
          {/* Interactive Demo Launcher */}
          <div className="space-y-8">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#d9d5c8] pb-6">
              <div className="space-y-2">
                <p className="font-mono text-[10px] tracking-[0.08em] text-[#5a5850]">
                  (INTERACTIVE DEMO LAUNCHER)
                </p>
                <h2 className="font-display text-3xl sm:text-5xl font-medium tracking-[-0.04em] leading-none text-[#151513]">
                  Run a live <span className="text-[#e7aec0]">scenario.</span>
                </h2>
              </div>
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 border border-[#151513] px-4 py-2 font-mono text-[10.5px] font-semibold tracking-[0.06em] text-[#151513] hover:bg-[#151513] hover:text-[#f8f7f2] transition-colors self-start md:self-auto"
              >
                <span>OPEN DASHBOARD</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 border border-[#d9d5c8] divide-y md:divide-y-0 md:divide-x divide-[#d9d5c8] bg-white">
              {SCENARIO_LIST.map((scenario, idx) => (
                <div key={scenario.id} className="p-6 sm:p-8 flex flex-col justify-between gap-8">
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-3">
                      <span className="font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
                        0{idx + 1} / {scenario.audience.toUpperCase()}
                      </span>
                      <VerdictBadge status={scenario.expectedOutcome} size="sm" />
                    </div>
                    <h3 className="font-display text-2xl font-semibold tracking-[-0.03em] text-[#151513]">
                      {scenario.title}
                    </h3>
                    <p className="text-sm text-[#4f4d46] leading-relaxed">{scenario.description}</p>
                    <p className="font-mono text-[11px] text-[#5a5850] pt-3 border-t border-[#e4e0d4]">
                      “{scenario.sampleSignalMessage}”
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleLaunchScenario(scenario.id)}
                    className="inline-flex items-center justify-between w-full rounded-full bg-[#151513] hover:bg-[#6f6d4c] px-5 py-2.5 font-mono text-[10.5px] font-semibold tracking-[0.06em] text-[#f8f7f2] transition-colors cursor-pointer"
                  >
                    <span>RUN {scenario.shortTitle.toUpperCase()} DEMO</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Interactive Signal Anatomy Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-12 border border-[#151513] bg-[#f8f7f2]">
            <div className="lg:col-span-5 border-b lg:border-b-0 lg:border-r border-[#151513] divide-y divide-[#d9d5c8]">
              <div className="px-6 py-4 bg-[#e4e4e2] flex items-center justify-between">
                <span className="font-mono text-[10px] tracking-[0.08em] text-[#151513]">
                  (DETECTION SIGNALS)
                </span>
                <CloverMark variant="solid" color="#151513" className="h-4 w-4" />
              </div>
              {SIGNALS.map((sig) => {
                const active = sig.id === activeSignalId;
                return (
                  <button
                    key={sig.id}
                    type="button"
                    onClick={() => setActiveSignalId(sig.id)}
                    className={`w-full px-6 py-4 flex items-center justify-between gap-4 text-left transition-colors cursor-pointer ${
                      active ? 'bg-[#151513] text-[#f8f7f2]' : 'bg-white text-[#151513] hover:bg-[#f3f1ea]'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <span className={`font-mono text-[10px] ${active ? 'text-[#f2bccd]' : 'text-[#8c897f]'}`}>
                        {sig.code}
                      </span>
                      <span className="font-display text-base font-medium">{sig.label}</span>
                    </div>
                    <VerdictBadge
                      status={sig.status}
                      tone={active ? 'dark' : 'light'}
                      variant="inline"
                      size="sm"
                    />
                  </button>
                );
              })}
            </div>

            <div className="lg:col-span-7 p-6 sm:p-10 bg-white flex flex-col justify-between gap-8">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#e4e0d4] pb-6">
                <div className="space-y-1">
                  <p className="font-mono text-[10px] tracking-[0.08em] text-[#5a5850]">
                    SIGNAL {activeSignal.code} / UNIFIED STATUS
                  </p>
                  <h3 className="font-display text-3xl sm:text-4xl font-medium tracking-[-0.035em] text-[#151513]">
                    {activeSignal.label}
                  </h3>
                </div>
                <VerdictBadge status={activeSignal.status} size="lg" />
              </div>

              <div className="space-y-4">
                <p className="text-base text-[#4f4d46] leading-relaxed max-w-xl">
                  {activeSignal.detail}
                </p>
                <div className="border border-[#d9d5c8] bg-[#f8f7f2] px-5 py-4 flex flex-wrap items-center justify-between gap-3">
                  <span className="font-mono text-[10px] tracking-[0.06em] text-[#5a5850]">
                    EXAMPLE ALERT WORDING
                  </span>
                  <span className="text-sm font-medium text-[#151513]">
                    “{activeSignal.example}”
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-4 border-t border-[#e4e0d4]">
                <Link
                  to="/consent"
                  className="inline-flex items-center gap-2 rounded-full bg-[#6f6d4c] hover:bg-[#151513] px-5 py-2.5 font-mono text-[10.5px] font-semibold tracking-[0.07em] text-[#f8f7f2] transition-colors"
                >
                  <span>TEST LIVE</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
                <Link
                  to="/check-message"
                  className="inline-flex items-center gap-2 border border-[#151513] px-5 py-2 font-mono text-[10.5px] font-semibold tracking-[0.06em] text-[#151513] hover:bg-[#f3f1ea] transition-colors"
                >
                  <span>CHECK A MESSAGE</span>
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Blush Divider */}
      <BlushDivider to="/dashboard" label="Open dashboard" />

      {/* 8. OVERSIZED BLUSH-PINK METRIC & STAGGERED PROOF BAND (image_f47a86fd) */}
      <EditorialProofBand
        metricValue="0"
        metricCaption="RAW FRAMES OR AUDIO STORED LOCALLY"
        statOneValue="3"
        statOneLabel="VERDICT / STATES"
        statTwoValue="3"
        statTwoLabel="DEMO / SCENARIOS"
      />

      {/* 9. FAQ ACCORDION IN EDITORIAL GRID */}
      <section className="relative z-10 bg-[#f8f7f2] border-b border-[#d9d5c8]">
        <div className="mx-auto max-w-[1400px] px-5 sm:px-8 lg:px-10 py-14 sm:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10">
          <div className="lg:col-span-4 space-y-4">
            <div className="flex items-center gap-2 font-mono text-[10px] tracking-[0.08em] text-[#5a5850]">
              <CloverMark variant="outline-badge" color="#82c0d8" className="h-5 w-5" />
              <span>(QUESTIONS)</span>
            </div>
            <h2 className="font-display text-3xl sm:text-4xl font-medium tracking-[-0.04em] leading-tight text-[#151513]">
              Answers, <span className="text-[#9e9b91]">plainly.</span>
            </h2>
            <p className="text-sm text-[#4f4d46] leading-relaxed max-w-xs">
              Need to inspect a suspicious link or verify a signed token? Open either tool directly without logging in.
            </p>
          </div>

          <div className="lg:col-span-8 divide-y divide-[#d9d5c8] border-y border-[#d9d5c8]">
            {FAQS.map((item, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div key={item.q}>
                  <button
                    type="button"
                    onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                    className="w-full py-5 flex items-center justify-between gap-4 text-left cursor-pointer"
                    aria-expanded={isOpen}
                  >
                    <span className="font-display text-base sm:text-lg font-medium text-[#151513]">
                      {item.q}
                    </span>
                    <span className="text-[#151513] shrink-0">
                      {isOpen ? <Minus className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
                    </span>
                  </button>
                  {isOpen && (
                    <p className="pb-5 text-sm text-[#4f4d46] leading-relaxed max-w-2xl">
                      {item.a}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 10. BOLD DEEP CHARCOAL CLOSING CTA + FOOTER (image_32caa7ef) */}
      <EditorialDarkFooter maxWidthClass="max-w-[1400px]" />
    </div>
  );
}
