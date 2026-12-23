# Backend BDD project

Use [Behave](https://github.com/behave/behave) with Gherkin files in features/ and Python HTTP step definitions in features/steps/. Future environment hooks belong in features/environment.py. The scaffold has a feature description only: no scenarios or steps are implemented.

In a Python development environment: `python -m pip install .`, then `behave --dry-run` from this directory to inspect feature discovery. Once scenarios exist, `behave -D api_base_url=http://localhost:8000` will supply the intended backend address through context.config.userdata; the HTTP client/hooks must be implemented in their tasks. This setting does not start a backend.

Test backend behavior through HTTP: ownership, lifecycle, publication, participation, concurrency, documents and final states. Use isolated fixtures and observable outcomes; do not call internal services to bypass the API. Tests of PostgreSQL functions themselves belong in ../backend/tests/db_functions. No product scenarios or fake passing placeholder steps are added here.

Docker-based test execution, service startup and fixture reset remain future packaging work. An empty dry-run is only a structure check, not acceptance evidence. Behave's [feature layout documentation](https://behave.readthedocs.io/en/stable/gherkin/) describes this directory convention.

### Edition completion tests

Run `behave features/edition_completion.feature -D api_base_url=http://localhost:8000 -D completion_clock_command=/path/to/test-clock-driver`.
The command is a test harness dependency for an isolated backend/database, with
`freeze <UTC ISO-8601 timestamp>` and `restore` operations. Freeze must hold
the server's authoritative deadline clock at exactly the supplied instant until
the next command. Restore must return the harness to its ordinary clock. No
HTTP clock override is involved. Each scenario creates unique accounts and
Edition data through the documented API. The before/at-start cases rewind the
test clock after preparation to isolate the strict start prerequisite while
retaining the recorded results and PDF. Run these cases serially against an
isolated backend. A missing clock driver fails the scenario explicitly.

The scaffold currently provides neither the domain endpoints nor a clock driver.
