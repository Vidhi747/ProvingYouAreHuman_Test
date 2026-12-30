import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, KeyRound, CheckCircle2, ArrowRight } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { StatusState } from '../components/ui/StatusState';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import type { FallbackInitResponse, FallbackVerifyResponse } from '../types/api';

export function FallbackPage() {
  const [searchParams] = useSearchParams();
  const { apiMode, activeSessionId, setLatestVerdict } = useAppContext();
  const declined = searchParams.get('reason') === 'declined';

  const [initData, setInitData] = useState<FallbackInitResponse | null>(null);
  const [initState, setInitState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [initError, setInitError] = useState<string | null>(null);

  const [code, setCode] = useState('');
  const [verifyState, setVerifyState] = useState<'idle' | 'checking' | 'success' | 'failed'>('idle');
  const [result, setResult] = useState<FallbackVerifyResponse | null>(null);

  const initializeFallback = useCallback(async () => {
    setInitState('loading');
    setInitError(null);
    setResult(null);
    setVerifyState('idle');
    try {
      const res = await apiService.initNonBiometricFallback(apiMode, activeSessionId);
      setInitData(res);
      setInitState('ready');
    } catch (err) {
      setInitError(err instanceof Error ? err.message : 'Fallback service is unavailable.');
      setInitState('error');
    }
  }, [apiMode, activeSessionId]);

  useEffect(() => {
    void initializeFallback();
  }, [initializeFallback]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!initData || !code.trim()) return;
    setVerifyState('checking');
    try {
      const res = await apiService.verifyFallbackCode(apiMode, initData.fallbackId, activeSessionId, code);
      setResult(res);
      if (res.verified) {
        setVerifyState('success');
        if (res.signedVerdict) setLatestVerdict(res.signedVerdict);
      } else {
        setVerifyState('failed');
      }
    } catch (err) {
      setResult({
        fallbackId: initData.fallbackId,
        sessionId: activeSessionId,
        status: 'REVIEW',
        verified: false,
        message: err instanceof Error ? err.message : 'Could not verify code right now.',
        reasons: ['Please retry submitting the code.'],
      });
      setVerifyState('failed');
    }
  };

  return (
    <EditorialPageShell
      kicker="Non-Biometric Fallback"
      headlineBlush="verify without"
      headlineInk="face or voice"
      headlineMuted="using a code."
      description={
        declined
          ? 'You declined biometric verification, so you have been routed directly to the alternative method. You are never blocked from participating.'
          : 'Every user can choose an alternative verification path supplied by the backend without sharing facial or voice data.'
      }
      bgMotif="ALT"
      splitImage="/src/assets/images/inline_studio_lens_1798017951076.jpg"
      splitImageAlt="Non-biometric verification alternative"
      splitLabel="[FALLBACK]"
      splitHeadline={['code', 'based,', 'zero', 'biometrics']}
      splitMeta="ALTERNATIVE ROUTE · ALWAYS OPEN"
      splitCtaLabel="VERIFY A VERDICT"
      splitCtaTo="/verdict"
      splitBottomLead="No camera needed,"
      splitBottomStrong="still verified"
      proofValue="0"
      proofCaption="BIOMETRICS REQUIRED HERE"
      rightMeta={
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <Link
            to="/consent"
            className="inline-flex items-center gap-1.5 font-medium text-[#151513] underline underline-offset-4"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to consent</span>
          </Link>
          <span className="font-mono text-[11px] text-[#5a5850]">{activeSessionId}</span>
        </div>
      }
    >
      <div className="border border-[#d9d5c8] bg-white max-w-4xl">
        <div className="px-6 sm:px-8 py-3.5 border-b border-[#d9d5c8] bg-[#f3f1ea] flex items-center justify-between">
          <span className="font-mono text-[11px] text-[#5a5850]">01 / ONE-TIME CODE VERIFICATION</span>
          <span className="font-mono text-[11px] text-[#8f8d85]">ZERO BIOMETRICS</span>
        </div>

        <div className="p-6 sm:p-10 space-y-6">
          {initState === 'loading' && (
            <StatusState
              phase="checking"
              title="Preparing fallback method"
              description="Requesting the non-biometric verification steps from the backend..."
            />
          )}

          {initState === 'error' && (
            <StatusState
              phase="failed"
              title="Fallback method unavailable"
              description={initError ?? 'Unable to initialize the non-biometric route.'}
              onRetry={() => void initializeFallback()}
            />
          )}

          {initState === 'ready' && initData && (
            <div className="space-y-6">
              <div className="flex items-start gap-3 pb-6 border-b border-[#e4e0d4]">
                <KeyRound className="h-5 w-5 text-[#151513] shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <h2 className="font-display text-xl font-semibold text-[#151513]">
                    {initData.methodName}
                  </h2>
                  <p className="text-sm text-[#4f4d46] leading-relaxed">{initData.instructions}</p>
                  <p className="font-mono text-[11px] text-[#5a5850] pt-1">
                    {initData.destinationHint}
                  </p>
                </div>
              </div>

              {apiMode === 'mock' && initData.demoCodeHint && (
                <div className="flex flex-wrap items-center justify-between gap-3 border border-[#d9d5c8] bg-[#f8f7f2] px-4 py-3 text-xs text-[#4f4d46]">
                  <span>
                    Demo mode sample code:{' '}
                    <strong className="font-mono text-[#151513]">{initData.demoCodeHint}</strong>
                  </span>
                  <button
                    type="button"
                    onClick={() => setCode(initData.demoCodeHint ?? '')}
                    className="font-semibold text-[#151513] underline underline-offset-4 cursor-pointer"
                  >
                    Fill demo code
                  </button>
                </div>
              )}

              <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5">
                <div className="space-y-2">
                  <label htmlFor="fallback-code" className="block text-xs font-semibold tracking-wide text-[#151513]">
                    Verification code
                  </label>
                  <input
                    id="fallback-code"
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    placeholder="Enter 6-digit code"
                    maxLength={8}
                    className="w-full max-w-xs border border-[#151513] bg-white px-4 py-3 font-mono text-xl tracking-[0.2em] text-[#151513] placeholder:text-[#9c998e] focus:outline-none tabular-nums"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <button
                    type="submit"
                    disabled={verifyState === 'checking' || !code.trim()}
                    className="inline-flex items-center justify-center gap-2 rounded-full bg-[#151513] px-7 py-3 font-mono text-[11px] font-semibold tracking-[0.06em] uppercase text-[#f8f7f2] hover:bg-[#6f6d4c] disabled:opacity-45 transition-colors cursor-pointer"
                  >
                    <span>{verifyState === 'checking' ? 'Verifying code...' : 'Submit code'}</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>

                  <button
                    type="button"
                    onClick={() => void initializeFallback()}
                    className="border border-[#151513] bg-white px-5 py-3 text-xs font-semibold text-[#151513] hover:bg-[#f3f1ea] cursor-pointer"
                  >
                    Request new code
                  </button>
                </div>
              </form>

              {result && (
                <div
                  className={`border p-5 space-y-3 ${
                    result.verified
                      ? 'border-[#bbf7d0] bg-[#ecfdf3]'
                      : 'border-[#fde68a] bg-[#fffbeb]'
                  }`}
                  role="status"
                >
                  <div className="flex flex-wrap items-center gap-2.5">
                    {result.verified && <CheckCircle2 className="h-5 w-5 text-[#15803d]" />}
                    <VerdictBadge status={result.status} size="sm" />
                    <span className="text-sm font-semibold text-[#151513]">{result.message}</span>
                  </div>
                  <ul className="space-y-1 text-xs text-[#4f4d46] list-disc list-inside">
                    {result.reasons.map((r, idx) => (
                      <li key={`${r}-${idx}`}>{r}</li>
                    ))}
                  </ul>
                  {result.signedVerdict && (
                    <div className="pt-2">
                      <Link
                        to={`/verdict?token=${encodeURIComponent(result.signedVerdict.token)}`}
                        className="inline-flex items-center justify-center bg-[#151513] px-5 py-2.5 text-xs font-semibold text-[#f8f7f2] hover:bg-[#2c2b26]"
                      >
                        View signed verdict
                      </Link>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </EditorialPageShell>
  );
}
