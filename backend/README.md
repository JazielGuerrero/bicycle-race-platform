# Backend scaffold

FastAPI modular monolith using vertical slice architecture, with PostgreSQL database functions as the persistence boundary. This package contains framework bootstrap only: no routes, database connections, domain rules or schema.

- `src/bicycle_backend/features/`: isolated slices for auth, editions, participation, results and attachments. Each slice owns its `controller.py` and may define `types.py`, `ports.py` and `infrastructure/` as needed.
- `src/bicycle_backend/shared/`: cross-feature contracts, domain events, common primitives and the future `database/` function gateway.
- `src/bicycle_backend/main.py`: composition root for routers, adapter dependencies and event subscriptions.
- `db/migrations/`: versioned schema and SQL/PLpgSQL function definitions, including privilege changes.
- `tests/db_functions/`: the only backend unit test location; exercise actual PostgreSQL functions against an isolated database.

Features must never reference other features. Communicate through shared domain events, ordinarily dispatched fire-and-forget after commit. Use local types and interfaces even when they duplicate another feature's types. Database calls reside in feature infrastructure and use the shared parameterised function gateway. Required business invariants are enforced transactionally in PostgreSQL functions. See [ARCHITECTURE.md](../ARCHITECTURE.md) for the full backend design.

In a Python development environment: `python -m pip install -e '.[test]'`, then `uvicorn bicycle_backend.main:app`. The bootstrap exposes no endpoints. No database functions or test cases exist, so pytest has nothing to execute yet. Do not add router/service unit tests or a separate API integration suite; backend behavior belongs in ../scenarios.

Auth/password, file-upload and migration dependencies will be selected in their implementation tasks. No host setup is part of the eventual user workflow: future Docker Compose packaging must run everything automatically.
