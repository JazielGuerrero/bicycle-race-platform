# Bicycle race platform

One-day bicycle race platform PoC.

| Directory | Responsibility |
|---|---|
| `frontend/` | TypeScript, Preact 11, Signals, HeroUI v3 and Tailwind v4. |
| `backend/` | FastAPI and a function-only PostgreSQL persistence boundary. |
| `scenarios/` | Behave acceptance tests of the backend through HTTP. |

Read [ARCHITECTURE.md](ARCHITECTURE.md) for approved lifecycle, ownership, publication, storage and concurrency decisions. Frontend conventions are in [frontend/AGENTS.md](frontend/AGENTS.md) and [frontend/DESIGN.md](frontend/DESIGN.md).

## Current implementation

The backend provides account and session management, Organiser and Team Lead profiles, Edition lifecycle, Team participation, supporting PDFs and public results. See [backend setup and tests](backend/README.md) for Compose startup, migrations, demonstration credentials and the full HTTP acceptance runner. The frontend provides the SPA shell and account access. See [frontend setup](frontend/README.md).

## Testing policy

- Frontend automated test cases are allowed only for `frontend/src/state/`.
- Backend unit test cases are allowed only for PostgreSQL database functions, under `backend/tests/db_functions/`.
- Backend API and workflow behavior is tested through Behave in `scenarios/`, not Python router/service unit tests or a separate API test suite.
- No component, page or feature test cases. Manual browser checks may verify Preact/HeroUI compatibility.

Project-local setup and validation commands are documented in each directory. The eventual Docker workflow must provide the same tools inside containers, without host installations beyond Docker.
