# Database function unit tests

Run `pytest backend/tests/db_functions` from the repository root with
`DATABASE_URL` pointing to an isolated, migrated PostgreSQL database using the
runtime role. Tests invoke the actual PostgreSQL functions and roll back their
changes. Assertions cover persistence contracts and structural integrity. HTTP behavior is verified by the existing Behave scenarios.
