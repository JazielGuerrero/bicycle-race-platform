# Bicycle race platform

Architecture and project scaffold for the one-day race PoC. Product implementation is deferred to subsequent tasks.

| Directory | Responsibility |
|---|---|
| `frontend/` | TypeScript, Preact 11, Signals, HeroUI v3 and Tailwind v4. |
| `backend/` | FastAPI and a function-only PostgreSQL persistence boundary. |
| `scenarios/` | Behave acceptance tests of the backend through HTTP. |

Read [ARCHITECTURE.md](ARCHITECTURE.md) for approved lifecycle, ownership, publication, storage and concurrency decisions. Frontend conventions are in [frontend/AGENTS.md](frontend/AGENTS.md) and [frontend/DESIGN.md](frontend/DESIGN.md).

## Scope of this scaffold

The frontend has an empty mount point and build configuration. The backend has a FastAPI application with no routes. Domain directories, database migration/function locations and Behave feature/step directories are reserved for future work. No product behavior, seed accounts, schema, database functions or test cases exist yet.

Docker Compose packaging, migrations, seed data and demo accounts remain implementation handoff items in the architecture; this structure-only task does not create infrastructure or claim single-command execution is ready.

## Testing policy

- Frontend automated test cases are allowed only for `frontend/src/state/`.
- Backend unit test cases are allowed only for PostgreSQL database functions, under `backend/tests/db_functions/`.
- Backend API and workflow behavior is tested through Behave in `scenarios/`, not Python router/service unit tests or a separate API test suite.
- No component, page or feature test cases. Manual browser checks may verify Preact/HeroUI compatibility.
- No tests are present yet. An empty runner is not evidence that behavior passes.

Project-local setup and validation commands are documented in each directory. The eventual Docker workflow must provide the same tools inside containers, without host installations beyond Docker.
