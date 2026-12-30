# Hiring Verification Workflow

**Author:** Ridham Gupta
**Version:** 0.1.0

## Overview

This module provides a preliminary hiring identity-verification workflow compatible with the shared Core API.

## Implemented Components

- `face_match.py`: Builds schema-compatible ModuleResponse objects.
- `verification_workflow.py`: Provides inconclusive verification responses and manual-review safeguards.
- `consent_check.py`: Checks the latest recorded consent decision.

## Privacy

- Consent is required before biometric processing.
- No raw face photographs or embeddings are stored by this module.
- No persistent cross-round reference photographs.
- Missing, declined or withdrawn consent is treated as invalid.
- Optional web face search is excluded from the current implementation.

## Testing

Run from the repository root:

```bash
python -m api.hiring.verification_workflow
python -m api.hiring.consent_check
```

Manually tested conditions:

- Missing and unknown consent
- Accepted consent
- Declined consent
- Renewed consent
- Withdrawn consent
- Failed liveness
- Missing verification results
- Incomplete identity checks

All expected functional outputs were observed. A temporary SQLite database cleanup error occurred on Windows and was resolved by removing the temporary test directory after the process exited.

## Current Limitations

- Actual biometric face matching is not implemented.
- Cross-round identity comparison is not implemented.
- Incomplete identity checks require manual review.
- The consent helper does not establish session authorization or consent scope.
- Actual biometric comparison and production authorization remain pending.
- This module must not be used to make automated employment decisions.

## Integration

The module follows the shared ModuleResponse schema in api/schemas.py.

The hiring scaffold is integrated with api/main.py.

- Hiring consent is validated before verification completes.
- Missing or withdrawn consent triggers manual review.
- Incomplete biometric checks cannot produce a Verify verdict.
- Hiring verdicts are explicitly labeled as demonstrations.
- Withdrawn and superseded hiring tokens are invalidated.
- The frontend stops polling and media capture on fallback.
- Cached consent and verdict state are cleared on fallback.

## Integration Validation

- All 15 local API integration checks passed.
- Existing fusion and signing tests passed.
- Hiring accepted and declined consent browser tests passed.
- Withdrawn-session fallback redirection passed.
- Finance API and help-desk core regression tests passed.
- TypeScript lint and production build passed.

## Additional Limitations

- Detection signals remain simulated.
- Completed sessions do not receive immediate withdrawal updates.
- Pending camera cancellation and concurrent withdrawal require further testing.
- Final withdrawal fallback and fresh session ID retest passed.
- Integration tests were executed from the terminal.
- Final integration requires Core API owner review.
