import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Home,
  BarChart3,
  MessageSquareText,
  SlidersHorizontal,
  ShieldCheck,
  Plus,
  RefreshCw,
  ArrowLeft,
  ChevronRight,
  Bell,
} from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, Cell } from 'recharts';
import { VerdictBadge } from '../ui/VerdictBadge';
import { formatDateTime, formatTimeOnly } from '../../utils/formatters';
import { DEMO_SCENARIOS, LIFECYCLE_LABELS, METHOD_LABELS, RISK_LABELS } from '../../utils/status';
import type { DetectionSignalEvent, VerificationSessionRecord } from '../../types/session';
import type { ApiMode } from '../../types/api';

type MobileTab = 'home' | 'insights' | 'details';

interface MobileDashboardViewProps {
  apiMode: ApiMode;
  setApiMode: (mode: ApiMode) => void;
  sessions: VerificationSessionRecord[];
  logs: DetectionSignalEvent[];
  stats: {
    total: number;
    verified: number;
    review: number;
    rejected: number;
    verifyRate: number;
  };
  volumeChartData: Array<{ label: string; verify: number; review: number; reject: number }>;
  signalBreakdownData: Array<{ signal: string; count: number; color: string }>;
  liveFeedEnabled: boolean;
  setLiveFeedEnabled: (val: boolean) => void;
  onRefresh: () => void;
  isLoading: boolean;
}

