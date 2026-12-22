# Bicycle race platform PoC — architecture design

Review draft, revised 22 December 2026. Incorporates the current product-definition task (01a29e8c-a384-702d-bf67-f2b6f8f35ee9) and subsequent schedule, duration and draft-completeness decisions. These supersede conflicting rules in the original snapshot. Your chosen Preact/Signals/HeroUI and FastAPI/PostgreSQL stack supersedes the original framework constraint. Real-time events and production topology are excluded. This document is a design handoff. The repository contains only project scaffolding; product behavior and infrastructure remain deferred.

## 1. Components and project architecture

```mermaid
flowchart LR
    B[Preact + Signals + HeroUI] -->|JSON and multipart| W[Web: static SPA + same-origin API proxy]
    W --> A[FastAPI: REST API, JWT cookies, uploads, downloads]
    A -->|Parameterised function calls| D[(PostgreSQL: domain functions and data)]
    A --> F[(Private file volume)]
    I[One-shot migration and seed initialiser] --> D
    I --> F
```

The frontend is a single-page application (SPA) served as static assets. It calls a RESTful FastAPI backend through the same-origin API proxy. Use a modular monolith for the backend. The web container exposes one localhost port. FastAPI validates HTTP inputs and sealed JWT session cookies and manages file I/O; PostgreSQL functions enforce ownership, business rules, reads and mutations. Only the API accesses private attachment bytes. Database and files use named volumes. No scheduler, worker, broker, external account or paid API is required.

**Frontend:** follow attached AGENTS.md and DESIGN.md: `src/config`, `state/<domain>`, `features`, `pages`, `components`. State modules expose one immutable UPPER_CASE object with readonly signals/actions. `_backend.ts` functions call `doRequest`, preserve DTOs and leave transformation to state actions. Expected failures use Result values; log errors without sensitive payloads. Features/pages own form, loading and modal state using Signals; pages compose features, shared components remain stateless, and feature-private components stay local. Follow the attachment's arrow functions, named exports, naming, action ordering and dependency review. Backend rules remain authoritative; frontend checks provide feedback.

Use Preact 11, Signals and React compatibility aliases consistently in Vite, TypeScript and tests. No application useState/useReducer; useEffect handles lifecycle work. Use HeroUI v3 component entry points directly, Typography/Label and default semantic colors. Import Tailwind v4 before `@heroui/styles`; system preference sets data-theme. Follow the attached DESIGN.md's layout/theme rules without adding control wrappers. [Preact Signals](https://preactjs.com/guide/v11/signals/), [React aliases](https://preactjs.com/guide/v11/getting-started/) and [HeroUI setup](https://heroui.com/en/docs/react/getting-started/quick-start). HeroUI officially targets React 19+, so Preact compatibility must be verified with browser checks of forms, Select, Modal, focus and keyboard navigation; it is not a proven support guarantee.

