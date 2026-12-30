# Proving You're Human — Scenario Scripts

**Module:** Hiring and IT Help-Desk Verification
**Owner:** Ridham Gupta

## Scenario 1: Genuine Candidate

- The genuine candidate joins an online interview.
- The candidate provides consent for identity verification.
- The system performs video detection, identity comparison and required liveness checks.
- The core API returns Verify.
- The interview proceeds normally.

**Expected result:** Genuine candidate verified.

## Scenario 2: Fraudulent Candidate

- A simulated deepfake or proxy candidate joins the interview.
- The system performs consent-based verification checks.
- Suspicious detection signals or identity mismatches are identified.
- The core API returns Review or Reject.
- The interviewer pauses the process for further verification.

**Expected result:** Suspicious candidate flagged.

## Scenario 3: Genuine Help-Desk Caller

- A genuine employee requests an MFA reset.
- The help-desk agent initiates identity verification.
- The employee provides consent and completes the required checks.
- The core API returns Verify.
- The simulated MFA reset becomes eligible for approval.

**Expected result:** Reset permitted, subject to existing security requirements.

## Scenario 4: Fraudulent Help-Desk Caller

- A simulated impersonator requests an MFA reset.
- The help-desk agent initiates mandatory verification.
- The system identifies suspicious signals or failed verification.
- The core API returns Review or Reject.
- The reset remains blocked pending appropriate verification.

**Expected result:** Unauthorized MFA reset prevented.

## Additional Test Cases

- Different candidates appearing across interview rounds.
- Candidate profile-photo mismatch.
- Consent declined — offer non-biometric verification.
- API failure or timeout — hold the sensitive action.
- Inconclusive verification — require manual review.

## Testing and Privacy Requirements

- Use authorized participants or synthetic test data.
- Obtain consent before biometric verification.
- Do not permanently store raw biometric data.
- Treat expected outcomes as test targets, not measured results.
