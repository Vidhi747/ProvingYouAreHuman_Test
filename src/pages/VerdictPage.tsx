import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useSearchParams, useParams, Link } from 'react-router-dom';
import { ShieldCheck, ShieldX, Clock, AlertCircle, Info, ArrowRight } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { StatusState } from '../components/ui/StatusState';
import { useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import { SAMPLE_DEMO_TOKENS } from '../services/mockApi';
import { formatDateTime } from '../utils/formatters';
import { METHOD_LABELS, RISK_LABELS } from '../utils/status';
import type { VerdictValidationResult } from '../types/verdict';

export function VerdictPage() {
  const [searchParams] = useSearchParams();
  const { id } = useParams();
  const { apiMode, latestVerdict } = useAppContext();

  const initialToken = searchParams.get('token') ?? id ?? latestVerdict?.token ?? '';
  const [tokenInput, setTokenInput] = useState(initialToken);
  const [state, setState] = useState<'idle' | 'checking' | 'done' | 'error'>('idle');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [validation, setValidation] = useState<VerdictValidationResult | null>(null);

  const runVerification = useCallback(
    async (rawToken: string) => {
      const cleaned = rawToken.trim();
      if (!cleaned) return;
      setState('checking');
      setErrorMsg(null);
      setValidation(null);
      try {
        const res = await apiService.verifyVerdict(apiMode, { token: cleaned });
        setValidation(res);
        setState('done');
      } catch (err) {
        setErrorMsg(
          err instanceof Error
            ? err.message
            : 'Verdict verification service is currently unavailable.'
        );
        setState('error');
      }
    },
    [apiMode]
  );

  useEffect(() => {
    const shared = searchParams.get('token');
    if (shared) {
      setTokenInput(shared);
      void runVerification(shared);
    }
  }, [searchParams, runVerification]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void runVerification(tokenInput);
  };

  const outcomeStyles =
    validation?.outcome === 'VALID'
      ? {
          box: 'border-[#bbf7d0] bg-[#ecfdf3]',
          icon: <ShieldCheck className="h-6 w-6 text-[#15803d] shrink-0" />,
          heading: 'Valid signed verdict',
        }
      : validation?.outcome === 'EXPIRED'
        ? {
            box: 'border-[#fde68a] bg-[#fffbeb]',
            icon: <Clock className="h-6 w-6 text-[#b45309] shrink-0" />,
            heading: 'Expired verdict',
          }
        : validation?.outcome === 'INVALID_SIGNATURE'
          ? {
              box: 'border-[#fecaca] bg-[#fef2f2]',
              icon: <ShieldX className="h-6 w-6 text-[#b91c1c] shrink-0" />,
              heading: 'Invalid signature',
            }
          : {
              box: 'border-[#d9d5c8] bg-[#f3f1ea]',
              icon: <AlertCircle className="h-6 w-6 text-[#5a5850] shrink-0" />,
              heading: 'Verification unavailable',
            };

  return (
    <EditorialPageShell
      kicker="POST /verdict/verify · Public Access"
      headlineBlush="verify any"
      headlineInk="signed verdict"
      headlineMuted="without a login."
      description="Paste a signed verdict token or open a shared link to confirm whether the issuer signature is authentic and still within its validity window."
      bgMotif="SIG"
      splitImage="/src/assets/images/demo_band_backdrop_1798017953793.jpg"
      splitImageAlt="Quiet modern verification office"
      splitLabel="[SIGNED VERDICT]"
      splitHeadline={['tamper', 'evident', 'signed', 'proof']}
      splitMeta="NO LOGIN · PUBLIC CHECK"
      splitCtaLabel="START NEW CHECK"
      splitCtaTo="/consent"
      splitBottomLead="Independent trust,"
      splitBottomStrong="signed & shareable"
      proofValue="4"
      proofCaption="VALIDATION OUTCOMES"
      rightMeta={
        <div className="flex items-start gap-2 text-xs text-[#4f4d46] leading-relaxed">
          <Info className="h-4 w-4 shrink-0 mt-0.5 text-[#151513]" aria-hidden="true" />
          <p>
            A valid signature proves verdict authenticity — not an absolute guarantee of identity.
          </p>
        </div>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 border border-[#d9d5c8] bg-[#f8f7f2]">
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-6 p-6 sm:p-8 lg:p-10 space-y-6 border-b lg:border-b-0 lg:border-r border-[#d9d5c8]"
        >
          <div className="flex items-center justify-between border-b border-[#d9d5c8] pb-3">
            <span className="font-mono text-[11px] text-[#5a5850]">01 / SIGNED PAYLOAD</span>
            <span className="font-mono text-[11px] text-[#8f8d85]">ED25519 TOKEN</span>
          </div>

          <div className="space-y-2">
            <label htmlFor="verdict-token" className="block text-xs font-semibold tracking-wide text-[#151513]">
              Signed verdict token
            </label>
            <textarea
              id="verdict-token"
              rows={5}
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              placeholder={apiMode === 'live' ? 'Paste signed Ed25519 JWT (eyJ...)' : 'pyah.v1....'}
              className="w-full border border-[#cfcabe] bg-white px-4 py-3 font-mono text-xs text-[#151513] placeholder:text-[#9c998e] focus:border-[#151513] focus:outline-none break-all"
            />
          </div>

          {apiMode === 'mock' && (
            <div className="space-y-2 pt-2 border-t border-[#e4e0d4]">
              <p className="font-mono text-[10px] tracking-wide text-[#5a5850]">
                LOAD DEMO TOKEN
              </p>
              <div className="flex flex-wrap gap-2">
                {[
                  { label: 'Valid VERIFY', token: SAMPLE_DEMO_TOKENS.validVerify },
                  { label: 'Valid REJECT', token: SAMPLE_DEMO_TOKENS.validReject },
                  { label: 'Expired', token: SAMPLE_DEMO_TOKENS.expired },
                  { label: 'Invalid signature', token: SAMPLE_DEMO_TOKENS.tampered },
                ].map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    onClick={() => {
                      setTokenInput(item.token);
                      void runVerification(item.token);
                    }}
                    className="border border-[#cfcabe] bg-white px-3 py-1.5 text-xs font-medium text-[#151513] hover:border-[#151513] cursor-pointer"
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#d9d5c8]">
            <button
              type="submit"
              disabled={!tokenInput.trim() || state === 'checking'}
              className="inline-flex items-center justify-center gap-2 rounded-full bg-[#151513] px-7 py-3 font-mono text-[11px] font-semibold tracking-[0.06em] uppercase text-[#f8f7f2] hover:bg-[#6f6d4c] disabled:opacity-45 transition-colors cursor-pointer"
            >
              <span>{state === 'checking' ? 'Validating signature...' : 'Validate verdict'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>

            <Link
              to="/consent"
              className="font-mono text-xs text-[#5a5850] hover:text-[#151513] underline underline-offset-4"
            >
              New check
            </Link>
          </div>
        </form>

        <div className="lg:col-span-6 p-6 sm:p-8 lg:p-10 bg-white space-y-6">
          <div className="flex items-center justify-between border-b border-[#d9d5c8] pb-3">
            <span className="font-mono text-[11px] text-[#5a5850]">02 / VALIDATION RESULT</span>
            <span className="h-2 w-2 rounded-full bg-[#8ec9dc]" aria-hidden="true" />
          </div>

          {state === 'idle' && (
            <div className="py-6 space-y-3">
              <p className="font-display text-2xl font-semibold tracking-tight text-[#9b988e] leading-tight">
                Awaiting a signed verdict token.
              </p>
              <p className="text-sm text-[#5a5850] leading-relaxed">
                Validation distinguishes four clear states: valid signed verdict, invalid
                signature, expired verdict, or verification unavailable.
              </p>
            </div>
          )}

          {state === 'checking' && (
            <StatusState
              phase="checking"
              title="Validating verdict signature"
              description="Checking issuer signature, payload integrity, and expiration timestamp..."
            />
          )}

          {state === 'error' && (
            <StatusState
              phase="failed"
              title="Verification unavailable"
              description={errorMsg ?? 'Could not reach the verdict verification API.'}
              onRetry={() => void runVerification(tokenInput)}
            />
          )}

          {state === 'done' && validation && (
            <div className="space-y-6">
              <div className={`border p-5 flex items-start gap-3.5 ${outcomeStyles.box}`}>
                {outcomeStyles.icon}
                <div className="space-y-1">
                  <h2 className="font-display text-xl font-semibold text-[#151513]">
                    {outcomeStyles.heading}
                  </h2>
                  <p className="text-sm text-[#151513]/80 leading-relaxed">{validation.message}</p>
                  {apiMode === 'live' && validation.demoMode && (
                    <p className="font-mono text-[10.5px] text-[#b45309]">
                      Note: The backend marked this token as demo/simulated data.
                    </p>
                  )}
                </div>
              </div>

              {validation.verdict && (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[#e4e0d4]">
                    <div className="space-y-1">
                      <p className="font-mono text-[10px] text-[#5a5850]">ISSUED STATUS</p>
                      <VerdictBadge status={validation.verdict.status} size="lg" />
                    </div>
                    <div className="text-right">
                      <p className="font-mono text-[10px] text-[#5a5850]">RISK LEVEL</p>
                      <p className={`text-sm font-semibold mt-1 ${RISK_LABELS[validation.verdict.riskLevel].classNameLight}`}>
                        {RISK_LABELS[validation.verdict.riskLevel].label}
                      </p>
                    </div>
                  </div>

                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                    <div className="border border-[#e4e0d4] bg-[#f8f7f2] p-3">
                      <dt className="font-mono text-[10px] text-[#5a5850]">VERDICT ID</dt>
                      <dd className="font-mono text-[#151513] mt-1">{validation.verdict.verdictId}</dd>
                    </div>
                    <div className="border border-[#e4e0d4] bg-[#f8f7f2] p-3">
                      <dt className="font-mono text-[10px] text-[#5a5850]">SESSION ID</dt>
                      <dd className="font-mono text-[#151513] mt-1">{validation.verdict.sessionId}</dd>
                    </div>
                    <div className="border border-[#e4e0d4] bg-[#f8f7f2] p-3">
                      <dt className="font-mono text-[10px] text-[#5a5850]">METHOD</dt>
                      <dd className="text-[#151513] mt-1">{METHOD_LABELS[validation.verdict.method]}</dd>
                    </div>
                    <div className="border border-[#e4e0d4] bg-[#f8f7f2] p-3">
                      <dt className="font-mono text-[10px] text-[#5a5850]">ISSUER</dt>
                      <dd className="text-[#151513] mt-1">{validation.verdict.issuer}</dd>
                    </div>
                    <div className="border border-[#e4e0d4] bg-[#f8f7f2] p-3">
                      <dt className="font-mono text-[10px] text-[#5a5850]">ISSUED AT</dt>
                      <dd className="text-[#151513] tabular-nums mt-1">{formatDateTime(validation.verdict.issuedAt)}</dd>
                    </div>
                    <div className="border border-[#e4e0d4] bg-[#f8f7f2] p-3">
                      <dt className="font-mono text-[10px] text-[#5a5850]">EXPIRES AT</dt>
                      <dd className="text-[#151513] tabular-nums mt-1">{formatDateTime(validation.verdict.expiresAt)}</dd>
                    </div>
                  </dl>

                  <div className="space-y-2 pt-3 border-t border-[#e4e0d4]">
                    <p className="font-mono text-[10px] text-[#5a5850]">RECORDED REASONS</p>
                    {validation.verdict.reasons.length > 0 ? (
                      <ul className="space-y-1.5 text-sm text-[#4f4d46] list-disc list-inside">
                        {validation.verdict.reasons.map((r, idx) => (
                          <li key={`${r}-${idx}`}>{r}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-sm text-[#4f4d46]">No flagged reasons recorded.</p>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </EditorialPageShell>
  );
}
