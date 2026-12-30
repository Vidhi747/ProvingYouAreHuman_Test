import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Video,
  MessageSquareText,
  KeyRound,
  ShieldCheck,
  Search,
  RefreshCw,
  Pause,
  Play,
  Menu,
  X,
  ChevronRight,
  ChevronDown,
  Plus,
  LayoutGrid,
  Table2,
  Shield,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  Cell,
} from 'recharts';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { StatusState } from '../components/ui/StatusState';
import { SessionDetailDrawer } from '../components/dashboard/SessionDetailDrawer';
import { MobileDashboardView } from '../components/dashboard/MobileDashboardView';
import { useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import { mockApi } from '../services/mockApi';
import { formatDateTime, formatRelativeTime, formatTimeOnly } from '../utils/formatters';
import { DEMO_SCENARIOS, LIFECYCLE_LABELS, METHOD_LABELS, RISK_LABELS } from '../utils/status';
import type { DetectionSignalEvent, VerificationSessionRecord } from '../types/session';
import type { DemoScenarioId, RiskLevel, VerdictStatus } from '../types/verdict';

type VerdictFilter = 'ALL' | VerdictStatus;
type RiskFilter = 'ALL' | RiskLevel;
type DateFilter = 'ALL' | '24H' | '7D';
type ScenarioFilter = 'ALL' | DemoScenarioId;

const AVATAR_IMG = '/src/assets/images/footer_human_medallion_1798017953021.jpg';

const WAVE_BARS = [12, 22, 16, 30, 20, 38, 28, 44, 34, 24, 36, 18, 28, 40, 22, 14, 26, 18];

export function AdminDashboard() {
  const { apiMode, setApiMode } = useAppContext();

  const [sessions, setSessions] = useState<VerificationSessionRecord[]>([]);
  const [logs, setLogs] = useState<DetectionSignalEvent[]>([]);
  const [loadState, setLoadState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');

  // Filters
  const [verdictFilter, setVerdictFilter] = useState<VerdictFilter>('ALL');
  const [riskFilter, setRiskFilter] = useState<RiskFilter>('ALL');
  const [dateFilter, setDateFilter] = useState<DateFilter>('ALL');
  const [scenarioFilter, setScenarioFilter] = useState<ScenarioFilter>('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // View state
  const [viewMode, setViewMode] = useState<'cards' | 'table'>('cards');
  const [liveFeedEnabled, setLiveFeedEnabled] = useState(true);
  const [waveTick, setWaveTick] = useState(0);
  const [selectedSession, setSelectedSession] = useState<VerificationSessionRecord | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoadState('loading');
    setErrorMsg(null);
    try {
      const res = await apiService.listAdminSessions(apiMode);
      setSessions(res.sessions);
      setLogs(res.recentLogs);
      setLastUpdated(res.fetchedAt);
      setLoadState('ready');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to fetch verification sessions.');
      setLoadState('error');
    }
  }, [apiMode]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Simulate real-time incoming verification events strictly in Demo Mode when toggled on
  useEffect(() => {
    if (apiMode !== 'mock' || !liveFeedEnabled || loadState !== 'ready') return;
    const timer = window.setInterval(() => {
      const { session, log } = mockApi.simulateIncomingSession();
      setSessions((prev) => [session, ...prev].slice(0, 40));
      setLogs((prev) => [log, ...prev].slice(0, 50));
      setLastUpdated(new Date().toISOString());
    }, 6500);
    return () => window.clearInterval(timer);
  }, [apiMode, liveFeedEnabled, loadState]);

  // Gentle live waveform motion when stream feed is active
  useEffect(() => {
    if (!liveFeedEnabled) return;
    const id = window.setInterval(() => {
      setWaveTick((prev) => (prev + 1) % WAVE_BARS.length);
    }, 320);
    return () => window.clearInterval(id);
  }, [liveFeedEnabled]);

  const scenarioScopedSessions = useMemo(() => {
    if (scenarioFilter === 'ALL') return sessions;
    return sessions.filter((s) => s.scenario === scenarioFilter);
  }, [sessions, scenarioFilter]);

  const filteredSessions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const nowMs = Date.now();
    return scenarioScopedSessions.filter((s) => {
      if (verdictFilter !== 'ALL' && s.verdict !== verdictFilter) return false;
      if (riskFilter !== 'ALL' && s.riskLevel !== riskFilter) return false;
      if (dateFilter === '24H' && nowMs - new Date(s.createdAt).getTime() > 24 * 3_600_000) return false;
      if (dateFilter === '7D' && nowMs - new Date(s.createdAt).getTime() > 7 * 24 * 3_600_000) return false;
      if (q) {
        const hay = `${s.sessionId} ${s.verdictId} ${s.reasons.join(' ')} ${s.participantLabel} ${s.channelLabel}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [scenarioScopedSessions, verdictFilter, riskFilter, dateFilter, searchQuery]);

  const stats = useMemo(() => {
    const total = scenarioScopedSessions.length;
    const verified = scenarioScopedSessions.filter((s) => s.verdict === 'VERIFY').length;
    const review = scenarioScopedSessions.filter((s) => s.verdict === 'REVIEW').length;
    const rejected = scenarioScopedSessions.filter((s) => s.verdict === 'REJECT').length;
    const verifyRate = total > 0 ? Math.round((verified / total) * 100) : 0;
    return { total, verified, review, rejected, verifyRate };
  }, [scenarioScopedSessions]);

  const volumeChartData = useMemo(() => {
    const buckets: Array<{ label: string; verify: number; review: number; reject: number }> = [
      { label: '08:00', verify: 0, review: 0, reject: 0 },
      { label: '12:00', verify: 0, review: 0, reject: 0 },
      { label: '16:00', verify: 0, review: 0, reject: 0 },
      { label: '20:00', verify: 0, review: 0, reject: 0 },
      { label: 'Recent', verify: 0, review: 0, reject: 0 },
      { label: 'Live', verify: 0, review: 0, reject: 0 },
    ];
    scenarioScopedSessions.forEach((s, idx) => {
      const b = buckets[Math.min(buckets.length - 1, buckets.length - 1 - (idx % buckets.length))];
      if (s.verdict === 'VERIFY') b.verify += 1;
      else if (s.verdict === 'REVIEW') b.review += 1;
      else b.reject += 1;
    });
    return buckets;
  }, [scenarioScopedSessions]);

  const signalBreakdownData = useMemo(() => {
    const counts: Record<string, { signal: string; count: number; color: string }> = {
      'Lip-sync coherence': { signal: 'Lip-sync mismatch', count: 0, color: '#dc2626' },
      'Vocal cadence': { signal: 'Unusual audio', count: 0, color: '#d97706' },
      'Frame integrity': { signal: 'Frame anomaly', count: 0, color: '#b45309' },
      'Domain screening': { signal: 'Suspicious URL', count: 0, color: '#dc2626' },
      'Challenge liveness': { signal: 'Liveness check', count: 0, color: '#16a34a' },
    };
    logs.forEach((entry) => {
      if (counts[entry.signal]) {
        counts[entry.signal].count += 1;
      }
    });
    return Object.values(counts).sort((a, b) => b.count - a.count);
  }, [logs]);

  const handleOpenLogSession = (sessionId: string) => {
    const match = sessions.find((s) => s.sessionId === sessionId);
    if (match) setSelectedSession(match);
  };

  const getMethodIcon = (method: VerificationSessionRecord['method']) => {
    if (method === 'message_check') return MessageSquareText;
    if (method === 'non_biometric_code') return KeyRound;
    if (method === 'liveness_challenge') return ShieldCheck;
    return Video;
  };

  return (
    <>
      {/* Dedicated pastel-blocked mobile dashboard (< lg) */}
      <div className="lg:hidden">
        <MobileDashboardView
          apiMode={apiMode}
          setApiMode={setApiMode}
          sessions={scenarioScopedSessions}
          logs={logs}
          stats={stats}
          volumeChartData={volumeChartData}
          signalBreakdownData={signalBreakdownData}
          liveFeedEnabled={liveFeedEnabled}
          setLiveFeedEnabled={setLiveFeedEnabled}
          onRefresh={() => void loadData()}
          isLoading={loadState === 'loading'}
          errorMessage={loadState === 'error' ? (errorMsg ?? 'Unable to load verification sessions.') : null}
        />
      </div>

      {/* Warm-sand frosted 3-column bento desktop dashboard (lg+) */}
      <div className="hidden lg:block min-h-screen relative overflow-x-clip bg-gradient-to-br from-[#f3eee9] via-[#ebe4dd] to-[#e1d7cd] text-[#141210]">
      {/* Sculptural warm dune backdrop silhouettes echoing reference aesthetic */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden z-0" aria-hidden="true">
        <div className="absolute -top-28 -right-24 h-[460px] w-[460px] rounded-full bg-white/40 blur-3xl" />
        <div className="absolute top-[30%] -left-24 h-[380px] w-[380px] rounded-full bg-[#e6d5c4]/45 blur-3xl" />
        <svg
          viewBox="0 0 1440 320"
          preserveAspectRatio="none"
          className="absolute bottom-0 left-0 w-full h-56 sm:h-72 opacity-85"
        >
          <path
            d="M0,260 C240,180 420,90 660,150 C900,210 1120,60 1440,140 L1440,320 L0,320 Z"
            fill="#d7c9bc"
            fillOpacity="0.45"
          />
          <path
            d="M0,300 C280,140 520,270 820,200 C1100,135 1260,210 1440,185 L1440,320 L0,320 Z"
            fill="#c3b19f"
            fillOpacity="0.38"
          />
        </svg>
      </div>

      {/* Top horizontal navigation bar */}
      <header className="relative z-30 border-b border-black/[0.05] bg-[#f4efe9]/75 backdrop-blur-md sticky top-0">
        <div className="mx-auto max-w-[1380px] px-5 sm:px-8 h-16 flex items-center justify-between gap-6">
          {/* Left: Brand */}
          <Link
            to="/"
            className="font-display text-base font-semibold tracking-tight text-[#141210] whitespace-nowrap shrink-0"
          >
            Proving You Are Human
          </Link>

          {/* Center: Clean nav links */}
          <nav className="hidden md:flex items-center gap-7 text-sm font-medium" aria-label="Dashboard navigation">
            <a
              href="#overview"
              className="text-[#141210] whitespace-nowrap shrink-0 hover:opacity-75 transition-opacity"
            >
              Dashboard
            </a>
            <a
              href="#analytics"
              className="text-[#5c5752] hover:text-[#141210] whitespace-nowrap shrink-0 transition-colors"
            >
              Analytics
            </a>
            <Link
              to="/check-message"
              className="text-[#5c5752] hover:text-[#141210] whitespace-nowrap shrink-0 transition-colors"
            >
              Message Check
            </Link>
            <Link
              to="/verdict"
              className="text-[#5c5752] hover:text-[#141210] whitespace-nowrap shrink-0 transition-colors"
            >
              Verdict Check
            </Link>
          </nav>

          {/* Right: Segmented mode toggle + refresh button */}
          <div className="flex items-center gap-2.5 shrink-0">
            <div className="hidden sm:inline-flex items-center rounded-full bg-white/75 border border-black/[0.06] p-1">
              <button
                type="button"
                onClick={() => setApiMode('live')}
                className={`px-3.5 py-1 text-xs font-medium rounded-full transition-colors cursor-pointer whitespace-nowrap ${
                  apiMode === 'live' ? 'bg-[#141210] text-white' : 'text-[#5c5752] hover:text-[#141210]'
                }`}
              >
                Live API
              </button>
              <button
                type="button"
                onClick={() => setApiMode('mock')}
                className={`px-3.5 py-1 text-xs font-medium rounded-full transition-colors cursor-pointer whitespace-nowrap ${
                  apiMode === 'mock' ? 'bg-[#141210] text-white' : 'text-[#5c5752] hover:text-[#141210]'
                }`}
              >
                Demo
              </button>
            </div>

            <button
              type="button"
              onClick={() => void loadData()}
              className="h-9 w-9 rounded-full bg-[#141210] text-white flex items-center justify-center hover:bg-[#2b2622] transition-colors cursor-pointer shrink-0"
              aria-label="Refresh verification sessions"
              title="Refresh sessions"
            >
              <RefreshCw className={`h-4 w-4 ${loadState === 'loading' ? 'animate-spin' : ''}`} />
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="md:hidden h-9 w-9 rounded-full bg-white/80 text-[#141210] flex items-center justify-center cursor-pointer"
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            >
              {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Mobile menu */}
        {mobileMenuOpen && (
          <div className="md:hidden border-t border-black/[0.06] bg-[#f6f2ed]/95 backdrop-blur-md px-5 py-4 space-y-2 text-sm">
            <a href="#overview" onClick={() => setMobileMenuOpen(false)} className="block py-1.5 font-medium text-[#141210]">
              Dashboard
            </a>
            <a href="#analytics" onClick={() => setMobileMenuOpen(false)} className="block py-1.5 text-[#5c5752]">
              Analytics
            </a>
            <Link to="/check-message" onClick={() => setMobileMenuOpen(false)} className="block py-1.5 text-[#5c5752]">
              Message Check
            </Link>
            <Link to="/verdict" onClick={() => setMobileMenuOpen(false)} className="block py-1.5 text-[#5c5752]">
              Verdict Check
            </Link>
            <div className="pt-2 flex items-center gap-2">
              <button
                type="button"
                onClick={() => setApiMode('live')}
                className={`px-3 py-1.5 rounded-full text-xs font-medium cursor-pointer ${
                  apiMode === 'live' ? 'bg-[#141210] text-white' : 'bg-white text-[#5c5752]'
                }`}
              >
                Live API
              </button>
              <button
                type="button"
                onClick={() => setApiMode('mock')}
                className={`px-3 py-1.5 rounded-full text-xs font-medium cursor-pointer ${
                  apiMode === 'mock' ? 'bg-[#141210] text-white' : 'bg-white text-[#5c5752]'
                }`}
              >
                Demo mode
              </button>
            </div>
          </div>
        )}
      </header>

      <main id="overview" className="relative z-10 mx-auto max-w-[1380px] px-5 sm:px-8 pt-7 pb-16 space-y-10">
        {loadState === 'error' && (
          <StatusState
            phase="failed"
            title="Unable to load verification sessions"
            description={errorMsg ?? 'The /verdict endpoint could not be reached.'}
            onRetry={() => void loadData()}
          />
        )}

        {/* Greeting Header Row */}
        <section className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="h-11 w-11 rounded-full overflow-hidden border-2 border-white shadow-sm bg-[#221d1a] shrink-0">
              <img
                src={AVATAR_IMG}
                alt="Admin profile"
                referrerPolicy="no-referrer"
                className="h-full w-full object-cover scale-[1.12]"
              />
            </div>
            <h1 className="font-display text-2xl sm:text-[28px] font-medium tracking-tight text-[#141210]">
              Hi, Vidhi!
            </h1>
          </div>

          <h2 className="font-display text-base sm:text-lg font-medium text-[#141210] md:text-center">
            Today&apos;s Verifications
          </h2>

          <div className="flex flex-wrap items-center gap-3 text-xs text-[#5c5752]">
            <span>{stats.total} sessions</span>
            <span aria-hidden="true">·</span>
            <span>{lastUpdated ? `Updated ${formatRelativeTime(lastUpdated)}` : 'Loading'}</span>
            {apiMode === 'mock' && (
              <>
                <span aria-hidden="true">·</span>
                <span className="font-medium text-[#b45309]">Demo data</span>
              </>
            )}
          </div>
        </section>

        {/* SIGNATURE 3-COLUMN ASYMMETRIC BENTO WORKSPACE */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* LEFT COLUMN — Scenario selector, Giant hero metric, Warm ochre activity card */}
          <div className="lg:col-span-3 space-y-7">
            {/* Soft warm scenario selector */}
            <div className="relative rounded-2xl bg-[#dad0c6]/60 backdrop-blur-sm border border-white/40 px-4 py-3.5">
              <label htmlFor="scenario-filter" className="sr-only">
                Filter by verification scenario
              </label>
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 rounded-full bg-[#f7d469] flex items-center justify-center shrink-0">
                  <Shield className="h-4 w-4 text-[#141210]" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-[11px] text-[#5c5752]">Active scope</p>
                  <div className="relative flex items-center">
                    <select
                      id="scenario-filter"
                      value={scenarioFilter}
                      onChange={(e) => setScenarioFilter(e.target.value as ScenarioFilter)}
                      className="w-full appearance-none bg-transparent pr-5 font-display text-sm font-semibold text-[#141210] focus:outline-none cursor-pointer truncate"
                    >
                      <option value="ALL">All scenarios</option>
                      <option value="finance">Finance verification</option>
                      <option value="hiring">Hiring verification</option>
                      <option value="helpdesk">Help-desk verification</option>
                    </select>
                    <ChevronDown className="h-4 w-4 text-[#5c5752] pointer-events-none absolute right-0" />
                  </div>
                </div>
              </div>
            </div>

            {/* Giant hero rate metric */}
            <div className="px-1 space-y-1.5">
              {loadState === 'loading' ? (
                <div className="h-20 w-40 rounded-xl bg-white/50 animate-pulse" />
              ) : (
                <p className="font-display text-[72px] xl:text-[84px] font-normal leading-none tracking-[-0.04em] text-[#141210] tabular-nums">
                  {stats.verifyRate}%
                </p>
              )}
              <p className="text-sm text-[#5c5752]">Clean verification rate</p>
            </div>

            {/* Warm ochre / butter-gold activity highlight card */}
            <div className="relative pb-5">
              <div className="rounded-[24px] bg-[#f7d469] p-5 pb-9 shadow-[0_12px_30px_rgba(180,140,40,0.16)] space-y-5">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-display text-sm font-semibold text-[#141210]">
                    Session Activity
                  </p>
                  <span className="rounded-full bg-[#e6edf9] px-2.5 py-0.5 text-[11px] font-medium text-[#3b529c]">
                    Summary
                  </span>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  <div>
                    <p className="font-display text-2xl xl:text-[26px] font-medium text-[#141210] tabular-nums leading-tight">
                      {stats.verified}
                    </p>
                    <p className="text-[11px] text-[#5c4e24] mt-0.5">Verified</p>
                  </div>
                  <div>
                    <p className="font-display text-2xl xl:text-[26px] font-medium text-[#141210] tabular-nums leading-tight">
                      {stats.review}
                    </p>
                    <p className="text-[11px] text-[#5c4e24] mt-0.5">Review</p>
                  </div>
                  <div>
                    <p className="font-display text-2xl xl:text-[26px] font-medium text-[#141210] tabular-nums leading-tight">
                      {stats.rejected}
                    </p>
                    <p className="text-[11px] text-[#5c4e24] mt-0.5">Rejected</p>
                  </div>
                </div>
              </div>

              {/* Floating circular start verification shortcut */}
              <Link
                to="/consent"
                aria-label="Start new verification session"
                title="Start new verification session"
                className="absolute bottom-0 left-1/2 -translate-x-1/2 h-10 w-10 rounded-full bg-white text-[#141210] shadow-[0_6px_18px_rgba(20,18,16,0.12)] flex items-center justify-center hover:bg-[#faf8f5] transition-colors"
              >
                <Plus className="h-4 w-4" />
              </Link>
            </div>
          </div>

          {/* CENTER COLUMN — Floating white verification session cards (+ optional table toggle) */}
          <div className="lg:col-span-6 space-y-4">
            {/* Compact frosted filter strip */}
            <div className="rounded-2xl bg-white/60 backdrop-blur-md border border-white/60 p-3 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex flex-wrap items-center gap-1 bg-black/[0.04] p-1 rounded-full">
                  {(['ALL', 'VERIFY', 'REVIEW', 'REJECT'] as VerdictFilter[]).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setVerdictFilter(f)}
                      className={`px-3 py-1 text-xs font-medium rounded-full transition-colors cursor-pointer whitespace-nowrap ${
                        verdictFilter === f
                          ? 'bg-[#141210] text-white'
                          : 'text-[#5c5752] hover:text-[#141210]'
                      }`}
                    >
                      {f === 'ALL' ? 'All' : f}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setViewMode('cards')}
                    className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                      viewMode === 'cards' ? 'bg-white text-[#141210] shadow-xs' : 'text-[#5c5752] hover:text-[#141210]'
                    }`}
                    aria-label="Card feed view"
                  >
                    <LayoutGrid className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewMode('table')}
                    className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                      viewMode === 'table' ? 'bg-white text-[#141210] shadow-xs' : 'text-[#5c5752] hover:text-[#141210]'
                    }`}
                    aria-label="Table view"
                  >
                    <Table2 className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="relative flex-1 min-w-[160px]">
                  <Search className="h-3.5 w-3.5 text-[#5c5752] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                  <input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search session ID or reason..."
                    className="w-full rounded-full border border-black/[0.08] bg-white/85 pl-8 pr-3 py-1.5 text-xs text-[#141210] placeholder:text-[#8c847b] focus:border-[#141210] focus:outline-none"
                  />
                </div>

                <select
                  aria-label="Filter by risk level"
                  value={riskFilter}
                  onChange={(e) => setRiskFilter(e.target.value as RiskFilter)}
                  className="rounded-full border border-black/[0.08] bg-white/85 px-3 py-1.5 text-xs font-medium text-[#141210] focus:border-[#141210] focus:outline-none cursor-pointer"
                >
                  <option value="ALL">All risk</option>
                  <option value="LOW">Low risk</option>
                  <option value="MEDIUM">Medium risk</option>
                  <option value="HIGH">High risk</option>
                </select>

                <select
                  aria-label="Filter by date range"
                  value={dateFilter}
                  onChange={(e) => setDateFilter(e.target.value as DateFilter)}
                  className="rounded-full border border-black/[0.08] bg-white/85 px-3 py-1.5 text-xs font-medium text-[#141210] focus:border-[#141210] focus:outline-none cursor-pointer"
                >
                  <option value="ALL">All dates</option>
                  <option value="24H">Last 24h</option>
                  <option value="7D">Last 7d</option>
                </select>
              </div>
            </div>

            {loadState === 'loading' ? (
              <div className="space-y-4">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-40 rounded-[24px] bg-white/75 animate-pulse" />
                ))}
              </div>
            ) : filteredSessions.length === 0 ? (
              <div className="rounded-[24px] bg-white/95 p-10 text-center space-y-3 shadow-[0_8px_28px_rgba(20,18,16,0.04)]">
                <p className="font-display text-base font-semibold text-[#141210]">
                  No matching verification sessions
                </p>
                <p className="text-sm text-[#5c5752]">
                  Adjust your filters or search query to see more sessions.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setVerdictFilter('ALL');
                    setRiskFilter('ALL');
                    setDateFilter('ALL');
                    setScenarioFilter('ALL');
                    setSearchQuery('');
                  }}
                  className="inline-flex items-center rounded-full border border-[#d6d0c7] px-4 py-1.5 text-xs font-medium text-[#141210] hover:bg-[#f6f4f0] cursor-pointer"
                >
                  Reset filters
                </button>
              </div>
            ) : viewMode === 'cards' ? (
              <div className="space-y-4">
                {filteredSessions.slice(0, 5).map((session) => {
                  const Icon = getMethodIcon(session.method);
                  return (
                    <article
                      key={session.sessionId}
                      onClick={() => setSelectedSession(session)}
                      className="rounded-[24px] bg-white/95 p-5 sm:p-6 shadow-[0_10px_30px_rgba(20,18,16,0.05)] border border-white hover:shadow-[0_14px_34px_rgba(20,18,16,0.08)] transition-all cursor-pointer space-y-4"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2.5 min-w-0">
                          <Icon className="h-4 w-4 text-[#5c5752] shrink-0" aria-hidden="true" />
                          <h3 className="font-display text-base sm:text-[17px] font-semibold text-[#141210] truncate">
                            {session.channelLabel}
                          </h3>
                        </div>
                        <VerdictBadge status={session.verdict} size="sm" />
                      </div>

                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-xs">
                        <div>
                          <p className="text-[#8c847b]">When:</p>
                          <p className="font-medium text-[#141210] tabular-nums mt-0.5">
                            {formatDateTime(session.createdAt)}
                          </p>
                        </div>
                        <div>
                          <p className="text-[#8c847b]">Method:</p>
                          <p className="font-medium text-[#141210] mt-0.5">
                            {METHOD_LABELS[session.method]}
                          </p>
                        </div>
                        <div className="col-span-2 sm:col-span-1">
                          <p className="text-[#8c847b]">Scenario:</p>
                          <p className="font-medium text-[#141210] mt-0.5">
                            {DEMO_SCENARIOS[session.scenario].shortTitle}
                          </p>
                        </div>
                      </div>

                      <p className="text-xs sm:text-sm text-[#5c5752] leading-relaxed">
                        {session.reasons[0]}
                      </p>

                      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                        <div className="flex items-center gap-2 text-xs text-[#5c5752]">
                          <span className="font-mono text-[#141210]">{session.sessionId}</span>
                          <span aria-hidden="true">·</span>
                          <span className={`font-semibold ${RISK_LABELS[session.riskLevel].classNameLight}`}>
                            {RISK_LABELS[session.riskLevel].label}
                          </span>
                        </div>

                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedSession(session);
                          }}
                          className={`rounded-full px-4 py-1.5 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                            session.verdict === 'REJECT'
                              ? 'bg-[#141210] text-white hover:bg-[#2b2622]'
                              : 'border border-[#dfd8d0] bg-white text-[#141210] hover:bg-[#f6f4f0]'
                          }`}
                        >
                          Inspect session
                        </button>
                      </div>
                    </article>
                  );
                })}

                {filteredSessions.length > 5 && (
                  <button
                    type="button"
                    onClick={() => setViewMode('table')}
                    className="w-full rounded-full bg-white/70 hover:bg-white py-2.5 text-xs font-medium text-[#141210] transition-colors cursor-pointer"
                  >
                    View all {filteredSessions.length} sessions in table view
                  </button>
                )}
              </div>
            ) : (
              <div className="rounded-[24px] bg-white/95 shadow-[0_10px_30px_rgba(20,18,16,0.05)] border border-white overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#eee8e0] text-xs font-medium text-[#8c847b]">
                        <th className="py-3 px-5">Session</th>
                        <th className="py-3 px-3">Date</th>
                        <th className="py-3 px-3">Verdict</th>
                        <th className="py-3 px-3">Risk</th>
                        <th className="py-3 px-5 text-right">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f2ece4] text-xs">
                      {filteredSessions.map((session) => (
                        <tr
                          key={session.sessionId}
                          onClick={() => setSelectedSession(session)}
                          className="hover:bg-[#faf7f4] transition-colors cursor-pointer"
                        >
                          <td className="py-3 px-5">
                            <p className="font-mono font-medium text-[#141210]">{session.sessionId}</p>
                            <p className="text-[11px] text-[#5c5752] truncate max-w-[190px]">{session.reasons[0]}</p>
                          </td>
                          <td className="py-3 px-3 text-[#5c5752] tabular-nums whitespace-nowrap">
                            {formatDateTime(session.createdAt)}
                          </td>
                          <td className="py-3 px-3">
                            <VerdictBadge status={session.verdict} size="sm" />
                          </td>
                          <td className={`py-3 px-3 font-semibold whitespace-nowrap ${RISK_LABELS[session.riskLevel].classNameLight}`}>
                            {RISK_LABELS[session.riskLevel].label}
                          </td>
                          <td className="py-3 px-5 text-right text-[#141210] whitespace-nowrap">
                            {LIFECYCLE_LABELS[session.status]}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          {/* RIGHT COLUMN — Frosted Detection logs list + Live Signal Waveform card */}
          <div className="lg:col-span-3 space-y-5">
            {/* Quick Detection Logs card */}
            <div className="rounded-[24px] bg-white/55 backdrop-blur-md border border-white/60 p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-display text-sm font-semibold text-[#141210]">
                  Detection logs
                </h3>
                <Link
                  to="/consent"
                  className="text-[11px] font-medium text-[#5c5752] hover:text-[#141210] whitespace-nowrap"
                >
                  + Start check
                </Link>
              </div>

              <div className="divide-y divide-black/[0.06]">
                {logs.slice(0, 4).map((entry) => (
                  <button
                    key={entry.id}
                    type="button"
                    onClick={() => handleOpenLogSession(entry.sessionId)}
                    className="w-full py-3 first:pt-1 last:pb-1 flex items-center justify-between gap-3 text-left hover:opacity-75 transition-opacity cursor-pointer"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <p className="text-xs font-medium text-[#141210] leading-snug line-clamp-2">
                        {entry.message}
                      </p>
                      <p className="text-[11px] text-[#5c5752] tabular-nums">
                        {entry.signal} · {formatTimeOnly(entry.timestamp)}
                      </p>
                    </div>
                    <ChevronRight className="h-3.5 w-3.5 text-[#5c5752] shrink-0" aria-hidden="true" />
                  </button>
                ))}
              </div>
            </div>

            {/* Live Signal Stream Waveform Card (domain-native replacement for bottom-right card) */}
            <div className="relative pb-5">
              <div className="rounded-[24px] bg-white/80 backdrop-blur-md border border-white/70 p-5 pb-9 space-y-4 shadow-[0_8px_24px_rgba(20,18,16,0.04)]">
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-[#e6edf9] px-2.5 py-0.5 text-[11px] font-medium text-[#3b529c]">
                    {liveFeedEnabled && apiMode === 'mock' ? 'Live stream' : 'Stream paused'}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-display text-sm font-semibold text-[#141210] leading-tight">
                      Real-time signal monitor
                    </p>
                    <p className="text-[11px] text-[#5c5752] mt-1">
                      Metadata events only
                    </p>
                  </div>

                  {/* Clean reactive signal waveform */}
                  <div className="flex items-center gap-[3px] h-12 shrink-0" aria-hidden="true">
                    {WAVE_BARS.slice(0, 14).map((baseH, idx) => {
                      const modulated = liveFeedEnabled
                        ? Math.max(8, Math.round(baseH * (0.6 + 0.55 * Math.sin((idx + waveTick) * 0.7))))
                        : Math.max(6, Math.round(baseH * 0.35));
                      return (
                        <span
                          key={idx}
                          className="w-[2.5px] rounded-full bg-[#5b6fd6] transition-all duration-300"
                          style={{ height: `${Math.min(44, modulated)}px`, opacity: liveFeedEnabled ? 0.85 : 0.35 }}
                        />
                      );
                    })}
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setLiveFeedEnabled((prev) => !prev)}
                aria-label={liveFeedEnabled ? 'Pause live feed' : 'Resume live feed'}
                title={liveFeedEnabled ? 'Pause live feed' : 'Resume live feed'}
                className="absolute bottom-0 left-1/2 -translate-x-1/2 h-10 w-10 rounded-full bg-white text-[#141210] shadow-[0_6px_18px_rgba(20,18,16,0.12)] flex items-center justify-center hover:bg-[#faf8f5] transition-colors cursor-pointer"
              >
                {liveFeedEnabled ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
              </button>
            </div>

            {/* Quiet privacy guarantee */}
            <div className="rounded-2xl bg-white/45 backdrop-blur-sm border border-white/50 px-4 py-3 text-[11px] text-[#5c5752] leading-relaxed">
              No raw webcam frames, facial images, or microphone recordings are stored or shown in this dashboard.
            </div>
          </div>
        </section>

        {/* REAL-TIME ANALYTICS SECTION */}
        <section id="analytics" className="grid grid-cols-1 xl:grid-cols-12 gap-5 pt-2">
          <div className="xl:col-span-8 rounded-[24px] bg-white/90 backdrop-blur-md border border-white p-6 space-y-4 shadow-[0_10px_30px_rgba(20,18,16,0.04)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-display text-base font-semibold text-[#141210]">
                  Verification activity over time
                </h2>
                <p className="text-xs text-[#5c5752]">
                  {apiMode === 'mock' ? 'Live stream distribution (Demo mode)' : 'Returned by GET /verdict'}
                </p>
              </div>
              <div className="flex items-center gap-4 text-xs text-[#5c5752]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#16a34a]" aria-hidden="true" />
                  Verify
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#d97706]" aria-hidden="true" />
                  Review
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#dc2626]" aria-hidden="true" />
                  Reject
                </span>
              </div>
            </div>

            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={volumeChartData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eee8e0" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#5c5752' }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#5c5752' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#141210',
                      border: 'none',
                      borderRadius: '10px',
                      color: '#ffffff',
                      fontSize: '12px',
                    }}
                  />
                  <Area type="monotone" dataKey="verify" stackId="1" stroke="#16a34a" fill="#16a34a" fillOpacity={0.18} strokeWidth={2} />
                  <Area type="monotone" dataKey="review" stackId="1" stroke="#d97706" fill="#d97706" fillOpacity={0.22} strokeWidth={2} />
                  <Area type="monotone" dataKey="reject" stackId="1" stroke="#dc2626" fill="#dc2626" fillOpacity={0.22} strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="xl:col-span-4 rounded-[24px] bg-white/90 backdrop-blur-md border border-white p-6 space-y-4 shadow-[0_10px_30px_rgba(20,18,16,0.04)]">
            <div>
              <h2 className="font-display text-base font-semibold text-[#141210]">
                Detection signal triggers
              </h2>
              <p className="text-xs text-[#5c5752]">Signals surfaced across recent logs</p>
            </div>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={signalBreakdownData}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 0, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#eee8e0" horizontal={false} />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#5c5752' }} axisLine={false} tickLine={false} />
                  <YAxis
                    type="category"
                    dataKey="signal"
                    width={112}
                    tick={{ fontSize: 11, fill: '#141210' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#141210',
                      border: 'none',
                      borderRadius: '10px',
                      color: '#ffffff',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" radius={[0, 6, 6, 0]} barSize={18}>
                    {signalBreakdownData.map((entry) => (
                      <Cell key={entry.signal} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </section>
      </main>

      <SessionDetailDrawer
        session={selectedSession}
        onClose={() => setSelectedSession(null)}
      />
      </div>
    </>
  );
}
