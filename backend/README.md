# Backend scaffold

FastAPI modular monolith, with PostgreSQL database functions as the persistence boundary. This package contains framework bootstrap only: no routes, database connections, domain rules or schema.

- `src/bicycle_backend/auth/`: future HTTP authentication/session boundary.
- `editions/`, `participation/`, `results/`, `attachments/`: future cohesive routers, DTOs and services.
- `database/`: future allowlisted parameterised function gateway; no table queries or ORM.
- `db/migrations/`: versioned schema and SQL/PLpgSQL function definitions, including privilege changes.
- `tests/db_functions/`: the only backend unit test location; exercise actual PostgreSQL functions against an isolated database.

In a Python development environment: `python -m pip install -e '.[test]'`, then `uvicorn bicycle_backend.main:app`. The bootstrap exposes no endpoints. No database functions or test cases exist, so pytest has nothing to execute yet. Do not add router/service unit tests or a separate API integration suite; backend behavior belongs in ../scenarios.

Auth/password, file-upload and migration dependencies will be selected in their implementation tasks. No host setup is part of the eventual user workflow: future Docker Compose packaging must run everything automatically.
