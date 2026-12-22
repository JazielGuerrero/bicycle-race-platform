# Backend BDD project

Use [Behave](https://github.com/behave/behave) with Gherkin files in features/ and Python HTTP step definitions in features/steps/. Future environment hooks belong in features/environment.py. The scaffold has a feature description only: no scenarios or steps are implemented.

In a Python development environment: `python -m pip install .`, then `behave --dry-run` from this directory to inspect feature discovery. Once scenarios exist, `behave -D api_base_url=http://localhost:8000` will supply the intended backend address through context.config.userdata; the HTTP client/hooks must be implemented in their tasks. This setting does not start a backend.

Test backend behavior through HTTP: ownership, lifecycle, publication, participation, concurrency, documents and final states. Use isolated fixtures and observable outcomes; do not call internal services to bypass the API. Tests of PostgreSQL functions themselves belong in ../backend/tests/db_functions. No product scenarios or fake passing placeholder steps are added here.

Docker-based test execution, service startup and fixture reset remain future packaging work. An empty dry-run is only a structure check, not acceptance evidence. Behave's [feature layout documentation](https://behave.readthedocs.io/en/stable/gherkin/) describes this directory convention.