export function MobileDashboardView({
  apiMode,
  setApiMode,
  sessions,
  logs,
  stats,
  volumeChartData,
  signalBreakdownData,
  liveFeedEnabled,
  setLiveFeedEnabled,
  onRefresh,
  isLoading,
}: MobileDashboardViewProps) {
  const [activeTab, setActiveTab] = useState<MobileTab>('home');
  const [focusedSession, setFocusedSession] = useState<VerificationSessionRecord | null>(null);
  const [onlyFlagged, setOnlyFlagged] = useState(false);

  const selected = focusedSession ?? sessions[0] ?? null;
  const visibleList = onlyFlagged ? sessions.filter((s) => s.verdict !== 'VERIFY') : sessions;
  const topHighlight = sessions[0] ?? null;
  const secondHighlight = sessions[1] ?? sessions[0] ?? null;

  const shortSessionCode = (id: string) => {
    const clean = id.replace(/[^A-Z0-9]/gi, '');
    return `**** ${clean.slice(-4)}`;
  };

  const weeklyBarData = volumeChartData.slice(-4).map((b, i) => ({
    name: b.label,
    total: b.verify + b.review + b.reject,
    isPeak: i === 1 || i === 2,
  }));

  // Color-blocked pastel canvas matching the mobile reference
  const canvasBg =
    activeTab === 'insights'
      ? 'bg-[#dff7f4]'
      : activeTab === 'details'
        ? 'bg-[#fde6c6]'
        : 'bg-[#d4d3f5]';

  const riskPercent =
    selected?.riskLevel === 'HIGH' ? 88 : selected?.riskLevel === 'MEDIUM' ? 54 : 18;

  const handleSelectSession = (session: VerificationSessionRecord) => {
    setFocusedSession(session);
    setActiveTab('details');
  };

  return (
    <div className={`min-h-screen pb-24 transition-colors duration-200 text-[#111111] ${canvasBg}`}>
      {/* Mobile Header */}
      <header className="px-5 pt-5 pb-3 flex items-center justify-between gap-3">
        {activeTab === 'details' ? (
          <button
            type="button"
            onClick={() => setActiveTab('home')}
            className="h-9 w-9 rounded-full bg-black/[0.06] flex items-center justify-center cursor-pointer"
            aria-label="Back to sessions"
          >
            <ArrowLeft className="h-4 w-4 text-[#111111]" />
          </button>
        ) : (
          <Link
            to="/"
            className="text-xs font-semibold tracking-tight text-[#111111] whitespace-nowrap"
          >
            Proving You Are Human
          </Link>
        )}

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onRefresh}
            className="h-9 w-9 rounded-full bg-white/75 flex items-center justify-center cursor-pointer"
            aria-label="Refresh sessions"
          >
            <RefreshCw className={`h-4 w-4 text-[#111111] ${isLoading ? 'animate-spin' : ''}`} />
          </button>
          <span className="h-9 w-9 rounded-full bg-[#111111] text-white text-xs font-semibold flex items-center justify-center shrink-0">
            VH
          </span>
        </div>
      </header>

      <div className="px-5 space-y-5">
        {/* SCREEN 1: HOME / SESSIONS (Lavender canvas + stacked Acid-Yellow & Matte Black cards) */}
        {activeTab === 'home' && (
          <>
            <div className="flex items-end justify-between gap-3 pt-1">
              <div className="space-y-0.5">
                <p className="text-xs text-[#3b3952]">
                  {apiMode === 'mock' ? 'Demo mode active' : 'Live API connected'}
                </p>
                <h1 className="font-display text-[30px] leading-[1.08] font-semibold tracking-tight text-[#111111]">
                  Your Sessions{' '}
                  <span className="font-normal text-[#6f6d8f]">({stats.total})</span>
                </h1>
              </div>

              <Link
                to="/consent"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#111111] whitespace-nowrap shrink-0 pb-1"
              >
                <span>New</span>
                <span className="h-7 w-7 rounded-full bg-[#111111] text-white flex items-center justify-center">
                  <Plus className="h-3.5 w-3.5" />
                </span>
              </Link>
            </div>

            {/* Stacked acid-yellow + matte-black hero cards */}
            <div className="relative pt-1">
              {secondHighlight && (
                <button
                  type="button"
                  onClick={() => handleSelectSession(secondHighlight)}
                  className="w-full text-left rounded-[22px] bg-[#f8e529] px-5 pt-4 pb-9 flex items-center justify-between gap-3 shadow-xs cursor-pointer"
                >
                  <div className="flex items-center gap-2">
                    <span className="h-5 w-5 rounded-full bg-[#111111] block" aria-hidden="true" />
                    <span className="h-5 w-5 -ml-3 rounded-full border-2 border-[#111111] bg-transparent block" aria-hidden="true" />
                    <span className="text-xs font-semibold text-[#111111] ml-1">
                      {DEMO_SCENARIOS[secondHighlight.scenario].shortTitle}
                    </span>
                  </div>
                  <span className="font-mono text-xs font-semibold text-[#111111] tabular-nums">
                    {shortSessionCode(secondHighlight.sessionId)}
                  </span>
                </button>
              )}

              {topHighlight && (
                <button
                  type="button"
                  onClick={() => handleSelectSession(topHighlight)}
                  className="relative -mt-6 w-full text-left rounded-[24px] bg-[#0c0c0c] text-white p-5 space-y-6 shadow-[0_14px_30px_rgba(12,12,12,0.22)] cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-xs text-white/75">
                      {METHOD_LABELS[topHighlight.method]}
                    </span>
                    <span className="font-mono text-xs text-white/90 tabular-nums">
                      {shortSessionCode(topHighlight.sessionId)}
                    </span>
                  </div>

                  <div className="flex items-end justify-between gap-3">
                    <div className="min-w-0 space-y-1">
                      <p className="text-[11px] uppercase tracking-wider text-white/45">
                        Latest check
                      </p>
                      <p className="font-display text-sm font-medium text-white truncate">
                        {topHighlight.channelLabel}
                      </p>
                    </div>
                    <VerdictBadge status={topHighlight.verdict} tone="dark" variant="solid" size="sm" />
                  </div>
                </button>
              )}
            </div>

            {/* Black / white segmented mode switch */}
            <div className="flex items-center justify-center">
              <div className="inline-flex items-center rounded-full bg-white p-1 shadow-xs">
                <button
                  type="button"
                  onClick={() => setApiMode('live')}
                  className={`px-5 py-1.5 rounded-full text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    apiMode === 'live' ? 'bg-[#111111] text-white' : 'text-[#55526b]'
                  }`}
                >
                  Live API
                </button>
                <button
                  type="button"
                  onClick={() => setApiMode('mock')}
                  className={`px-5 py-1.5 rounded-full text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    apiMode === 'mock' ? 'bg-[#111111] text-white' : 'text-[#55526b]'
                  }`}
                >
                  Demo
                </button>
              </div>
            </div>

            {/* Bold balance-style verification readout */}
            <div className="flex items-center justify-between gap-3 pt-1">
              <div>
                <p className="text-xs text-[#4b4866]">Clean verification rate</p>
                <p className="font-display text-[36px] leading-tight font-semibold tracking-tight tabular-nums text-[#111111]">
                  {stats.verifyRate}%
                </p>
              </div>
              <span className="rounded-full bg-[#c2c0ec] px-3 py-1 text-xs font-semibold text-[#111111] tabular-nums">
                {stats.verified} verified
              </span>
            </div>

            {/* Compact Sessions List */}
            <div className="space-y-2.5 pt-1">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-sm font-semibold text-[#111111]">
                  Recent Sessions
                </h2>
                <button
                  type="button"
                  onClick={() => setOnlyFlagged((prev) => !prev)}
                  className="text-xs font-medium text-[#3b3952] underline underline-offset-4 cursor-pointer"
                >
                  {onlyFlagged ? 'Show all' : 'Flagged only'}
                </button>
              </div>

              <div className="space-y-2">
                {visibleList.slice(0, 6).map((session) => (
                  <button
                    key={session.sessionId}
                    type="button"
                    onClick={() => handleSelectSession(session)}
                    className="w-full text-left rounded-2xl bg-white/85 px-4 py-3 flex items-center justify-between gap-3 active:scale-[0.99] transition-transform cursor-pointer"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span
                        className="h-9 w-9 rounded-full flex items-center justify-center text-xs font-bold shrink-0"
                        style={{
                          backgroundColor:
                            session.verdict === 'VERIFY'
                              ? '#ecfdf3'
                              : session.verdict === 'REVIEW'
                                ? '#fffbeb'
                                : '#fef2f2',
                          color:
                            session.verdict === 'VERIFY'
                              ? '#15803d'
                              : session.verdict === 'REVIEW'
                                ? '#b45309'
                                : '#b91c1c',
                        }}
                      >
                        {session.verdict.slice(0, 1)}
                      </span>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-[#111111] truncate">
                          {session.channelLabel}
                        </p>
                        <p className="text-[11px] text-[#5c5973] truncate">
                          {formatTimeOnly(session.createdAt)} · {DEMO_SCENARIOS[session.scenario].shortTitle}
                        </p>
                      </div>
                    </div>
                    <VerdictBadge status={session.verdict} size="sm" variant="inline" />
                  </button>
                ))}
              </div>
            </div>
          </>
        )}

        {/* SCREEN 2: INSIGHTS / ANALYTICS (Ice-mint canvas + matte-black vertical bar chart card) */}
        {activeTab === 'insights' && (
          <>
            <div className="flex items-center justify-between gap-3 pt-1">
              <h1 className="font-display text-[32px] leading-none font-semibold tracking-tight text-[#111111]">
                Insights
              </h1>
              <span className="rounded-full bg-white px-3 py-1.5 text-xs font-medium text-[#111111]">
                {apiMode === 'mock' ? 'Demo feed' : 'Live data'}
              </span>
            </div>

            {/* Signature matte black vertical pill bar chart card */}
            <div className="rounded-[28px] bg-[#0c0c0c] text-white p-5 space-y-5 shadow-[0_14px_30px_rgba(12,12,12,0.18)]">
              <div className="space-y-1">
                <p className="text-xs text-white/55">Total checks</p>
                <p className="font-display text-[34px] font-semibold tracking-tight tabular-nums leading-none">
                  {stats.total} sessions
                </p>
                <p className="text-xs text-[#4ade80] font-medium pt-0.5 tabular-nums">
                  {stats.verifyRate}% verified · {stats.review} review · {stats.rejected} rejected
                </p>
              </div>

              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weeklyBarData} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
                    <XAxis
                      dataKey="name"
                      axisLine={false}
                      tickLine={false}
                      tick={{ fontSize: 11, fill: 'rgba(255,255,255,0.6)' }}
                    />
                    <Bar dataKey="total" radius={[999, 999, 999, 999]} barSize={20}>
                      {weeklyBarData.map((entry, idx) => (
                        <Cell
                          key={`${entry.name}-${idx}`}
                          fill={entry.isPeak ? '#ffffff' : 'rgba(255,255,255,0.45)'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Signals This Week */}
            <div className="space-y-3 pt-1">
              <h2 className="font-display text-sm font-semibold text-[#111111]">
                Signal Breakdown
              </h2>
              <div className="space-y-2.5">
                {signalBreakdownData.slice(0, 4).map((sig) => (
                  <div
                    key={sig.signal}
                    className="rounded-2xl bg-white/80 px-4 py-3.5 flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span
                        className="h-2.5 w-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: sig.color }}
                        aria-hidden="true"
                      />
                      <span className="text-sm font-medium text-[#111111] truncate">
                        {sig.signal}
                      </span>
                    </div>
                    <span className="font-mono text-sm font-semibold text-[#111111] tabular-nums">
                      {sig.count}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Recent Detection Log Alerts */}
            <div className="space-y-2.5 pt-1">
              <h2 className="font-display text-sm font-semibold text-[#111111]">
                Latest Alerts
              </h2>
              <div className="space-y-2">
                {logs.slice(0, 3).map((entry) => (
                  <div
                    key={entry.id}
                    className="rounded-2xl bg-white/75 px-4 py-3 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-[#111111]">{entry.signal}</span>
                      <span className="font-mono text-[#52706d] tabular-nums">
                        {formatTimeOnly(entry.timestamp)}
                      </span>
                    </div>
                    <p className="text-xs text-[#3b4e4c] leading-snug">{entry.message}</p>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}

        {/* SCREEN 3: SESSION DETAILS & CONTROLS (Warm peach canvas + black summary card + toggles) */}
        {activeTab === 'details' && selected && (
          <>
            <div className="space-y-0.5 pt-1">
              <p className="font-mono text-xs text-[#6f573b]">{selected.sessionId}</p>
              <h1 className="font-display text-[30px] leading-tight font-semibold tracking-tight text-[#111111]">
                Session Details
              </h1>
            </div>

            {/* Matte black session card */}
            <div className="rounded-[26px] bg-[#0c0c0c] text-white p-5 space-y-6 shadow-[0_14px_30px_rgba(12,12,12,0.2)]">
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs text-white/75">
                  {LIFECYCLE_LABELS[selected.status]}
                </span>
                <span className="font-mono text-xs text-white/90 tabular-nums">
                  {shortSessionCode(selected.sessionId)}
                </span>
              </div>

              <div className="space-y-1">
                <p className="font-display text-lg font-semibold leading-snug">
                  {selected.channelLabel}
                </p>
                <p className="text-xs text-white/65 leading-relaxed">
                  {selected.reasons[0]}
                </p>
              </div>

              <div className="flex items-center justify-between gap-3 pt-1">
                <span className="text-[11px] text-white/55 tabular-nums">
                  {formatDateTime(selected.createdAt)}
                </span>
                <VerdictBadge status={selected.verdict} tone="dark" variant="solid" size="sm" />
              </div>
            </div>

            {/* Risk bar matching reference horizontal spend bar */}
            <div className="space-y-2 pt-1">
              <div className="flex items-baseline justify-between gap-2">
                <span className={`font-display text-xl font-semibold ${RISK_LABELS[selected.riskLevel].classNameLight}`}>
                  {RISK_LABELS[selected.riskLevel].label}
                </span>
                <span className="text-xs text-[#6f573b]">
                  {METHOD_LABELS[selected.method]}
                </span>
              </div>
              <div className="h-2 w-full rounded-full bg-[#e8cfa9] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[#111111] transition-all duration-300"
                  style={{ width: `${riskPercent}%` }}
                />
              </div>
            </div>

            {/* Tactile iOS-style toggle rows */}
            <div className="space-y-3 pt-1">
              <div className="rounded-2xl bg-white/70 px-4 py-3.5 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#111111]">Live stream feed</p>
                  <p className="text-xs text-[#6f573b]">Auto-refresh demo session logs</p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={liveFeedEnabled}
                  onClick={() => setLiveFeedEnabled(!liveFeedEnabled)}
                  className={`relative h-7 w-12 rounded-full transition-colors cursor-pointer shrink-0 ${
                    liveFeedEnabled ? 'bg-[#111111]' : 'bg-[#d6c2a5]'
                  }`}
                >
                  <span
                    className={`absolute top-1 h-5 w-5 rounded-full bg-white transition-transform ${
                      liveFeedEnabled ? 'translate-x-6' : 'translate-x-1'
                    }`}
                  />
                </button>
              </div>

              <div className="rounded-2xl bg-white/70 px-4 py-3.5 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#111111]">Demo API mode</p>
                  <p className="text-xs text-[#6f573b]">Use mock endpoints when offline</p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={apiMode === 'mock'}
                  onClick={() => setApiMode(apiMode === 'mock' ? 'live' : 'mock')}
                  className={`relative h-7 w-12 rounded-full transition-colors cursor-pointer shrink-0 ${
                    apiMode === 'mock' ? 'bg-[#111111]' : 'bg-[#d6c2a5]'
                  }`}
                >
                  <span
                    className={`absolute top-1 h-5 w-5 rounded-full bg-white transition-transform ${
                      apiMode === 'mock' ? 'translate-x-6' : 'translate-x-1'
                    }`}
                  />
                </button>
              </div>

              <Link
                to={`/verdict?token=${encodeURIComponent(selected.signedToken)}`}
                className="rounded-2xl bg-white/85 px-4 py-3.5 flex items-center justify-between gap-3 text-sm font-semibold text-[#111111]"
              >
                <span>Verify signed verdict</span>
                <ChevronRight className="h-4 w-4 text-[#6f573b]" />
              </Link>

              <Link
                to="/liveness"
                className="rounded-2xl bg-white/85 px-4 py-3.5 flex items-center justify-between gap-3 text-sm font-semibold text-[#111111]"
              >
                <span>Run liveness challenge</span>
                <ChevronRight className="h-4 w-4 text-[#6f573b]" />
              </Link>
            </div>
          </>
        )}
      </div>

      {/* Signature Mobile Bottom Dock with raised center black button */}
      <nav
        aria-label="Mobile dashboard navigation"
        className="fixed bottom-0 inset-x-0 z-40 px-4 pb-3 pt-1 pointer-events-none"
      >
        <div className="pointer-events-auto relative mx-auto max-w-md h-14 rounded-2xl bg-white shadow-[0_8px_28px_rgba(12,12,12,0.14)] px-4 flex items-center justify-between">
          <button
            type="button"
            onClick={() => setActiveTab('home')}
            className={`flex flex-col items-center justify-center p-2 cursor-pointer ${
              activeTab === 'home' ? 'text-[#111111]' : 'text-[#8e8e98]'
            }`}
            aria-label="Sessions home"
          >
            <Home className="h-5 w-5" />
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('insights')}
            className={`flex flex-col items-center justify-center p-2 cursor-pointer mr-8 ${
              activeTab === 'insights' ? 'text-[#111111]' : 'text-[#8e8e98]'
            }`}
            aria-label="Analytics insights"
          >
            <BarChart3 className="h-5 w-5" />
          </button>

          {/* Raised center circular black button -> Start Verification */}
          <Link
            to="/consent"
            aria-label="Start new verification"
            className="absolute left-1/2 -translate-x-1/2 -top-4 h-12 w-12 rounded-full bg-[#0c0c0c] text-white shadow-[0_8px_20px_rgba(12,12,12,0.28)] flex items-center justify-center"
          >
            <ShieldCheck className="h-5 w-5" />
          </Link>

          <Link
            to="/check-message"
            className="flex flex-col items-center justify-center p-2 text-[#8e8e98] hover:text-[#111111] ml-8"
            aria-label="Check message"
          >
            <MessageSquareText className="h-5 w-5" />
          </Link>

          <button
            type="button"
            onClick={() => setActiveTab('details')}
            className={`flex flex-col items-center justify-center p-2 cursor-pointer ${
              activeTab === 'details' ? 'text-[#111111]' : 'text-[#8e8e98]'
            }`}
            aria-label="Session details"
          >
            {logs.length > 0 && activeTab !== 'details' ? (
              <Bell className="h-5 w-5" />
            ) : (
              <SlidersHorizontal className="h-5 w-5" />
            )}
          </button>
        </div>
      </nav>
    </div>
  );
}
