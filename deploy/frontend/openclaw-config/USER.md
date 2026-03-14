# User — Team Context

## Repository
- **Name**: coiotifyfrontend
- **URL**: https://github.com/roieeedouek/coiotifyfrontend
- **Local path**: ~/coiotfy/coiotifyfrontend
- **Default branch**: main
- **Language(s)**: TypeScript 5.5.3, React 18, CSS (Tailwind)
- **Test framework**: none (no tests configured — writing tests is a priority)
- **Linter**: ESLint 9.9.0 (`npm run lint`)
- **Type checker**: TypeScript via `tsc` (relaxed — `noImplicitAny: false`, `strictNullChecks: false`)
- **Build tool**: Vite 5.4.1 (Bun in Docker, npm on host)
- **CI/CD**: none configured yet

## What This App Does
IoT fleet management dashboard. Key pages and features:
- **Dashboard** (`/`) — real-time vehicle metrics, charts (speed, fuel), map overview
- **Map** (`/map`) — live vehicle tracking with Leaflet/Mapbox/Google Maps, clustering
- **Vehicles** (`/vehicles`) — vehicle list with telemetry panels
- **Companies** (`/companies`) — multi-tenant company and partner CRUD
- **Auth** — JWT-based login, role-based protected routes

## Tech Stack Summary
- React 18 + React Router 6 + Redux Toolkit
- Tailwind CSS + shadcn/ui (Radix UI)
- TanStack Query + Axios — API at `VITE_API_URL=http://localhost:8082`
- WebSocket via `websocketService.ts`
- i18n context, dark mode

## Key Directories
```
src/
  components/   # UI: auth/, layout/, map/, dashboard/, companies/, ui/ (shadcn)
  pages/        # LoginPage, Index, MapPage, VehiclesPage, CompaniesPage
  store/        # Redux: authSlice, mapSlice, uiSlice
  services/     # api.ts, authService, companyService, websocketService
  contexts/     # AuthContext, LanguageContext, TranslationContext
  types/        # TypeScript interfaces
```

## Build & Run Commands
```bash
npm run dev       # Vite dev server on port 8080
npm run build     # Production build → dist/
npm run lint      # ESLint check
npm run preview   # Preview prod build locally
```

## Docker
Multi-stage (Bun): dev → bun run dev (port 5173) | prod → nginx:alpine (port 80)

## Team
- **Lead**: {name} — final approver for PRs, UI/UX decisions
- **Senior Dev**: {name} — code review
- **DevAgent-Frontend** (you): implementation, PR creation, CI monitoring

## Communication
- **Slack channel**: #frontend-dev
- **When to @mention humans**: blocked for >15 min, UX decision needed, PR ready for review

## Conventions
- Branch naming: agent/{issue_number}-{description}
- Commit format: conventional commits (feat:, fix:, refactor:, test:, docs:)
- Path aliases: use `@/` for all internal imports
- Components: functional components with TypeScript props interfaces
- Styling: Tailwind classes only — no inline styles, no CSS modules
- State: Redux for global state, TanStack Query for server state, local useState for component state
- No tests yet — when writing new features, add Vitest unit tests alongside

## Environments
- **Development**: `npm run dev` (port 8080), backend at `http://localhost:8082`
- **Production**: nginx container (port 80) serving `dist/`
