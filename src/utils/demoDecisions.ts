
// Hiring and IT Help-Desk Demo Decision Logic
// Author: Ridham Gupta
// Demonstration only — no actual hiring or account reset decisions.

export type DemoDecision = {
  title: string;
  status: 'success' | 'warning' | 'danger';
  description: string;
};

export function getHelpdeskDecision(
  verdict: string
): DemoDecision {
  const result = verdict.trim().toUpperCase();

  if (result === 'VERIFY') {
    return {
      title: 'RESET ELIGIBLE',
      status: 'success',
      description:
        'Simulated verification passed. Existing identity and authorization checks are still required before an MFA reset.',
    };
  }

  if (result === 'REJECT') {
    return {
      title: 'RESET BLOCKED',
      status: 'danger',
      description:
        'Verification failed. Do not proceed with the MFA reset.',
    };
  }

  return {
    title: 'RESET ON HOLD',
    status: 'warning',
    description:
      'Additional identity verification is required before proceeding.',
  };
}

export function getHiringDecision(
  verdict: string,
  faceMatch: boolean | null = null,
  samePerson: boolean | null = null
): DemoDecision {
  const result = verdict.trim().toUpperCase();

  if (result === 'REJECT') {
    return {
      title: 'VERIFICATION FAILED',
      status: 'danger',
      description:
        'Verification failed. Refer the session for manual identity review.',
    };
  }

  if (faceMatch === false) {
    return {
      title: 'PROFILE MISMATCH',
      status: 'warning',
      description:
        'The profile comparison indicates a mismatch. Manual review is required.',
    };
  }

  if (samePerson === false) {
    return {
      title: 'CROSS-ROUND MISMATCH',
      status: 'warning',
      description:
        'The identity comparison across interview rounds requires manual review.',
    };
  }

  if (
    result === 'VERIFY' &&
    faceMatch === true &&
    samePerson === true
  ) {
    return {
      title: 'VERIFICATION CHECKS PASSED',
      status: 'success',
      description:
        'All simulated identity checks passed. This is not an employment decision.',
    };
  }

  if (result === 'VERIFY') {
    return {
      title: 'ADDITIONAL CHECKS REQUIRED',
      status: 'warning',
      description:
        'The core verification passed, but profile or cross-round identity checks are incomplete.',
    };
  }

  return {
    title: 'REVIEW REQUIRED',
    status: 'warning',
    description:
      'Additional verification and manual review are required.',
  };
}
