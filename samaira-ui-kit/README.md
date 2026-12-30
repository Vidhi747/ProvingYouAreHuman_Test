# Proving You Are Human — Shared UI Kit (Samaira)

Self-contained React + TypeScript + Tailwind CSS components for **VerdictBadge** and **WarningBanner** (`LiveAlertBanner`).

## Requirements

- React 18+ / 19+
- Tailwind CSS
- `lucide-react` (`npm install lucide-react`)

## Files included

- `VerdictBadge.tsx` — Unified `VERIFY` (green), `REVIEW` (amber), `REJECT` (red) badge with icon + label
- `WarningBanner.tsx` — Signal-aware alert banner (`WarningBanner` and `LiveAlertBanner` exports)
- `status.ts` — Shared `VERDICT_META` and `RISK_LABELS` colour tokens
- `types.ts` — `VerdictStatus`, `RiskLevel`, and `VerdictStyleMeta`
- `formatters.ts` — `formatTimeOnly` helper
- `index.ts` — Single barrel export

## Usage

```tsx
import { VerdictBadge, WarningBanner } from './samaira-ui-kit';

export function MessageResult() {
  return (
    <div className="space-y-4">
      <VerdictBadge status="REJECT" size="md" variant="subtle" tone="light" />

      <WarningBanner
        verdict="REJECT"
        signal="Domain screening"
        message="Suspicious link domain impersonates internal portal."
        timestamp={new Date().toISOString()}
        tone="light"
      />
    </div>
  );
}
```
