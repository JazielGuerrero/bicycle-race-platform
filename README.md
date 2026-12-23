# Bicycle race platform

One-day race PoC with backend account access and protected profile creation.

| Directory | Responsibility |
|---|---|
| `frontend/` | TypeScript, Preact 11, Signals, HeroUI v3 and Tailwind v4. |
| `backend/` | FastAPI and a function-only PostgreSQL persistence boundary. |
| `scenarios/` | Behave acceptance tests of the backend through HTTP. |

Read [ARCHITECTURE.md](ARCHITECTURE.md) for approved lifecycle, ownership, publication, storage and concurrency decisions. Frontend conventions are in [frontend/AGENTS.md](frontend/AGENTS.md) and [frontend/DESIGN.md](frontend/DESIGN.md).

## Current implementation

The backend provides account registration, session management and protected Organiser, Team and Rider profile creation and collections. See [backend setup and tests](backend/README.md) for Compose, migrations, isolated testing and the authentication reference slice. The frontend remains an empty mount point; Edition lifecycle, participation, results and documents are subsequent implementation work.

## Testing policy

- Frontend automated test cases are allowed only for `frontend/src/state/`.
- Backend unit test cases are allowed only for PostgreSQL database functions, under `backend/tests/db_functions/`.
- Backend API and workflow behavior is tested through Behave in `scenarios/`, not Python router/service unit tests or a separate API test suite.
- No component, page or feature test cases. Manual browser checks may verify Preact/HeroUI compatibility.

Project-local setup and validation commands are documented in each directory. The eventual Docker workflow must provide the same tools inside containers, without host installations beyond Docker.
