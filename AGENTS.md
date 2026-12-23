# Repository instructions

Preserve the structure-only scope until a task explicitly requests product implementation. Follow ARCHITECTURE.md and the latest approved product decisions.

The repository has three projects: scenarios, frontend and backend. Frontend-specific instructions are in frontend/AGENTS.md and frontend/DESIGN.md.

## Testing boundaries

Frontend test cases may cover only src/state. Backend unit tests may cover only PostgreSQL database functions. Behave scenarios test backend behavior through its HTTP interface; do not add router/service unit tests, FastAPI TestClient suites, component tests or frontend page/feature tests.

## Persistence

All application database queries are PostgreSQL functions. Python may invoke allowlisted functions using bound parameters and driver transaction control; do not introduce table queries or an ORM. Schema/function DDL belongs in versioned migrations. PostgreSQL functions perform parameterized persistence only. Feature controllers own all domain rules, authorization, validation and API mapping. Controllers orchestrate check/read/decision/write operations using a single transaction through feature-local ports and acquire transaction-scoped locks before reading facts or the decision clock. Database-function unit tests verify persistence and structural integrity. Domain behavior is covered by Behave over HTTP.

Do not implement product behavior in scaffolding tasks. Do not claim empty test suites validate behavior.
