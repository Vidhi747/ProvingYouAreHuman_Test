import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';

interface SiteHeaderProps {
  variant?: 'transparent-dark' | 'light';
}

const NAV_LINKS = [
  { to: '/check-message', label: 'Message Check' },
  { to: '/liveness', label: 'Liveness' },
  { to: '/verdict', label: 'Verify Verdict' },
  { to: '/dashboard', label: 'Dashboard' },
];

export function SiteHeader({ variant = 'light' }: SiteHeaderProps) {
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const isDark = variant === 'transparent-dark';

  return (
    <header
      className={`w-full z-40 ${
        isDark
          ? 'bg-transparent text-white'
          : 'bg-white/95 backdrop-blur-sm text-[#141210] border-b border-[#e6e2dc] sticky top-0'
      }`}
    >
      <div className="mx-auto max-w-[1280px] px-6 lg:px-10 h-16 flex items-center justify-between gap-8">
        {/* Zone 1: Single-line brand wordmark */}
        <Link
          to="/"
          className={`font-display text-base font-semibold tracking-tight whitespace-nowrap shrink-0 ${
            isDark ? 'text-white' : 'text-[#141210]'
          }`}
        >
          Proving You Are Human
        </Link>

        {/* Zone 2: 4 concise single-line text links */}
        <nav className="hidden md:flex items-center gap-7 text-sm font-medium" aria-label="Primary">
          {NAV_LINKS.map((link) => {
            const active = location.pathname === link.to;
            return (
              <Link
                key={link.to}
                to={link.to}
                className={`whitespace-nowrap shrink-0 transition-colors hover:underline underline-offset-4 ${
                  isDark
                    ? active
                      ? 'text-white underline'
                      : 'text-white/80 hover:text-white'
                    : active
                      ? 'text-[#141210] underline'
                      : 'text-[#5c5752] hover:text-[#141210]'
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        {/* Zone 3: 1 primary action + mobile menu button */}
        <div className="flex items-center gap-3 shrink-0">
          <Link
            to="/consent"
            className={`hidden sm:inline-flex items-center justify-center rounded-lg px-4 py-2 text-sm font-medium whitespace-nowrap shrink-0 transition-colors ${
              isDark
                ? 'bg-white text-[#141210] hover:bg-white/90'
                : 'bg-[#141210] text-white hover:bg-[#2a2521]'
            }`}
          >
            Start Verification
          </Link>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className={`md:hidden inline-flex items-center justify-center p-2 rounded-lg transition-colors cursor-pointer ${
              isDark ? 'text-white hover:bg-white/10' : 'text-[#141210] hover:bg-[#f6f4f0]'
            }`}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div
          className={`md:hidden border-t px-6 py-4 space-y-2 ${
            isDark
              ? 'bg-[#0e0d0c]/95 border-white/10 text-white backdrop-blur-md'
              : 'bg-white border-[#e6e2dc] text-[#141210]'
          }`}
        >
          {NAV_LINKS.map((link) => (
            <Link
              key={link.to}
              to={link.to}
              onClick={() => setMobileOpen(false)}
              className={`block py-2 text-sm font-medium ${
                isDark ? 'text-white/85 hover:text-white' : 'text-[#5c5752] hover:text-[#141210]'
              }`}
            >
              {link.label}
            </Link>
          ))}
          <Link
            to="/consent"
            onClick={() => setMobileOpen(false)}
            className={`mt-2 inline-flex w-full items-center justify-center rounded-lg px-4 py-2.5 text-sm font-medium ${
              isDark ? 'bg-white text-[#141210]' : 'bg-[#141210] text-white'
            }`}
          >
            Start Verification
          </Link>
        </div>
      )}
    </header>
  );
}
