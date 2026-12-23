# Bicycle race platform

A proof of concept for managing one-day bicycle race Editions, Team participation and publication of Team Results. The initial scope focuses on Organisers, Team Leads and public visitors. Multi-stage tours, individual classifications, live tracking and race simulation are deferred in favour of a complete one-day workflow.

## Run the app

The current Compose configuration starts PostgreSQL, applies migrations, loads fictional demonstration data and starts the FastAPI backend. The frontend currently runs separately with Node.js. The assignment's single-command startup for the entire application remains part of the final integration task.

From the repository root, with Docker and Docker Compose installed, run:

```sh
export MIGRATION_PASSWORD="$(openssl rand -hex 24)"
export RUNTIME_PASSWORD="$(openssl rand -hex 24)"
export SESSION_SIGNING_KEY="$(openssl rand -hex 32)"
export SESSION_ENCRYPTION_KEY="$(openssl rand -base64 32 | tr '+/' '-_')"
export SESSION_SECURE=false
docker compose up --build
```

These commands also require OpenSSL. Retain the generated secrets for subsequent starts. The API base URL is <http://localhost:8000/api/v1/>. The [API contract](docs/api.md) provides endpoint and request examples.

In a separate terminal, with Node.js and npm installed:

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. API requests are proxied to the backend on port 8000.

See [backend setup](backend/README.md) and [frontend setup](frontend/README.md) for further details.

## Demo credentials

All seeded accounts use the password `BicycleDemo2027!`.

| Email | Role | Profile |
|---|---|---|
| `jane@example.test` | Organiser | Sky Events |
| `john@example.test` | Team Lead | Blue Heron Cycling |
| `alex@example.test` | Team Lead | Cedar Wheel Club |

The seed includes private drafts, planned, confirmed, completed and cancelled Editions, as well as Teams, Riders and sample results. Schedules are relative to first initialization and persist across restarts.

## Short tour

1. **Public visitor** — Open the Editions calendar, browse published races by status, and select an Edition to see its schedule, route, participation requirements and available setup PDF.
2. **Organiser** — Sign in as Jane, open My Editions, and inspect the seeded drafts. Create a draft with a setup PDF, complete its configuration and publish it. Published setup is locked, and cancellation is available for eligible Editions.
3. **Team Lead** — Sign in as John or Alex to explore role-based navigation. Team and Rider management, registration, withdrawals and re-entry are implemented in the API. Their frontend screens are planned.
4. **Results** — The backend supports manual Team Result preparation, the shared results PDF and completion-gated public results. The Organiser results and public results interfaces are planned. The API contract documents the requests used to explore these workflows.

## Design and implementation

- [Product specification](PRODUCTS.md) — users, scope, business rules, domain model and user flows.
- [Architecture and technical design](ARCHITECTURE.md) — components, persistence, API, concurrency, trade-offs and future evolution.
- [API contract](docs/api.md) — REST endpoints and data contracts.
- [Frontend design](frontend/DESIGN.md) and [wireframes](frontend/WIREFRAMES.md) — UX and navigation.

| Directory | Responsibility |
|---|---|
| `frontend/` | TypeScript, Preact 11 with React compatibility, Signals, HeroUI v3 and Tailwind v4. |
| `backend/` | FastAPI vertical slices, controller-owned business rules and a function-only PostgreSQL persistence boundary. |
| `scenarios/` | Behave acceptance tests of the backend through HTTP. |

## Automated testing

The most important business rules are covered by twelve Behave feature suites, including role and ownership checks, registration deadlines, capacity, Rider scheduling, withdrawal, historical snapshots, PDF visibility and Edition completion. Database-function tests cover persistence and structural integrity. Frontend automated tests cover state, with manual browser checks used for UI behaviour. The project restricts automated frontend tests to `frontend/src/state/`, backend unit tests to `backend/tests/db_functions/`, and backend workflow tests to the standalone Behave project.

See the [full backend acceptance runner](backend/README.md#full-backend-acceptance) and [frontend validation commands](frontend/README.md#local-development).

## AI usage

I used WorkDock, my custom AI software development lifecycle (SDLC) platform, to organise the project and direct AI-assisted research, design, implementation and verification. The initial product specification and architectural decisions established the scope and constraints. WorkDock tracks grouped related work into phases, and tasks provided the units of work for AI execution and review in pull requests.

The BDD scenarios established the expected behaviour before backend implementation. Backend tasks implemented the HTTP contract against those scenarios, followed by integration fixtures and acceptance testing. Frontend tasks used the approved UI design and API contract to deliver the application incrementally. This sequence helped retain traceability between product decisions, expected behaviour and implementation.

One AI implementation issue was that earlier PostgreSQL functions contained domain rules. A dedicated correction task moved those rules into the feature controllers and retained the persistence boundary. My direct contributions recorded in WorkDock include defining the product requirements and directing the architecture review. Separate hand-written code changes are not documented in the project history.

The following are the WorkDock track and task titles. The final four frontend tasks were defined for subsequent work at the time of this README update.

### Default Track

- Define one-day bicycle race PoC scope, workflows and data model
- Research bicycle race PoC architecture and trade-offs
- Create API documentation from attached proposal
- Resolve architecture gaps and update PR #1 documentation
- Update take-home README with deliverables and WorkDock AI usage

### Implement PoC behaviour through BDD scenarios

- 01. BDD tests for Organiser and Team Lead account access
- BDD coverage for Team Lead teams, owned riders and rosters
- Add BDD coverage for private draft Edition creation and editing
- 04. BDD coverage for Organiser Edition publication
- BDD tests for Team registration, Rider selection and Edition capacity
- 06. Prevent conflicting participation for selected Rider records
- 07. Registration deadline, Edition confirmation and frozen entry BDD
- 08. Test Team withdrawal and validated re-entry
- BDD tests for supporting PDF access, size and lifecycle rules
- 10. BDD coverage for Organiser Team Result preparation
- BDD tests for explicit Edition completion and Team Results publication
- BDD tests for Edition cancellation, visibility and immutability

### Implement PoC backend

- Implement backend foundation, authentication and authorization
- 02. Implement Team, Rider and roster management
- 03. Implement private draft Editions and setup documents
- Implement Edition publication, automatic confirmation and cancellation
- 05. Implement Team registration, Rider selection, capacity and scheduling
- Implement Team withdrawal, re-entry and historical freezing
- 07. Implement Team Result preparation and validation
- 08. Implement shared results document management
- Implement Edition completion and public results
- 10. Complete backend integration and full BDD acceptance
- Move backend business rules into feature controllers

### Implement PoC frontend

- 01. Define and document PoC frontend UI/UX
- 02. Implement frontend foundation, routing and account access
- 03. Implement public Edition discovery and detail
- Implement Organiser Edition setup and lifecycle
- 05. Implement Team Lead Team, Rider and roster management
- 06. Implement Edition registration, Rider selection, withdrawal and re-entry
- 07. Implement Organiser results preparation, supporting PDF and completion
- 08. Implement public results and complete frontend/backend integration
