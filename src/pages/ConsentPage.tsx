import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { EditorialPageShell } from '../components/layout/EditorialPageShell';
import { ConsentCard } from '../components/consent/ConsentCard';
import { CONSENT_NOTICE_VERSION, useAppContext } from '../context/AppContext';
import { apiService } from '../services/api';
import { DEMO_SCENARIOS } from '../utils/status';
import type { DemoScenarioId } from '../types/verdict';

export function ConsentPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { apiMode, activeScenario, setActiveScenario, recordConsentState, activeSessionId } =
    useAppContext();

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const scenarioParam = searchParams.get('scenario');
    if (scenarioParam === 'finance' || scenarioParam === 'hiring' || scenarioParam === 'helpdesk') {
      setActiveScenario(scenarioParam);
    }
  }, [searchParams, setActiveScenario]);

  const scenario = DEMO_SCENARIOS[activeScenario];

  const handleDecision = async (decision: 'accepted' | 'declined') => {
    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const response = await apiService.submitConsent(apiMode, {
        decision,
        scenario: activeScenario,
        sessionId: activeSessionId,
        noticeVersion: CONSENT_NOTICE_VERSION,
      });
      recordConsentState(decision, response.sessionId, response.consentId);
      if (decision === 'accepted') {
        navigate(`/live-check?scenario=${activeScenario}`);
      } else {
        navigate('/fallback?reason=declined');
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : 'Could not record consent right now. Please try again.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <EditorialPageShell
      kicker="POST /consent · Explicit Opt-in"
      headlineBlush="explicit consent"
      headlineInk="before any lens"
      headlineMuted="or microphone."
      description="No device permission prompt is triggered until you accept below. Declining routes you straight to the non-biometric verification code path."
      bgMotif="OPT"
      splitImage="/src/assets/images/hero_human_portrait_1798017951398.jpg"
      splitImageAlt="Participant bathed in natural light"
      splitLabel="[CONSENT FIRST]"
      splitHeadline={['your', 'choice,', 'never', 'blocked']}
      splitMeta="BIOMETRIC OR CODE FALLBACK"
      splitCtaLabel="CODE FALLBACK"
      splitCtaTo="/fallback"
      splitBottomLead="Explicit opt-in,"
      splitBottomStrong="zero dark patterns"
      proofValue="100%"
      proofCaption="CONSENT BEFORE CAPTURE"
      rightMeta={
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 font-medium text-[#151513] underline underline-offset-4"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Overview</span>
          </Link>
          <span className="font-mono text-[11px] text-[#5a5850]">{activeSessionId}</span>
        </div>
      }
    >
      <div className="space-y-6">
        {apiMode === 'mock' && (
          <div className="flex flex-wrap items-center justify-between gap-3 border border-[#d9d5c8] bg-white px-5 py-3.5">
            <span className="font-mono text-[11px] tracking-wide text-[#5a5850]">
              DEMO SCENARIO SCRIPT
            </span>
            <div className="flex flex-wrap items-center border border-[#151513]">
              {(['finance', 'hiring', 'helpdesk'] as DemoScenarioId[]).map((id) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveScenario(id)}
                  className={`px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    activeScenario === id
                      ? 'bg-[#151513] text-[#f8f7f2]'
                      : 'bg-white text-[#151513] hover:bg-[#f3f1ea]'
                  }`}
                >
                  {DEMO_SCENARIOS[id].shortTitle}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="border border-[#d9d5c8] bg-white">
          <ConsentCard
            scenarioLabel={apiMode === 'mock' ? `${scenario.title} (Demo)` : undefined}
            onAccept={() => void handleDecision('accepted')}
            onDecline={() => void handleDecision('declined')}
            onChooseFallback={() => void handleDecision('declined')}
            isSubmitting={isSubmitting}
            errorMessage={errorMessage}
          />
        </div>
      </div>
    </EditorialPageShell>
  );
}