**Backend:** cohesive `auth`, `editions`, `participation`, `results`, `attachments` modules group routers, schemas and services. A small Psycopg gateway invokes an allowlist of named PostgreSQL functions. Versioned SQL migrations own schema, constraints and function definitions. All application data queries, including account and ownership lookups, are database functions; Python contains parameterised function calls and driver transaction control, not table queries or ORM-generated SQL. Migration DDL is separate. [Psycopg parameter binding](https://www.psycopg.org/psycopg3/docs/basic/params.html).

| Decision | Alternatives and trade-offs |
|---|---|
| FastAPI, as requested | Typed validation/OpenAPI fit the API boundary. Django bundles more auth/admin/migrations; Flask requires more assembly. FastAPI needs explicit session and migration integration. [Features](https://fastapi.tiangolo.com/features/). |
| PostgreSQL and database functions | Relational constraints and atomic commands fit these rules. Functions increase PostgreSQL coupling and SQL migration/debugging work. SQLite simplifies startup but permits one writer at a time; an ORM would contradict the requested query boundary. [SQLite guidance](https://www.sqlite.org/whentouse.html). |
| Monolith and private filesystem | Small local setup; microservices/object-storage service add operations. Files need coordinated DB/file backup and eventual shared storage for multiple hosts. |
| Derived confirmation and transactional snapshots | No deadline job can be missed on restart. Periodic status/snapshot jobs would require catch-up and introduce timing races. |

## 2. Persistence and historical records

| Entity | Proposed mapping and invariants |
|---|---|
| User | Name, unique email identity, password hash, exactly one role. Authentication uses a JWT session in a sealed HttpOnly cookie, validated by the API. |
| Organiser | Name; distinct responsible identity. Edition stores responsible_organiser_id and owner_user_id. Only its owning Organiser user controls the Edition; no delegation workflow. |
| Edition | Name, edition/year, one_day, owner/Organiser, scheduled start/end and time zone, four limits, lifecycle markers, published_at, final_state/final_at, setup attachment. Draft fields other than name/setup PDF may be incomplete. |
| Race | edition_id PK/FK, name if supplied, route text. Create with Edition atomically; no independent creation/deletion through API functions, ensuring exactly one. Schedule is projected from Edition. |
| Team / Rider / RosterMembership | Team and Rider each belong to one Team Lead. Unique Team–Rider association; both must have the same owner. Rider may be in several Teams under that owner. No cross-lead sharing or matching of identical names. |
| EditionTeamEntry / EntrySelection | Unique(edition,team); representative/lead association; participating/withdraw/disqualified; selection rows unique(entry,rider); copied Team/Rider names and source IDs. Re-entry updates this entry. |
| TeamResult | Unique(race,entry); outcome finished/did_not_finish. Finished requires positive integer position and positive whole-second duration. DNF requires both absent. Race and entry must refer to the same Edition. |
| Attachment | Generated private key, filename, byte count, media metadata, owner, readiness. Exactly one setup PDF per Edition and at most one current shared results PDF per Race. All results resolve the shared document through Race. |

Persist the scheduled start and end only on Edition, with a separate IANA time-zone identifier. The registration deadline is 00:00 UTC on the date obtained by subtracting 14 calendar days from the scheduled start’s local calendar date. It is not calculated by subtracting 336 hours from the scheduled start. Use timestamptz for instants, retain the named zone separately, reject nonexistent local times and require explicit disambiguation for ambiguous input. The scheduled end must be strictly after the scheduled start and both must have the same local calendar date. [PostgreSQL timestamp behavior](https://www.postgresql.org/docs/18/datatype-datetime.html).

Represent durations using arbitrary-precision PostgreSQL numeric with explicit checks `value > 0` and `value = trunc(value)`, not a scale-zero coercion that rounds fractions. API `duration_seconds` is a decimal digit string, e.g. `"16338"` displays `04:32:18`; this avoids JavaScript number limits. Reject decimal/fractional input. No product upper bound or 24-hour duration cap is added. Infrastructure payload limits remain technical limits, not sporting validation. Position permits gaps/ties; never validate its order against duration.

**Freeze without a scheduler:** store Edition-specific copies when an entry/selection is made. Every permitted shared Team/Rider profile update refreshes copies only for nonfinal entries whose registration deadline is still in the future, in the same transaction. At and after the registration deadline, copies are never refreshed; selection writes are also denied. Thus the copies already contain the latest permitted predeadline values at the registration deadline, even if services are stopped then. Preserve source IDs but render historical names from copies. Cancellation freezes immediately. Profile/roster changes cannot cascade-delete locked selections. Shared Organiser changes likewise must not rewrite published Edition setup: retain its displayed identity within setup.

## 3. State, deadlines and concurrency

```mermaid
stateDiagram-v2
    draft --> planned: Owner publishes complete setup; at least seven full days before registration closes
    planned --> confirmed: Registration deadline reached
    confirmed --> completed: Owner action after scheduled start; all prerequisites
    draft --> cancelled: Owner cancels
    planned --> cancelled: Owner cancels
    confirmed --> cancelled: Owner cancels
```

Store publication/final-state markers; derive planned versus confirmed from server time and the registration deadline. Drafts are owner-only. A cancelled draft stays private because published_at is absent; a previously published cancelled Edition stays public. No confirmed-to-planned transition, rescheduling or registration reopening exists.

| Action | Rule |
|---|---|
| Create/save draft | Name and exactly one setup PDF required at creation; no publication deadline restriction. Remaining setup may be incomplete. |
| Publish | Owner; complete name/year, responsible identity, schedule/time zone, route text, all limits and setup PDF; at least seven full elapsed days remain before the registration deadline. Exactly seven days is allowed. |
| Edit setup/document | Owner and draft only. Publication locks schedule, limits, route and setup PDF permanently. |
| Register/re-enter/select | Published, nonfinal, strictly before the registration deadline; ownership, roster, limits, capacity and conflict checks pass. Re-entry only from withdraw. |
| Withdraw | Participating, nonfinal, strictly before the scheduled start. At or before the registration deadline, store `withdraw`; after the registration deadline, store `disqualified`. Release active capacity. |
| Results/results PDF | Owning Organiser, published, nonfinal, strictly after the scheduled start. |
| Complete | Owner, nonfinal, strictly after the scheduled start, every participating entry has a valid finished/DNF result and ready shared PDF. Reaching the scheduled end or minimum Team count is not a prerequisite. |
| Cancel | Owner, any nonfinal state. All final-state modifications/reopening denied. |

For correctness with minimal PoC machinery, serialize participation-sensitive mutations using one transaction-scoped PostgreSQL advisory lock, then lock affected Edition/profile rows in stable ID order. This includes registration, selection, withdrawal, cancellation, completion and profile/roster updates. The coarse lock is deliberately simple but limits concurrent writes across Editions; later replace it with consistently ordered per-Rider/Edition locks. Public reads remain concurrent. Read database clock_timestamp once after locks for the decision, never client/request-arrival or transaction-start time. [PostgreSQL locks](https://www.postgresql.org/docs/18/explicit-locking.html), [time functions](https://www.postgresql.org/docs/18/functions-datetime.html).

Under READ COMMITTED, count participating entries after acquiring locks and insert/re-enter atomically. Withdrawn/disqualified entries release capacity. For every selected Rider, reject another participating selection in this Edition or another noncancelled Edition whose schedule overlaps this Edition: the other Edition starts at or before this Edition ends and ends at or after this Edition starts. Touching schedule boundaries count as overlap. Ignore withdrawn/disqualified entries; never compare different Rider IDs by personal data. The shared mutation lock closes cross-Edition check/insert races. Published schedules cannot create new conflicts; compute current conflict alerts on owner reads if needed so resolved alerts disappear without a job or email.

Completion rechecks results/document under the same lock and commits final_state=completed. Public result rows and document metadata use this one committed publication gate; a combined response reads both in one snapshot. No separate published flags or file movement at completion. Requests straddling completion may see different committed states, but cannot expose drafts.

Command functions check actor role/ownership, lifecycle and deadlines. Actor comes from the authenticated API session, never request input. Give runtime DB credentials EXECUTE only on allowlisted functions, not table writes; SECURITY DEFINER functions use a non-login owner, fixed trusted search_path, qualified objects and revoked PUBLIC execution. Migration credentials are separate. Privileged DB operators remain outside application immutability guarantees. [Function security](https://www.postgresql.org/docs/18/sql-createfunction.html).

Psycopg owns commit/rollback. Stable-resource PUT replaces selections/results. For create/publish/withdraw/complete/cancel, an Idempotency-Key receipt stored with the mutation makes retries return the original outcome; different payload reuse returns 409. It must not recalculate an earlier withdrawal after the registration deadline. [Transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html).

## 4. API and end-to-end workflow

[docs/api.md](docs/api.md) defines the REST contract, including request and response examples, status codes, access rules and errors. Paths use `/api/v1`; database functions return typed data/domain failures, mapped by FastAPI to documented DTOs and HTTP errors.

| Audience | Principal operations |
|---|---|
| Account | `POST /users` registers an account; `POST /sessions` sets the sealed JWT cookie; `GET /sessions/current` reads the authenticated user/CSRF token; `DELETE /sessions/current` clears the cookie. |
| Organiser owner | `POST /organisers` creates a responsible identity. `POST /editions` creates a private draft with its setup PDF and Race. `PATCH /editions/{edition_id}` edits draft setup or requests publication, cancellation or completion through status changes. `PUT /editions/{edition_id}/setup-document` replaces the draft PDF. |
| Team Lead owner | `POST /teams` and `POST /riders` create profiles; `PATCH /teams/{team_id}` and `PATCH /riders/{rider_id}` update them. `PUT /teams/{team_id}/roster-memberships/{rider_id}` associates an owned Rider with an owned Team. Owner reads expose profiles, rosters and entries. |
| Team Lead owner | `POST /editions/{edition_id}/entries` registers a Team with `team_id` and `selected_rider_ids`. `PUT /entries/{entry_id}/selection` replaces `selected_rider_ids`. `PATCH /entries/{entry_id}` withdraws or re-enters the same entry. |
| Organiser owner | `GET /editions/{edition_id}/entries` reads participation. `PUT /races/{race_id}/results/{entry_id}` prepares a result; result GETs expose preparation and missing completion prerequisites. `PUT /races/{race_id}/results-document` manages the shared PDF. |
| Public | `GET /editions` and `GET /editions/{edition_id}` expose published Editions; `GET /editions/{edition_id}/setup-document` downloads the published setup PDF. Result GETs and `GET /races/{race_id}/results-document` become public at completion. |

Errors use `application/problem+json` with `type`, `title`, `status`, `code` and `instance`, plus permitted field/conflict details. Use 401 for missing/invalid/expired authentication, 403 for role/ownership/CSRF failures, 404 for inaccessible private reads, 422 for invalid fields and 409 for lifecycle/deadline/capacity/conflict failures. The API specification defines the complete code table. Public DTOs omit credentials/private profile information. FastAPI OpenAPI and TypeScript contracts stay aligned.

## 5. Authentication and attachment boundary

Authentication uses email/password credentials and JWT sessions delivered by the REST API in sealed HttpOnly cookies. Use pwdlib Argon2 as documented by [FastAPI](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/); never implement password hashing primitives. On successful `POST /sessions`, generate a JWT and set the sealed cookie through `Set-Cookie`; return the user summary and CSRF token in JSON. The SPA cannot read the HttpOnly cookie, and the JWT is not returned in the response body. Validate the sealed JWT cookie and its expiry on each authenticated request, and derive the actor from the validated session. Missing, invalid or expired authentication returns `401 AUTHENTICATION_REQUIRED`; invalid credentials return a generic `401 INVALID_CREDENTIALS`. Bound sign-in attempts. `DELETE /sessions/current` expires the cookie and returns `204 No Content`.

The cookie uses `HttpOnly` and `SameSite=Lax`. CSRF protection and Origin checks apply to unsafe requests, including authentication routes. The SPA obtains its authenticated user and CSRF token through `GET /sessions/current`. The same-origin proxy supports browser cookie delivery; local HTTP uses explicit localhost settings, with Secure cookies on HTTPS. No tokens are stored in localStorage. [OWASP sessions](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [CSRF](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). Authentication enforces ownership despite immediate account/entry acceptance.

Both documents are PDF only, maximum 10,485,760 bytes each. Enforce byte limits while streaming, check basic PDF format rather than trusting filename/MIME, and do not verify sporting content/authenticity. [FastAPI UploadFile](https://fastapi.tiangolo.com/tutorial/request-files/). Use generated storage keys outside web root; durably finish bytes before committing ready metadata. Creation associates the required setup PDF atomically with the draft. Replacement writes new bytes then swaps association under lock; keep old bytes until commit. Interrupted writes may leave unreferenced files; safe startup maintenance removes only sufficiently old unreferenced objects.

No public /media mount, bypass preview endpoint or prepublication signed URL. Every download checks Edition visibility and document purpose: setup is owner-only until publication; results are owner-only until completion, then the entire shared PDF is public. Private cancellation retains privacy. Return attachment disposition, safe filenames, nosniff and no-store for private responses. Completion verifies the referenced ready file is available. Database/file backup must stay coherent; file loss is an operational error, not a document-certification workflow.

## 6. Packaging, tests and handoff

Proposed Compose services: db, one-shot init, api, web. Build frontend/Python dependencies inside Docker with pinned versions/lockfiles. Database health precedes migrations and idempotent seed; successful initialisation precedes API/web readiness. Include automatic local configuration/internal credentials; no .env edits or host tooling beyond Docker with Compose. [Compose startup conditions](https://docs.docker.com/compose/how-tos/startup-order/). Runtime retry handles database restarts; volumes preserve data/files. First build needs network access for dependencies, not runtime external accounts.

Seed meaningful fictional data: Jane Doe/Sky Events, John Doe/Blue Heron Cycling, Alex Doe/Cedar Wheel Club and named Riders. Include private draft, planned registration-ready, confirmed post-start preparation, completed finished/DNF results with matching PDF, and public/private cancellation examples. Anchor relative schedules once at first seed; repeat startup never reschedules or overwrites user work. Document usable email/password demo accounts and browser address in README/login help. Exact credentials are implementation fixtures, not new product inputs.

| Critical rule → design | Required verification |
|---|---|
| Private draft/publication → published_at and owner projections | Draft and cancelled-draft discovery/download denied; published cancellation stays public; creation needs only name/PDF; incomplete publication denied. |
| Publication lead time/setup immutability → command guards | Publication exactly seven full days before the registration deadline is allowed, later publication is denied; every setup field/PDF replacement denied after publication, including limits and schedule. |
| Schedule/confirmation/freeze → shared schedule, registration deadline and copies | Scheduled end at or before scheduled start rejected; different local date rejected; time-zone/DST examples; status/selection lock at the registration deadline; profile edits before, at and after that deadline; restart across the deadline. |
| Capacity/re-entry → locked active count and unique entry | Parallel last-slot requests yield one acceptance; withdrawal releases place; re-entry may fail if filled; same entry reused; Rider-count limits. |
| Rider ownership/overlap → ID-based checks under mutation lock | Cross-lead access denied; identical names distinct; same Edition/touching intervals rejected; withdrawn/disqualified/cancelled ignored; parallel cross-Edition registration cannot both pass. |
| Withdrawal → exact boundary rules | Withdrawal exactly at the registration deadline stores `withdraw`; just after it stores `disqualified`; withdrawal just before the scheduled start is allowed and exactly at the start is denied; replay preserves original outcome. |
| Team results/completion → outcome constraints and one gate | Zero/fractional duration rejected; large whole seconds round-trip; positive positions/gaps/ties allowed; DNF fields absent; results and completion exactly at the scheduled start denied, just after the start eligible even before the scheduled end; missing result/PDF blocks. |
| Files/publication/final states → gateway and command guards | PDF/size boundary; guessed IDs/ranges cannot expose drafts; atomic rows/document publication and rollback; all final-state writes denied; historical names unchanged. |
| One-command durability → startup gates/seed markers | Clean-volume docker compose up, demo credentials, repeated startup, DB/API restart, interrupted upload/init; no missing referenced seed files or overwritten user changes. |

Use backend unit tests only for PostgreSQL database functions, under backend/tests/db_functions, with real concurrent connections where needed. All backend HTTP/workflow behavior is tested through the separate Behave project in scenarios/, using HTTP steps and controlled isolated fixtures; do not add FastAPI TestClient suites or router/service unit tests. Do not expose runtime clock overrides. Frontend test cases are allowed only in src/state; component, page and feature tests are prohibited. Run its local formatting/lint/type/test/build gates when code exists, plus manual compatibility and full-flow browser checks. No runtime tests or clean-machine execution have occurred in this research task.

Implementation sequence: (1) pin/review dependencies and verify HeroUI/Preact compatibility; (2) local project and Compose packaging; (3) migrations/functions and concurrency tests; (4) sessions/private files; (5) draft/publication and participation; (6) result preparation/completion/public viewing; (7) coherent fixtures, README and clean-machine walkthrough. Scope for complete flows within the two-day context, not extra features.

## 7. Future scope and decision status

No real-time-event architecture is proposed. Navigation/action refresh is sufficient. Future public-viewer growth can use pagination, indexes and caching of immutable completed projections without caching private data. Later multi-stage development can replace Race's one-to-one Edition constraint with ordered Races; individual results/classification rules need separate domain records and explicitly defined rules. Approval processes require separate actors/statuses and evidence. These are design directions only; production deployment, tracking and notifications remain deferred.

All product clarification questions raised in this review are now resolved. No delegation/ownership transfer, cross-lead Rider sharing or published setup correction workflow is introduced. Database function signatures, migration tooling, exact package versions and local fixture credentials are implementation details for handoff, subject to the attached dependency-review policy.

AI usage: AI assisted PDF extraction, official-document research, architecture drafting and requirements review. Checks covered source precedence, identical attachment copies, latest product decisions, boundaries, visibility, history and concurrent writes. Documentation links support technical mechanisms; the proposed design is engineering judgment. Compatibility, execution/performance and tests remain unverified until implementation. This is compact Markdown documentation; printed pagination is not verified.

## 8. Repository scaffold and testing boundaries

The repository has three top-level project directories: `scenarios/`, `frontend/`, and `backend/`. Root documents describe their contracts. `scenarios/` is a standalone Behave project with `features/`, `features/steps/` and behave.ini; future hooks belong in features/environment.py. Backend acceptance tests exercise HTTP behavior. Frontend automated tests cover only state. Backend unit tests cover only PostgreSQL database functions. No product scenarios or test cases are implemented by this scaffold. [Behave project layout](https://behave.readthedocs.io/en/stable/gherkin/).

The frontend includes Vite/TypeScript/Tailwind configuration and an empty browser mount point. The backend includes an endpoint-free FastAPI bootstrap and reserved domain/database directories. Runtime dependencies declared by the scaffold are justified by the selected stack; Vite builds the frontend, Vitest runs state tests, Psycopg invokes database functions, Uvicorn runs FastAPI, Behave/httpx drive backend BDD, and pytest is reserved for database-function unit tests. The frontend lockfile records resolved versions; type checking and the empty-shell build passed. FastAPI bootstrap import and Behave discovery were checked. These do not validate product behavior or HeroUI/Preact component interoperability. Compose, schemas, functions, fixtures, auth and product flows remain subsequent work.
