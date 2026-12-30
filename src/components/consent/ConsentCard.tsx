import { Shield, Lock, ArrowRight } from 'lucide-react';

interface ConsentCardProps {
  scenarioLabel?: string;
  onAccept: () => void;
  onDecline: () => void;
  onChooseFallback: () => void;
  isSubmitting?: boolean;
  errorMessage?: string | null;
}

export function ConsentCard({
  scenarioLabel,
  onAccept,
  onDecline,
  onChooseFallback,
  isSubmitting = false,
  errorMessage,
}: ConsentCardProps) {
  return (
    <div className="bg-white p-6 sm:p-10 space-y-8">
      <div className="space-y-3 border-b border-[#e4e0d4] pb-6">
        <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10.5px] tracking-[0.06em] text-[#5a5850]">
          <span>01 / EXPLICIT CONSENT NOTICE</span>
          {scenarioLabel && (
            <span className="text-[#151513] font-semibold uppercase">{scenarioLabel}</span>
          )}
        </div>
        <h2 className="font-display text-3xl sm:text-4xl font-medium tracking-[-0.035em] text-[#151513] leading-tight text-balance">
          Before we turn on your camera or microphone
        </h2>
        <p className="text-sm sm:text-base text-[#4f4d46] leading-relaxed max-w-2xl">
          This check helps confirm you are a real person taking part in this session. Your browser
          will never activate the camera or microphone until you explicitly accept below.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 py-2">
        <div className="border border-[#d9d5c8] bg-[#f8f7f2] p-5 space-y-2">
          <div className="flex items-center gap-2 font-mono text-[11px] font-semibold tracking-[0.04em] text-[#151513]">
            <Shield className="h-4 w-4 text-[#6f6d4c]" aria-hidden="true" />
            <span>WHAT IS PROCESSED</span>
          </div>
          <p className="text-sm text-[#4f4d46] leading-relaxed">
            During liveness verification, webcam video is temporarily uploaded to the server for
            processing. Face and hand landmarks may be extracted from video frames. Audio may also
            be extracted to verify spoken challenges and is sent to Google Speech Recognition for
            transcription.
          </p>
        </div>

        <div className="border border-[#d9d5c8] bg-[#f8f7f2] p-5 space-y-2">
          <div className="flex items-center gap-2 font-mono text-[11px] font-semibold tracking-[0.04em] text-[#151513]">
            <Lock className="h-4 w-4 text-[#6f6d4c]" aria-hidden="true" />
            <span>WHAT IS STORED AND DELETED</span>
          </div>
          <p className="text-sm text-[#4f4d46] leading-relaxed">
            Original video, converted video and extracted audio files are temporarily stored and
            automatically deleted after verification. Raw video and audio recordings are not
            permanently stored in the project's database or audit logs. Limited session
            information, verification results and signed verdict metadata may be retained according
            to the project's retention policy.
          </p>
        </div>
      </div>

      <div className="space-y-3 text-sm text-[#4f4d46] border-t border-[#e4e0d4] pt-6">
        <p className="font-mono text-[10.5px] tracking-[0.06em] text-[#5a5850]">
          02 / HOW VERIFICATION WORKS
        </p>
        <ol className="space-y-2 list-decimal list-inside leading-relaxed">
          <li>You accept this notice and grant browser permission for your webcam and microphone.</li>
          <li>Video and audio are processed for liveness checks, and extracted audio may be sent to Google Speech Recognition for transcription.</li>
          <li>When finished, a signed verdict is issued that you can share and verify independently.</li>
        </ol>
      </div>

      {errorMessage && (
        <div
          className="border border-[#fecaca] bg-[#fef2f2] px-4 py-3 text-sm text-[#991b1b]"
          role="alert"
        >
          {errorMessage}
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-4 border-t border-[#d9d5c8]">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onAccept}
            className="inline-flex items-center justify-center rounded-full bg-[#151513] hover:bg-[#6f6d4c] px-6 py-3 font-mono text-[11px] font-semibold tracking-[0.06em] text-[#f8f7f2] disabled:opacity-60 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            {isSubmitting ? 'RECORDING CONSENT...' : 'ACCEPT & START LIVE CHECK'}
          </button>

          <button
            type="button"
            disabled={isSubmitting}
            onClick={onDecline}
            className="inline-flex items-center justify-center border border-[#151513] bg-white px-5 py-2.5 font-mono text-[11px] font-semibold tracking-[0.05em] text-[#151513] hover:bg-[#f3f1ea] disabled:opacity-60 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            DECLINE
          </button>
        </div>

        <button
          type="button"
          disabled={isSubmitting}
          onClick={onChooseFallback}
          className="inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold text-[#151513] underline underline-offset-4 decoration-[#a4a174] hover:decoration-[#151513] transition-colors whitespace-nowrap shrink-0 cursor-pointer self-start sm:self-auto"
        >
          <span>USE CODE FALLBACK INSTEAD</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
