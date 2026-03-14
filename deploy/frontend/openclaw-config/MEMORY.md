# Memory

Long-term curated knowledge about the coiotifyfrontend codebase and conventions.

## Codebase Conventions
- Path aliases: always use `@/` — never relative `../../` imports
- All UI primitives come from `src/components/ui/` (shadcn/ui) — check there before creating new components
- API calls go through `src/services/api.ts` — `authService.ts`, `companyService.ts` are built on top of it
- WebSocket connection managed by `src/services/websocketService.ts`
- Global state: Redux (`src/store/`) — slices: `authSlice`, `mapSlice`, `uiSlice`
- Server state: TanStack Query — not useEffect

## Known Gaps (as of initial setup)
- No test framework configured — Vitest should be added
- TypeScript strictness is relaxed (`noImplicitAny: false`) — avoid making it worse
- No CI pipeline — GitHub Actions should be set up
