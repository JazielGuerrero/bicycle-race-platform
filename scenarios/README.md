# Backend BDD project

Use [Behave](https://github.com/behave/behave) with Gherkin files in features/ and Python HTTP step definitions in features/steps/. Future environment hooks belong in features/environment.py. The scaffold has a feature description only: no scenarios or steps are implemented.

In a Python development environment: `python -m pip install .`, then `behave --dry-run` from this directory to inspect feature discovery. Once scenarios exist, `behave -D api_base_url=http://localhost:8000` will supply the intended backend address through context.config.userdata; the HTTP client/hooks must be implemented in their tasks. This setting does not start a backend.

Test backend behavior through HTTP: ownership, lifecycle, publication, participation, concurrency, documents and final states. Use isolated fixtures and observable outcomes; do not call internal services to bypass the API. Tests of PostgreSQL functions themselves belong in ../backend/tests/db_functions. No product scenarios or fake passing placeholder steps are added here.

Docker-based test execution, service startup and fixture reset remain future packaging work. An empty dry-run is only a structure check, not acceptance evidence. Behave's [feature layout documentation](https://behave.readthedocs.io/en/stable/gherkin/) describes this directory convention.

### Registration deadline boundary scenarios

Run `behave features/registration_deadline.feature -D api_base_url=http://localhost:8000 -D deadline_clock_file=/absolute/path/to/clock` against an isolated, disposable backend and database. The clock file is test infrastructure, not an API endpoint. Start both processes with a frozen UTC wall clock reading that same existing file (for example, libfaketime with `TZ=UTC`, `FAKETIME_TIMESTAMP_FILE` set to the path, `FAKETIME_NO_CACHE=1`, `FAKETIME_DONT_FAKE_MONOTONIC=1`, and its library preloaded). Initialize the file to `2027-06-28 00:00:00`. Plain timestamps without an @ prefix freeze time. Ensure the processes honor file changes before running these tests. Do not use a shared or production backend: each scenario resets time and creates new accounts and resources through HTTP. Execute sequentially on that isolated instance.
