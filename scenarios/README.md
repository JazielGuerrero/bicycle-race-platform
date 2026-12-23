# Backend BDD project

Use [Behave](https://github.com/behave/behave) with Gherkin files in features/ and Python HTTP step definitions in features/steps/. Future environment hooks belong in features/environment.py. The scaffold has a feature description only: no scenarios or steps are implemented.

In a Python development environment: `python -m pip install .`, then `behave --dry-run` from this directory to inspect feature discovery. Once scenarios exist, `behave -D api_base_url=http://localhost:8000` will supply the intended backend address through context.config.userdata; the HTTP client/hooks must be implemented in their tasks. This setting does not start a backend.

Test backend behavior through HTTP: ownership, lifecycle, publication, participation, concurrency, documents and final states. Use isolated fixtures and observable outcomes; do not call internal services to bypass the API. Tests of PostgreSQL functions themselves belong in ../backend/tests/db_functions. No product scenarios or fake passing placeholder steps are added here.

Docker-based test execution, service startup and fixture reset remain future packaging work. An empty dry-run is only a structure check, not acceptance evidence. Behave's [feature layout documentation](https://behave.readthedocs.io/en/stable/gherkin/) describes this directory convention.

### Team Result preparation scenarios

Run the result feature with:

```sh
behave features/team_results.feature --dry-run
behave features/team_results.feature -D api_base_url=http://localhost:8000 -D results_clock_command=/path/to/isolated-test-clock
```

The feature creates unique accounts, two published Editions and five entries
through HTTP for each scenario. It requires an isolated backend and a test
environment clock controller (provided by the test environment, outside the
product API). The controller must accept one RFC 3339 UTC instant as its
argument, hold the backend **and database decision clock** at that instant until
the next invocation, and accept `reset` to restore the original clock and
release its fixture. Run serially against a dedicated backend. In particular,
waiting until a wall-clock timestamp is insufficient to test exact equality at
scheduled start. No runtime API clock override is used. The scaffold does not
yet supply this isolated clock controller. Missing clock configuration fails
the precondition explicitly.
