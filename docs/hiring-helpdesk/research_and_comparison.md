# Proving You're Human — Research and Comparison

**Module:** Hiring and IT Help-Desk Verification
**Owner:** Ridham Gupta

## 1. Hiring Fraud

Recruitment fraud can involve candidates misrepresenting their identities during online interviews.

### Types of Hiring Fraud

- Deepfake impersonation: AI-generated or manipulated video is used to impersonate another individual.
- Proxy interviews: Another person attends an interview on behalf of the actual candidate.
- Identity mismatch: The interviewee does not match the submitted identity photograph.
- Cross-round impersonation: Different individuals attend different interview rounds for the same candidate.

### Proposed Solution

Our platform introduces consent-based live verification, deepfake detection, liveness checks and face comparison to identify potential identity inconsistencies.

## 2. IT Help-Desk Fraud

Help-desk fraud involves impersonating an employee to obtain unauthorized access to organizational accounts.

### Proposed Solution

Before approving an MFA reset, the help-desk agent initiates a live identity-verification check.

The core API returns one of three verdicts:

- Verify: Proceed with existing authorization requirements.
- Review: Hold the request and perform additional verification.
- Reject: Block the requested action.

## 3. Today vs With Us

| Existing verification approach | With Proving You're Human |
|---|---|
| Manual visual inspection | AI-assisted live verification |
| Manual identity comparison | Consent-based face comparison |
| Separate interview rounds | Same-person consistency checks |
| Help-desk identity questions | Additional live verification |
| Agent-dependent decisions | Verification-based security gate |
| Manual identification of suspicious activity | Automated suspicious-signal detection |
| Manual escalation | Structured Verify, Review or Reject verdicts |

## 4. Privacy and Security

- Obtain consent before biometric verification.
- Do not permanently store raw biometric media.
- Provide non-biometric verification alternatives.
- Hold sensitive actions when verification is inconclusive.
- Use authorized or synthetic testing data.

## 5. Limitations

- Detection models may produce false positives and false negatives.
- Poor lighting and audio quality may affect results.
- A verified live person is not necessarily an authorized employee.
- The platform supplements existing security controls rather than replacing them.
- Cross-round face comparison requires an approved reference-data handling policy.

## 6. Supporting Research and Evidence

### 6.1 Remote Hiring Fraud

The FBI's Internet Crime Complaint Center issued an advisory in June 2022 documenting the use of deepfakes, manipulated audio and stolen personal information in remote job applications.

This supports the need to investigate additional identity verification during virtual recruitment.

Reference: FBI Internet Crime Complaint Center (IC3), June 28, 2022.

Source:
https://www.ic3.gov/psa/2022/psa220628

### 6.2 IT Help-Desk Social Engineering

The joint cybersecurity advisory concerning Scattered Spider documents attacks involving manipulation of IT help-desk personnel to obtain password resets or changes to MFA credentials.

Our proposed verification gate introduces an additional security check before sensitive account recovery actions.

Reference: CISA and FBI, Scattered Spider Cybersecurity Advisory.

Source:
https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-320a

### 6.3 Biometric Identity Verification

NIST SP 800-63A-4 describes safeguards for remote biometric identity proofing, including presentation attack detection.

This provides a technical reference for our proposed combination of face comparison and liveness verification.

Reference: NIST SP 800-63A-4, Identity Proofing and Enrollment.

Source:
https://pages.nist.gov/800-63-4/sp800-63a.html

### 6.4 Authentication and Biometric Privacy

NIST SP 800-63B-4 identifies limitations of biometric authentication, including incorrect matches, incorrect rejections and privacy risks.

Our proposed system therefore treats biometric results as supplementary verification signals rather than independent authorization for sensitive actions.

Reference: NIST SP 800-63B-4, Authentication and Authenticator Management.

Source:
https://pages.nist.gov/800-63-4/sp800-63b.html

## 7. Current Implementation Status

### Completed

- Hiring and IT help-desk decision logic.
- Scenario selection and scenario-specific frontend panels.
- Integration with the existing core API and signed verdict workflow.
- Hiring verification module response scaffold.
- Server-side hiring consent validation.
- Mandatory manual review when biometric comparison is unavailable.
- Hiring verdict invalidation following consent withdrawal.
- Previously issued hiring tokens rejected after re-consent.
- Explicit simulation labeling for hiring API results.
- Non-biometric manual verification fallback.
- Sequential verification polling and fallback handling.
- Camera and microphone shutdown on consent-related fallback.
- Pending camera permission request safeguards.
- Cached consent and verdict cleanup on fallback.
- Scenario scripts and supporting research documentation.

### Testing and Validation

- All 10 manual decision logic test cases passed.
- All 15 automated local API integration checks passed.
- Existing fusion and verdict-signing tests passed.
- Hiring declined-consent browser test passed.
- Hiring accepted-consent browser test passed.
- Withdrawn-session fallback redirection passed.
- Expired verdict handling passed.
- Finance API regression test passed.
- Help-desk API and core browser regression tests passed.
- TypeScript validation passed.
- Final frontend production build passed.
- Final withdrawal fallback and fresh session ID retest passed.
- Git whitespace validation passed.

### Pending and Known Limitations

- Actual profile face comparison.
- Actual same-person comparison across interview rounds.
- Integration of validated biometric comparison results.
- Formal approval of biometric reference-data handling policies.
- Biometric accuracy and attack-resistance evaluation.
- Industry interviews and workflow validation.
- Production authentication and session authorization.
- Immediate withdrawal notification for completed sessions.
- Runtime testing of pending camera permission cancellation.
- Withdrawal testing during an already-running verification check.

- Final integration pull request and team review.

### Demonstration Scope

The hiring workflow uses simulated detection signals and a
conservative manual-review safeguard. Unavailable biometric
comparisons cannot produce a successful hiring verification.

Consent withdrawal invalidates previously issued hiring verdicts
and blocks subsequent hiring detection requests.

The frontend redirects to manual verification when the backend
returns a consent-related fallback instruction.

Completed sessions do not receive immediate withdrawal
notifications. Verdict validity must be checked with the backend.

Profile face matching and cross-round identity comparison
are not operational. The current implementation does not
process or retain biometric reference photos or face embeddings.

The optional web face-search feature is excluded from this
demonstration.

The help-desk demonstration does not perform actual MFA resets.
A Verify verdict would not replace existing authorization checks.

The hiring demonstration does not make employment decisions.

Simulated detection signals must not be interpreted as evidence
of actual deepfake detection, impersonation or identity fraud.

## 8. Research Conclusion

Published cybersecurity advisories establish the relevance of remote hiring fraud and help-desk impersonation. Digital identity guidelines provide a foundation for designing supplementary verification safeguards.

Proving You're Human aims to address these risks through structured verification workflows, consent-based identity checks and scenario-specific security decisions.

The platform is designed to supplement existing recruitment and account recovery procedures rather than replace them.

Its effectiveness must be established through further implementation, integration and testing.

The comparison table represents proposed improvements, not measured advantages over existing systems.

No claim of NIST compliance, guaranteed identity verification or proven fraud prevention is made.