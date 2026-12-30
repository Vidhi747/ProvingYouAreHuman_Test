
import {
  ShieldCheck,
  ShieldAlert,
  ShieldX,
  Users,
  Headphones,
} from 'lucide-react';

import {
  getHiringDecision,
  getHelpdeskDecision,
} from '../../utils/demoDecisions';

interface DemoDecisionPanelProps {
  scenario: 'finance' | 'hiring' | 'helpdesk';
  verdict: string;
  faceMatch?: boolean | null;
  samePerson?: boolean | null;
}

export function DemoDecisionPanel({
  scenario,
  verdict,
  faceMatch = null,
  samePerson = null,
}: DemoDecisionPanelProps) {
  if (scenario === 'finance') return null;

  const isHiring = scenario === 'hiring';

  const decision = isHiring
    ? getHiringDecision(verdict, faceMatch, samePerson)
    : getHelpdeskDecision(verdict);

  const styles = {
    success: 'border-green-200 bg-green-50 text-green-800',
    warning: 'border-amber-200 bg-amber-50 text-amber-800',
    danger: 'border-red-200 bg-red-50 text-red-800',
  };

  const DecisionIcon =
    decision.status === 'success'
      ? ShieldCheck
      : decision.status === 'danger'
        ? ShieldX
        : ShieldAlert;

  const formatMatch = (value: boolean | null) => {
    if (value === true) return 'Simulated match';
    if (value === false) return 'Simulated mismatch';
    return 'Not performed';
  };

  return (
    <section className="border border-[#d9d5c8] bg-white p-6 space-y-4">

      <div className="flex items-center gap-2">
        {isHiring ? (
          <Users className="h-5 w-5" />
        ) : (
          <Headphones className="h-5 w-5" />
        )}

        <h3 className="font-display text-lg font-semibold text-[#151513]">
          {isHiring
            ? 'Hiring Verification'
            : 'IT Help-Desk Verification'}
        </h3>
      </div>

      <p className="font-mono text-[10px] tracking-wide text-[#5a5850]">
        SCENARIO DECISION · DEMONSTRATION ONLY
      </p>

      <div className="space-y-3 border-y border-[#e4e0d4] py-4 text-xs">

        <div className="flex justify-between gap-3">
          <span className="text-[#5a5850]">
            Core verdict
          </span>

          <span className="font-semibold">
            {verdict.toUpperCase()}
          </span>
        </div>

        {isHiring ? (
          <>
            <div className="flex justify-between gap-3">
              <span className="text-[#5a5850]">
                Profile photo comparison
              </span>

              <span className="font-medium">
                {formatMatch(faceMatch)}
              </span>
            </div>

            <div className="flex justify-between gap-3">
              <span className="text-[#5a5850]">
                Cross-round identity check
              </span>

              <span className="font-medium">
                {formatMatch(samePerson)}
              </span>
            </div>
          </>
        ) : (
          <div className="flex justify-between gap-3">
            <span className="text-[#5a5850]">
              Requested action
            </span>

            <span className="font-semibold">
              MFA Reset
            </span>
          </div>
        )}

      </div>

      <div
        className={`border p-4 space-y-2 ${styles[decision.status]}`}
      >
        <div className="flex items-center gap-2">
          <DecisionIcon className="h-5 w-5 shrink-0" />

          <p className="text-xs font-bold tracking-wide">
            {decision.title}
          </p>
        </div>

        <p className="text-xs leading-relaxed">
          {decision.description}
        </p>
      </div>

      <p className="text-[10px] leading-relaxed text-[#5a5850]">
        {isHiring
          ? 'This demonstration does not make employment decisions or establish a candidate’s identity.'
          : 'This demonstration does not perform an actual MFA reset. Existing authorization procedures remain mandatory.'}
      </p>

    </section>
  );
}
