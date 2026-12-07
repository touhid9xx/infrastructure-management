# Frontend — IT Infrastructure Management Platform

Next.js 16 (App Router, TypeScript strict) · Tailwind v4 · shadcn/ui tokens ·
TanStack Query v5 · Zustand (UI state only) · Zod boundary schemas ·
next-themes · Framer Motion · Sonner · Lucide. **pnpm only.**

## Run (PowerShell, from this folder)

```powershell
cd frontend
pnpm install
Copy-Item .env.example .env.local
pnpm dlx playwright install chromium   # once, for the e2e gate
pnpm dev                                # http://localhost:3000 (tab 1)
```

Gate (tab 2) — build + headless browserless DOM assertions:

```powershell
pnpm run build
pnpm exec playwright test
curl.exe -sS -o NUL -w "%{http_code}`n" http://localhost:3000/
```

> Why `pnpm exec` and not `pnpm dlx playwright test`? Spec contradiction,
> verified locally: the dlx runner and a locally-installed `@playwright/test`
> are different module instances ("Playwright Test did not expect test() to
> be called here"), and without a local install the config/spec imports fail
> with `Cannot find module '@playwright/test'`. `pnpm exec` runs the locally
> pinned `@playwright/test` binary — still pnpm-only, no npx/npm. Chromium:
> `pnpm exec playwright install chromium` (once).

Fallback if Playwright can't run: the curl 200 above plus
`Select-String -Path ".next\server\app\index.html" -Pattern 'data-testid="hero"'`
over the prerendered build output (Next 16/Turbopack splits client
components out of `page.js`, so the marker lives in `index.html`).

## F1 surface (assertable `data-testid`s)

- `hero` — animated gradient hero with capability chips (NET/HYP/SAN/NAS/OS)
- `theme-toggle` — light/dark switch (next-themes, class strategy)
- `api-status` / `api-status-text` — live `GET /healthz` via TanStack Query +
  typed client (`src/lib/api/client.ts`, base URL from
  `NEXT_PUBLIC_API_BASE_URL`)

State rules: server state in TanStack Query (key factories per resource, e.g.
`healthKeys`), UI state in Zustand (`src/stores/ui-store.ts`), forms via
react-hook-form + zod (from F4).

## F8 polish

- Error boundaries: `src/app/error.tsx` (segment, retry via `reset()`),
  `src/app/global-error.tsx` (layout-level fallback, inline styles), and a
  custom `src/app/not-found.tsx` — every async surface also has explicit
  loading/error+retry/empty states in its panel component.
- Toast consistency: all user-facing outcomes go through
  `src/lib/toast.ts` helpers (submitted/approved/rejected, drift
  accepted/enforced, prefill applied, uniform error surfacing).
- Responsive: mobile nav row under the header (sidebar is `lg`-only),
  horizontally scrollable tables/tabs, icon-only assistant button on small
  screens.
- `e2e/journey.spec.ts`: inventory → node → submit → approve → provisioned
  → drift enforce/accept end-to-end over one stateful API mock.
