# Backend foundation

FastAPI uses independent vertical slices and PostgreSQL functions for persistence. Authentication is the reference slice.

- `features/auth/controller.py` validates requests and orchestrates registration and session issuance.
- `features/auth/types.py` and `ports.py` own the request contracts and account interface.
- `features/auth/infrastructure/accounts.py` implements Argon2 hashing and account persistence. The rolling sign-in limit is ten failures per normalized email and connection address in 60 seconds. An advisory transaction lock serializes verification and failure recording for that pair.
- `shared/actors.py` validates encrypted, signed JWTs and resolves the current user through the database gateway. Sessions expire 30 days after issuance.
- `shared/database/gateway.py` limits calls to registered functions with bound parameters. SQL migrations own constraints and functions. The runtime role has function execution privileges.
- `shared/events.py` supplies committed-change event contracts and asynchronous dispatch. The composition root owns dependency wiring and subscriber registration.

Organiser creation belongs to the editions slice. Team and Rider creation belongs to participation. The profile adapters enforce owner assignment through PostgreSQL functions and the controllers require the appropriate authenticated role.

## Run locally with Compose

From the repository root, set the following shell variables. Generate fresh secrets for each deployment.

```sh
export MIGRATION_PASSWORD="$(openssl rand -hex 24)"
export RUNTIME_PASSWORD="$(openssl rand -hex 24)"
export SESSION_SIGNING_KEY="$(openssl rand -hex 32)"
export SESSION_ENCRYPTION_KEY="$(openssl rand -base64 32 | tr '+/' '-_')"
export SESSION_SECURE=false
docker compose up --build
```

The backend listens on localhost:8000. Set `SESSION_SECURE=true` when serving via HTTPS. PostgreSQL uses a named volume, and the one-shot migration service applies pending migrations before the backend starts. Retain the generated database and session secrets between restarts.

## Isolated account-access tests

Use an isolated Compose project and a distinct backend port. For direct test access to PostgreSQL, use the following optional override file.

```sh
export BACKEND_PORT=8001
docker compose -p bicycle-bdd -f compose.yaml -f compose.bdd.yaml up --build -d
python -m venv .venv
. .venv/bin/activate
pip install -e 'backend[test]' -e scenarios
export DATABASE_URL="postgresql://bicycle_runtime:$RUNTIME_PASSWORD@localhost:5433/bicycle"
export BDD_MIGRATION_DATABASE_URL="postgresql://bicycle_migration:$MIGRATION_PASSWORD@localhost:5433/bicycle"
export BDD_API_URL=http://localhost:8001
pytest backend/tests/db_functions
expired_cookie=$(python backend/test_support/expired_session.py)
(cd scenarios && behave features/account_access.feature -D api_base_url=http://localhost:8001 -D expired_session_cookie="$expired_cookie")
```

The fixture creates an independent account over HTTP, then signs and encrypts a token with a past expiry using the isolated backend's keys. The throttling case waits for the actual 60-second window. The clock driver accepts a UTC timestamp, or `freeze <timestamp>`, and `reset` or `restore`. Invoke it using the activated environment and `BDD_MIGRATION_DATABASE_URL`. It replaces the dedicated database's decision-clock function using migration credentials. Both API session decisions and database business decisions use this function. Run controlled-clock scenarios serially and restore the clock after each. Product HTTP routes expose no clock control.

All data in the isolated environment can be removed with `docker compose -p bicycle-bdd -f compose.yaml -f compose.bdd.yaml down -v` when finished.

## Isolated registration and scheduling fixtures

With the isolated backend running and `BDD_MIGRATION_DATABASE_URL` configured,
provision the fixture manifests using:

```sh
python backend/test_support/registration_fixtures.py http://localhost:8001 /tmp/registration-fixtures
```

For each registration-time example, freeze the decision clock to the
`controlled_time` in its manifest using `backend/test_support/clock.py`.
Pass the manifest directory as `registration_time_fixtures` to Behave.
For the scheduling disqualification case, freeze time at
`2027-07-06T12:00:00Z`. For the seeded alert cases, freeze time at
`2027-07-05T00:00:00Z`. Pass the generated `scheduling.json` as
`scheduling_fixture_file`. Restore the clock after each run and provision
fresh fixtures before rerunning mutation cases. The fixture creates
disqualified entries through the withdrawal API at a controlled late instant.
It seeds legacy scheduling conflicts and completed Edition states using
migration credentials.
