# Frontend scaffold

TypeScript + Preact 11 + Signals, HeroUI v3 and Tailwind CSS v4. Read AGENTS.md and DESIGN.md before changes. React compatibility aliases are supplied by the Preact Vite preset; TypeScript resolves the corresponding compatibility entry points.

- `src/config/`: declarative settings.
- `src/state/`: domain state/actions and backend integration; the only allowed automated test location.
- `src/features/`: use-case UI and local Signals state.
- `src/pages/`: routing composition.
- `src/components/`: shared stateless presentation primitives.

No product modules or UI are implemented. main.ts imports styles only; index.html reserves the mount point. Future state modules must have their own directory with index.ts and state.ts and the public immutable interface required by AGENTS.md.

With Node/npm available in a development environment: `npm ci`, `npm run typecheck`, `npm run build`. `npm test` discovers only src/state/**/*.test.ts; there are currently no tests, so it intentionally does not report a passing empty suite. Formatting, lint and other AGENTS.md gates must be configured when implementation begins.

Before building features, manually verify HeroUI forms, selection, overlays, focus and keyboard behavior through Preact compatibility. The scaffold build does not establish component interoperability.
