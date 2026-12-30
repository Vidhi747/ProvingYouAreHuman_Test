import { useState, useRef, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Upload, X, FileText, ArrowRight, Shield } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { VerdictBadge, WarningBanner } from '../components/shared';
import { StatusState } from '../components/ui/StatusState';
import { CONSENT_NOTICE_VERSION, useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import { formatBytes, formatDateTime } from '../utils/formatters';
import { RISK_LABELS } from '../utils/status';
import type { MessageCheckResponse } from '../types/api';

const DEMO_SAMPLES = [
  {
    label: 'Urgent wire phishing',
    text: 'URGENT: Please approve the updated vendor bank change and wire transfer immediately before 4 PM.',
    url: 'https://login-secure-billing.example/verify-now',
  },
  {
    label: 'Invoice review request',
    text: 'Attached is the monthly invoice for your team. Please confirm receipt using the link below.',
    url: 'https://billing.example/invoice-402',
  },
  {
    label: 'Benign scheduling note',
    text: 'Hi team, looking forward to our design sync tomorrow morning at 10 AM in room 3.',
    url: '',
  },
];

export function MessageCheckPage() {
  const navigate = useNavigate();
  const { apiMode, consentDecision, consentId, activeSessionId, withdrawConsentState } =
    useAppContext();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [messageText, setMessageText] = useState('');
  const [urlInput, setUrlInput] = useState('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [status, setStatus] = useState<'idle' | 'checking' | 'done' | 'error'>('idle');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<MessageCheckResponse | null>(null);
  const [isWithdrawing, setIsWithdrawing] = useState(false);
  const [withdrawError, setWithdrawError] = useState<string | null>(null);

  const hasContent = Boolean(messageText.trim() || urlInput.trim() || selectedFile);

  const handleSubmit = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!hasContent) return;
    setStatus('checking');
    setErrorMsg(null);
    setResult(null);
    try {
      const response = await apiService.checkMessage(apiMode, {
        text: messageText.trim() || undefined,
        url: urlInput.trim() || undefined,
        fileName: selectedFile?.name,
        fileType: selectedFile?.type,
        fileSizeBytes: selectedFile?.size,
      });
      setResult(response);
      setStatus('done');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Message check service is unavailable.');
      setStatus('error');
    }
  };

  const handleWithdrawConsent = async () => {
    setIsWithdrawing(true);
    setWithdrawError(null);
    setMessageText('');
    setUrlInput('');
    setSelectedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    setResult(null);
    setStatus('idle');
    try {
      const res = await apiService.withdrawConsent(apiMode, {
        sessionId: activeSessionId,
        consentId,
        noticeVersion: CONSENT_NOTICE_VERSION,
      });
      withdrawConsentState(res.consentId, res.withdrawnAt);
      navigate('/consent?next=message&status=withdrawn');
    } catch (err) {
      if (apiMode === 'mock') {
        withdrawConsentState();
        navigate('/consent?next=message&status=withdrawn');
      } else {
        setWithdrawError(
          err instanceof Error
            ? err.message
            : 'Could not withdraw consent on the verification API.'
        );
      }
    } finally {
      setIsWithdrawing(false);
    }
  };

  return (
    <EditorialPageShell
      kicker="POST /check/message"
      headlineBlush="screen every"
      headlineInk="suspicious message"
      headlineMuted="before you click."
      description="Paste a message or URL, or attach an image or file for screening. Results reflect only the signals returned by the verification API."
      bgMotif="MSG"
      splitImage="/src/assets/images/inline_studio_lens_1798017951076.jpg"
      splitImageAlt="Optical screening lens inspection"
      splitLabel="[MESSAGE CHECK]"
      splitHeadline={['scan', 'links,', 'files &', 'text']}
      splitMeta="TEXT · URL · ATTACHMENT"
      splitCtaLabel="START LIVE CHECK"
      splitCtaTo="/consent"
      splitBottomLead="Phishing checks,"
      splitBottomStrong="instant — Zero storage"
      proofValue="3"
      proofCaption="VERDICT STATES RETURNED"
      rightMeta={
        <div className="flex flex-wrap items-center gap-4">
          <p className="font-mono text-[11px] text-[#5a5850]">
            /check/message · {apiMode === 'mock' ? 'Demo mode' : 'Live API'}
          </p>
          {consentDecision === 'accepted' && (
            <button
              type="button"
              disabled={isWithdrawing}
              onClick={() => void handleWithdrawConsent()}
              className="font-mono text-[10.5px] font-semibold text-[#5a5850] hover:text-[#151513] underline underline-offset-4 cursor-pointer disabled:opacity-50"
            >
              {isWithdrawing ? 'Withdrawing...' : 'Withdraw consent'}
            </button>
          )}
        </div>
      }
    >
      {withdrawError && (
        <div className="mb-6">
          <StatusState
            phase="failed"
            title="Consent withdrawal failed"
            description={`${withdrawError} Local inputs were cleared.`}
            onRetry={() => void handleWithdrawConsent()}
            retryLabel="Retry withdrawal"
          />
        </div>
      )}
      {consentDecision !== 'accepted' ? (
        <div className="border border-[#d9d5c8] bg-white p-8 sm:p-10 space-y-6">
          <div className="flex items-start gap-4">
            <Shield className="h-6 w-6 text-[#6f6d4c] shrink-0 mt-1" aria-hidden="true" />
            <div className="space-y-2 max-w-2xl">
              <p className="font-mono text-[11px] tracking-[0.06em] text-[#5a5850]">
                {consentDecision === 'declined'
                  ? 'CONSENT DECLINED — VERIFICATION NOT STARTED'
                  : 'CONSENT REQUIRED'}
              </p>
              <h2 className="font-display text-2xl sm:text-3xl font-medium tracking-tight text-[#151513]">
                {consentDecision === 'declined'
                  ? 'Message, link and file checking did not begin.'
                  : 'Review the consent notice before checking messages or files.'}
              </h2>
              <p className="text-sm text-[#4f4d46] leading-relaxed">
                Uploaded images, files and links are only processed after you explicitly accept the
                consent notice. Declining is never treated as suspicious, and you can exit or use
                the non-biometric fallback route.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-4 border-t border-[#e4e0d4]">
            <Link
              to="/consent?next=message"
              className="inline-flex items-center justify-center rounded-full bg-[#151513] hover:bg-[#6f6d4c] px-6 py-2.5 font-mono text-[11px] font-semibold tracking-[0.06em] uppercase text-[#f8f7f2] transition-colors"
            >
              Review consent notice
            </Link>
            <Link
              to="/fallback"
              className="inline-flex items-center justify-center rounded-full border border-[#151513] bg-white px-5 py-2.5 font-mono text-[11px] font-semibold tracking-[0.05em] uppercase text-[#151513] hover:bg-[#f3f1ea] transition-colors"
            >
              Alternative method
            </Link>
            <Link
              to="/"
              className="font-mono text-[11px] font-semibold text-[#5a5850] hover:text-[#151513] underline underline-offset-4 px-2"
            >
              Exit
            </Link>
          </div>
        </div>
      ) : (
      <div className="grid grid-cols-1 lg:grid-cols-12 border border-[#d9d5c8] bg-[#f8f7f2]">
        {/* Input form cell */}
        <form
          onSubmit={(e) => void handleSubmit(e)}
          className="lg:col-span-7 p-6 sm:p-8 lg:p-10 space-y-6 border-b lg:border-b-0 lg:border-r border-[#d9d5c8]"
        >
          <div className="flex items-center justify-between border-b border-[#d9d5c8] pb-3">
            <span className="font-mono text-[11px] text-[#5a5850]">01 / SUBMISSION INPUT</span>
            <span className="font-mono text-[11px] text-[#8f8d85]">TEXT · URL · FILE</span>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="msg-text" className="block text-xs font-semibold tracking-wide text-[#151513]">
              Message content
            </label>
            <textarea
              id="msg-text"
              rows={4}
              value={messageText}
              onChange={(e) => setMessageText(e.target.value)}
              placeholder="Paste the email, chat message, or SMS text you want to check..."
              className="w-full border border-[#cfcabe] bg-white px-4 py-3 text-sm text-[#151513] placeholder:text-[#9c998e] focus:border-[#151513] focus:outline-none resize-y"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="msg-url" className="block text-xs font-semibold tracking-wide text-[#151513]">
              Link or URL (optional)
            </label>
            <input
              id="msg-url"
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder="https://example.com/..."
              className="w-full border border-[#cfcabe] bg-white px-4 py-2.5 text-sm text-[#151513] placeholder:text-[#9c998e] focus:border-[#151513] focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <span className="block text-xs font-semibold tracking-wide text-[#151513]">
              Image or file attachment (optional)
            </span>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*,.pdf,.txt,.eml,.msg"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              className="sr-only"
              aria-label="Upload image or file for verification"
            />
            {selectedFile ? (
              <div className="flex items-center justify-between gap-3 border border-[#151513] bg-white px-4 py-3">
                <div className="flex items-center gap-3 min-w-0">
                  <FileText className="h-4 w-4 text-[#151513] shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-[#151513] truncate">{selectedFile.name}</p>
                    <p className="font-mono text-xs text-[#5a5850] tabular-nums">
                      {formatBytes(selectedFile.size)}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedFile(null);
                    if (fileInputRef.current) fileInputRef.current.value = '';
                  }}
                  className="p-1 text-[#5a5850] hover:text-[#151513] cursor-pointer"
                  aria-label="Remove attached file"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="w-full border border-dashed border-[#b6b2a3] bg-[#f3f1ea] px-4 py-6 flex flex-col items-center justify-center gap-2 text-center hover:border-[#151513] hover:bg-white transition-colors cursor-pointer"
              >
                <Upload className="h-5 w-5 text-[#151513]" aria-hidden="true" />
                <span className="text-sm font-medium text-[#151513]">
                  Choose an image or file to inspect
                </span>
                <span className="font-mono text-[11px] text-[#5a5850]">
                  PNG, JPG, PDF, TXT, EML — NEVER STORED LOCALLY
                </span>
              </button>
            )}
          </div>

          {apiMode === 'mock' && (
            <div className="pt-2 space-y-2 border-t border-[#e4e0d4]">
              <p className="font-mono text-[10px] tracking-wide text-[#5a5850]">
                LOAD DEMO SAMPLE
              </p>
              <div className="flex flex-wrap gap-2">
                {DEMO_SAMPLES.map((sample) => (
                  <button
                    key={sample.label}
                    type="button"
                    onClick={() => {
                      setMessageText(sample.text);
                      setUrlInput(sample.url);
                    }}
                    className="border border-[#cfcabe] bg-white px-3 py-1.5 text-xs font-medium text-[#151513] hover:border-[#151513] transition-colors cursor-pointer"
                  >
                    {sample.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="pt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#d9d5c8]">
            <button
              type="submit"
              disabled={!hasContent || status === 'checking'}
              className="inline-flex items-center justify-center gap-2 rounded-full bg-[#151513] px-7 py-3 font-mono text-[11px] font-semibold tracking-[0.06em] uppercase text-[#f8f7f2] hover:bg-[#6f6d4c] disabled:opacity-45 transition-colors cursor-pointer"
            >
              <span>{status === 'checking' ? 'Checking content...' : 'Submit for verification'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>

            {hasContent && (
              <button
                type="button"
                onClick={() => {
                  setMessageText('');
                  setUrlInput('');
                  setSelectedFile(null);
                  setResult(null);
                  setStatus('idle');
                }}
                className="font-mono text-xs text-[#5a5850] hover:text-[#151513] underline underline-offset-4 cursor-pointer"
              >
                Clear form
              </button>
            )}
          </div>
        </form>

        {/* Results cell */}
        <div className="lg:col-span-5 p-6 sm:p-8 lg:p-10 space-y-6 bg-[#f3f1ea]/65">
          <div className="flex items-center justify-between border-b border-[#d9d5c8] pb-3">
            <span className="font-mono text-[11px] text-[#5a5850]">02 / API VERDICT</span>
            <span className="h-2 w-2 rounded-full bg-[#e3b5c4]" aria-hidden="true" />
          </div>

          {status === 'idle' && (
            <div className="py-6 space-y-3">
              <p className="font-display text-2xl font-semibold tracking-tight text-[#9b988e] leading-tight">
                Waiting for content submission.
              </p>
              <p className="text-sm text-[#5a5850] leading-relaxed">
                Submit a message, link, or file to inspect the returned verdict (VERIFY, REVIEW, or
                REJECT) along with the exact reasons provided by the API.
              </p>
            </div>
          )}

          {status === 'checking' && (
            <StatusState
              phase="checking"
              title="Screening submitted content"
              description="Checking text patterns, URL structure, and file metadata via the verification API..."
            />
          )}

          {status === 'error' && (
            <StatusState
              phase="failed"
              title="Verification unavailable"
              description={errorMsg ?? 'Could not screen content right now.'}
              onRetry={() => void handleSubmit()}
            />
          )}

          {status === 'done' && result && (
            <div className="space-y-5">
              <div className="flex items-start justify-between gap-3 pb-4 border-b border-[#d9d5c8]">
                <div className="space-y-1">
                  <p className="font-mono text-[11px] text-[#5a5850]">{result.checkId}</p>
                  <h2 className="font-display text-xl font-semibold tracking-tight text-[#151513]">
                    {result.headline}
                  </h2>
                </div>
                <VerdictBadge status={result.status} size="md" />
              </div>

              {apiMode === 'live' && result.demoMode && (
                <p className="font-mono text-[10.5px] text-[#b45309]">
                  Note: The backend marked this response as demo/simulated data.
                </p>
              )}

              {(result.status === 'REVIEW' || result.status === 'REJECT') && (
                <WarningBanner
                  verdict={result.status}
                  signal={result.signals[0]?.name ?? 'Message screening'}
                  message={result.reasons[0] ?? result.headline}
                  timestamp={result.checkedAt}
                  tone="light"
                />
              )}

              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-xs text-[#5a5850]">
                <span className={`font-semibold ${RISK_LABELS[result.riskLevel].classNameLight}`}>
                  {RISK_LABELS[result.riskLevel].label}
                </span>
                <span aria-hidden="true">/</span>
                <span className="tabular-nums">{formatDateTime(result.checkedAt)}</span>
              </div>

              <div className="space-y-2">
                <p className="font-mono text-[11px] text-[#5a5850]">REASONS RETURNED</p>
                <ul className="space-y-1.5 text-sm text-[#151513] list-disc list-inside leading-relaxed">
                  {result.reasons.map((r, idx) => (
                    <li key={`${r}-${idx}`}>{r}</li>
                  ))}
                </ul>
              </div>

              <div className="space-y-2 pt-3 border-t border-[#d9d5c8]">
                <p className="font-mono text-[11px] text-[#5a5850]">SIGNALS CHECKED</p>
                <div className="divide-y divide-[#d9d5c8] border border-[#d9d5c8] bg-white">
                  {result.signals.map((sig) => (
                    <div key={sig.name} className="px-4 py-3 space-y-0.5">
                      <p className="text-xs font-semibold text-[#151513]">{sig.name}</p>
                      <p className="text-xs text-[#5a5850]">{sig.detail}</p>
                    </div>
                  ))}
                </div>
              </div>

              {result.signedVerdict && (
                <Link
                  to={`/verdict?token=${encodeURIComponent(result.signedVerdict.token)}`}
                  className="inline-flex w-full items-center justify-center gap-2 bg-[#151513] px-5 py-3 text-xs font-semibold tracking-wide text-[#f8f7f2] hover:bg-[#2c2b26] transition-colors"
                >
                  <span>Verify signed verdict</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              )}
            </div>
          )}
        </div>
      </div>
      )}
    </EditorialPageShell>
  );
}
