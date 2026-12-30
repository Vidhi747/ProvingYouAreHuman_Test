import { Link } from 'react-router-dom';
import { useAppContext } from '../../context/AppContext';

const FOOTER_MEDALLION_IMG = '/src/assets/images/footer_human_medallion_1798017953021.jpg';

export function SiteFooter() {
  const { apiMode, setApiMode } = useAppContext();

  return (
    <footer className="relative overflow-hidden bg-gradient-to-b from-[#2e1e15] via-[#171210] to-[#0b0a09] text-white">
      <div className="mx-auto max-w-[1280px] px-6 lg:px-10 pt-16 pb-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 pb-14 border-b border-white/10 items-start">
          <div className="lg:col-span-5 space-y-4">
            <p className="font-display text-lg font-semibold tracking-tight">
              Proving You Are Human
            </p>
            <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight leading-tight text-balance">
              Verify the human behind every call and message.
            </h2>
            <p className="text-sm text-white/65 leading-relaxed max-w-md">
              Built with explicit consent, real-time detection signals, non-biometric fallback
              paths, and independently verifiable signed verdicts.
            </p>

            {/* Clean API Mode switch placed in footer rather than top bar */}
            <div className="pt-3 flex flex-wrap items-center gap-3 text-xs text-white/70">
              <span>API mode:</span>
              <div className="inline-flex items-center rounded-lg bg-white/10 p-1">
                <button
                  type="button"
                  onClick={() => setApiMode('mock')}
                  className={`px-3 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                    apiMode === 'mock'
                      ? 'bg-white text-[#141210]'
                      : 'text-white/75 hover:text-white'
                  }`}
                >
                  Demo mode
                </button>
                <button
                  type="button"
                  onClick={() => setApiMode('live')}
                  className={`px-3 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                    apiMode === 'live'
                      ? 'bg-white text-[#141210]'
                      : 'text-white/75 hover:text-white'
                  }`}
                >
                  Live API
                </button>
              </div>
            </div>
          </div>

          <div className="lg:col-span-4 grid grid-cols-2 gap-8 text-sm">
            <div className="space-y-3">
              <p className="text-xs font-medium text-white/45">Verification</p>
              <ul className="space-y-2.5 text-white/80">
                <li>
                  <Link to="/consent" className="hover:text-white transition-colors">
                    Start Live Check
                  </Link>
                </li>
                <li>
                  <Link to="/liveness" className="hover:text-white transition-colors">
                    Liveness Challenge
                  </Link>
                </li>
                <li>
                  <Link to="/fallback" className="hover:text-white transition-colors">
                    Non-Biometric Fallback
                  </Link>
                </li>
                <li>
                  <Link to="/check-message" className="hover:text-white transition-colors">
                    Message Check
                  </Link>
                </li>
              </ul>
            </div>

            <div className="space-y-3">
              <p className="text-xs font-medium text-white/45">Trust & Review</p>
              <ul className="space-y-2.5 text-white/80">
                <li>
                  <Link to="/verdict" className="hover:text-white transition-colors">
                    Verify a Verdict
                  </Link>
                </li>
                <li>
                  <Link to="/dashboard" className="hover:text-white transition-colors">
                    Admin Dashboard
                  </Link>
                </li>
                <li>
                  <Link to="/consent?scenario=finance" className="hover:text-white transition-colors">
                    Finance Demo
                  </Link>
                </li>
                <li>
                  <Link to="/consent?scenario=hiring" className="hover:text-white transition-colors">
                    Hiring Demo
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          {/* Circular portrait medallion inspired by reference footer */}
          <div className="lg:col-span-3 flex justify-start lg:justify-end">
            <div className="relative h-44 w-44 flex items-center justify-center">
              <div className="medallion-dots absolute -inset-6 rounded-full" aria-hidden="true" />
              <div className="relative h-32 w-32 rounded-full overflow-hidden border border-white/25 bg-[#1a1512]">
                <img
                  src={FOOTER_MEDALLION_IMG}
                  alt="Warm portrait representing authentic human presence"
                  referrerPolicy="no-referrer"
                  className="h-full w-full object-cover scale-[1.08]"
                />
              </div>
            </div>
          </div>
        </div>

        <div className="pt-8 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-white/50">
          <p>© {new Date().getFullYear()} Proving You Are Human. All rights reserved.</p>
          <p>Zero raw video or audio frames are stored in the browser.</p>
        </div>
      </div>
    </footer>
  );
}
