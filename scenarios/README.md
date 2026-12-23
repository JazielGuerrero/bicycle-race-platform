# Backend BDD project

Use [Behave](https://github.com/behave/behave) with Gherkin files in features/ and Python HTTP step definitions in features/steps/. Future environment hooks belong in features/environment.py. The scaffold has a feature description only: no scenarios or steps are implemented.

In a Python development environment: `python -m pip install .`, then `behave --dry-run` from this directory to inspect feature discovery. Once scenarios exist, `behave -D api_base_url=http://localhost:8000` will supply the intended backend address through context.config.userdata; the HTTP client/hooks must be implemented in their tasks. This setting does not start a backend.

Test backend behavior through HTTP: ownership, lifecycle, publication, participation, concurrency, documents and final states. Use isolated fixtures and observable outcomes; do not call internal services to bypass the API. Tests of PostgreSQL functions themselves belong in ../backend/tests/db_functions. No product scenarios or fake passing placeholder steps are added here.

Docker-based test execution, service startup and fixture reset remain future packaging work. An empty dry-run is only a structure check, not acceptance evidence. Behave's [feature layout documentation](https://behave.readthedocs.io/en/stable/gherkin/) describes this directory convention.

### Team registration deadline fixtures

The Team registration feature creates fresh accounts, Teams, rosters, and future
Editions over HTTP. The deadline and historical status examples additionally
require a controlled server/database clock and isolated fixture data, since
publication and subsequent lifecycle transitions cannot be backdated by HTTP.
Run each time example separately (using its Behave feature line selector) with
`-D registration_time_fixtures=/path/to/fixtures` against a test deployment
providing that example’s matching fixtures and fixed clock. Missing
fixture configuration fails the corresponding Given step.

Provide an independent JSON file for each example
(`before_deadline.json`, `at_deadline.json`, `after_deadline.json`,
`completed.json`, `disqualified_entry.json`). Each file contains:

- `owner_credentials` and `lead_credentials`: objects containing email and
  password for distinct Organiser and Team Lead accounts.
- `edition_identifier` and `team_identifier`: canonical UUIDs for the owned
  Edition and the lead's Team with at least three owned roster Riders.
- `controlled_time`: the fixed UTC RFC 3339 time of the scenario's deployment.
  Before/at/after deadline fixtures use exactly one second before, exactly at,
  and one second after the Edition's registration deadline respectively.
  The disqualified fixture uses a time strictly between deadline and start,
  and the completed fixture uses a time strictly after start.

Each Edition has valid complete setup, a setup PDF, minimum two Riders, maximum
at least two Riders, and positive Team capacity. Before/at/after fixtures
have a published Edition with no entries. The completed fixture has a completed
Edition with the required results PDF and no entries. The disqualified fixture
has exactly one disqualified entry for the supplied Team with a different valid
selection from the first two roster Riders in API order. The supplied lead
has no unrelated entries. Use distinct fixture accounts and records per case,
and reset fixture data before reruns.

Provision the isolated time fixtures and pin the database decision clock outside
the REST API. The fixture directory describes preconditions only. Scenario steps
authenticate, verify fixture state, send registration requests, and assert
observable results over HTTP. The current endpoint-free scaffold has no
controlled-clock fixture provisioning mechanism.
