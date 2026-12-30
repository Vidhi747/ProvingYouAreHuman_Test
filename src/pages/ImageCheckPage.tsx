import { useState, useRef, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Upload, X, Image, ArrowRight, Shield } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { VerdictBadge, WarningBanner } from '../components/shared';
import { StatusState } from '../components/ui/StatusState';
import { useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import { formatBytes, formatDateTime } from '../utils/formatters';
import { RISK_LABELS } from '../utils/status';
import type { ImageCheckResponse } from '../types/api';

export function ImageCheckPage() {
  const { apiMode } = useAppContext();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [status, setStatus] = useState<'idle' | 'checking' | 'done' | 'error'>('idle');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<ImageCheckResponse | null>(null);

  const hasContent = Boolean(selectedFile);

  const handleSubmit = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!hasContent || !selectedFile) return;
    setStatus('checking');
    setErrorMsg(null);
    setResult(null);
    try {
      const response = await apiService.checkImage(apiMode, selectedFile);
      setResult(response);
      setStatus('done');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Image check service is unavailable.');
      setStatus('error');
    }
  };

  const removeFile = () => {
    setSelectedFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <EditorialPageShell
      kicker="POST /check/image"
      headlineBlush="screen every"
      headlineInk="uploaded image"
      headlineMuted="before you trust it."
      description="Upload an image to run the available authenticity checks and AI model inference. Results reflect only the signals and detector outputs returned by the verification API."
      bgMotif="IMG"
      splitImage="/src/assets/images/inline_studio_lens_1798017951076.jpg"
      splitImageAlt="Optical screening lens inspection"
      splitLabel="[IMAGE CHECK]"
      splitHeadline={['upload,', 'analyze &', 'verify']}
      splitMeta="IMAGE · DETECTOR · AI"
      splitCtaLabel="START LIVE CHECK"
      splitCtaTo="/consent"
      splitBottomLead="Image signals,"
      splitBottomStrong="zero storage"
      proofValue="4"
      proofCaption="VERDICT STATES RETURNED"
      rightMeta={
        <p className="font-mono text-[11px] text-[#5a5850]">
          /check/image · {apiMode === 'mock' ? 'Demo mode' : 'Live API'}
        </p>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 border border-[#d9d5c8] bg-[#f8f7f2]">
        {/* Upload form cell */}
        <form
          onSubmit={(e) => void handleSubmit(e)}
          className="lg:col-span-7 p-6 sm:p-8 lg:p-10 space-y-6 border-b lg:border-b-0 lg:border-r border-[#d9d5c8]"
        >
          <div className="flex items-center justify-between border-b border-[#d9d5c8] pb-3">
            <span className="font-mono text-[11px] text-[#5a5850]">01 / SUBMISSION INPUT</span>
            <span className="font-mono text-[11px] text-[#8f8d85]">IMAGE ONLY</span>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="img-upload" className="block text-xs font-semibold tracking-wide text-[#151513]">
              Image to check
            </label>
            <input
              ref={fileInputRef}
              id="img-upload"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              onChange={(e) => {
                const file = e.target.files?.[0] ?? null;
                setSelectedFile(file);
              }}
              className="sr-only"
              aria-label="Upload image for verification"
            />
            {selectedFile ? (
              <div className="flex items-center justify-between gap-3 border border-[#151513] bg-white px-4 py-3">
                <div className="flex items-center gap-3 min-w-0">
                  <Image className="h-4 w-4 text-[#151513] shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-[#151513] truncate">{selectedFile.name}</p>
                    <p className="font-mono text-xs text-[#5a5850] tabular-nums">
                      {formatBytes(selectedFile.size)}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={removeFile}
                  className="p-1 text-[#5a5850] hover:text-[#151513] cursor-pointer"
                  aria-label="Remove attached image"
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
                  Choose an image to inspect
                </span>
                <span className="font-mono text-[11px] text-[#5a5850]">
                  PNG, JPG, WEBP — NEVER STORED LOCALLY
                </span>
              </button>
            )}
          </div>

          <div className="pt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#d9d5c8]">
            <button
              type="submit"
              disabled={!hasContent || status === 'checking'}
              className="inline-flex items-center justify-center gap-2 rounded-full bg-[#151513] px-7 py-3 font-mono text-[11px] font-semibold tracking-[0.06em] uppercase text-[#f8f7f2] hover:bg-[#6f6d4c] disabled:opacity-45 transition-colors cursor-pointer"
            >
              <span>{status === 'checking' ? 'Checking image...' : 'Submit for verification'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>

            {hasContent && (
              <button
                type="button"
                onClick={() => {
                  removeFile();
                  setResult(null);
                  setStatus('idle');
                  setErrorMsg(null);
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
            <span className="h-2 w-2 rounded-full bg-[#c2e3b0]" aria-hidden="true" />
          </div>

          {status === 'idle' && (
            <div className="py-6 space-y-3">
              <p className="font-display text-2xl font-semibold tracking-tight text-[#9b988e] leading-tight">
                Waiting for an image submission.
              </p>
              <p className="text-sm text-[#5a5850] leading-relaxed">
                Upload an image to inspect the returned verdict (VERIFY, REVIEW, or REJECT) along with the
                exact reasons, signals, and detector outputs provided by the API.
              </p>
            </div>
          )}

          {status === 'checking' && (
            <StatusState
              phase="checking"
              title="Screening uploaded image"
              description="Running metadata checks, forensic signals, and AI model inference via the verification API..."
            />
          )}

          {status === 'error' && (
            <StatusState
              phase="failed"
              title="Verification unavailable"
              description={errorMsg ?? 'Could not screen this image right now.'}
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

              {(result.status === 'REVIEW' || result.status === 'REJECT') && (
                <WarningBanner
                  verdict={result.status}
                  signal={result.signals[0]?.name ?? 'Image screening'}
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
                <span aria-hidden="true">/</span>
                <span>{result.latency_ms} ms</span>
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
                      <p className="font-mono text-[11px] text-[#5a5850] tabular-nums">
                        value {sig.value.toFixed(3)}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {result.detectors.length > 0 && (
                <div className="space-y-2 pt-3 border-t border-[#d9d5c8]">
                  <p className="font-mono text-[11px] text-[#5a5850]">DETECTOR OUTPUTS</p>
                  <div className="divide-y divide-[#d9d5c8] border border-[#d9d5c8] bg-white">
                    {result.detectors.map((det) => (
                      <div key={det.name} className="px-4 py-3 space-y-0.5">
                        <div className="flex items-center justify-between">
                          <p className="text-xs font-semibold text-[#151513]">{det.name}</p>
                          <span className="font-mono text-[11px] text-[#5a5850]">
                            {det.available ? 'available' : 'unavailable'}
                          </span>
                        </div>
                        {det.available && det.score !== null && (
                          <p className="text-xs text-[#5a5850]">
                            score {det.score.toFixed(4)} · confidence {det.confidence ?? 'uncalibrated'}
                          </p>
                        )}
                        {!det.available && (
                          <p className="text-xs text-[#5a5850]">Unavailable detector — not treated as fake evidence.</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-2 pt-3 border-t border-[#d9d5c8]">
                <p className="font-mono text-[11px] text-[#5a5850]">IMAGE SUMMARY</p>
                <div className="bg-white border border-[#d9d5c8] px-4 py-3 space-y-1 text-xs">
                  <div className="flex justify-between">
                    <span className="text-[#5a5850]">format</span>
                    <span className="text-[#151513]">{result.image.format}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#5a5850]">mime type</span>
                    <span className="text-[#151513]">{result.image.mime_type}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#5a5850]">size</span>
                    <span className="text-[#151513] font-mono tabular-nums">{formatBytes(result.image.size_bytes)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#5a5850]">dimensions</span>
                    <span className="text-[#151513]">{result.image.width} × {result.image.height}</span>
                  </div>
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
    </EditorialPageShell>
  );
}
