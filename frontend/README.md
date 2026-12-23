# Frontend

TypeScript + Preact 11 + Signals, HeroUI v3 and Tailwind CSS v4. Read AGENTS.md and DESIGN.md before changes. The Vite configuration supplies React compatibility aliases, including the adapter for HeroUI collection portals and keyboard events.

- `src/config/`: declarative settings.
- `src/state/`: domain state/actions and backend integration; the only allowed automated test location.
- `src/features/`: use-case UI and local Signals state.
- `src/pages/`: routing composition and route access.
- `src/components/`: shared stateless presentation primitives.

The SPA provides account registration, sign-in, session restoration, sign-out, and public and role-specific route foundations. Edition, Team, Rider and entry screens are reserved for subsequent feature work.

## Local development

Start the backend as described in [backend/README.md](../backend/README.md), using port 8000. Then, from `frontend/`:

```sh
npm ci
npm run dev
```

Open the URL printed by Vite. Requests to `/api/v1` use the same-origin development proxy to the backend. For a deployed frontend, serve the SPA with history fallback and proxy the same API path to FastAPI. The browser manages the HttpOnly session cookie.

Run the local formatting, lint, TypeScript, state test and build gates:

```sh
npm run prettier:check
npm run lint:check
npm run typecheck
npm test
npm run build
```

Vitest discovers only `src/state/**/*.test.ts`. Use manual browser checks with the live backend for account journeys and HeroUI compatibility.
