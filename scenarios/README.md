# Backend BDD project

The twelve Behave feature suites exercise the backend through its HTTP endpoints.
Use the [backend integration runner](../backend/README.md#full-backend-acceptance)
for a repeatable Compose-backed invocation of all twelve suites and the
PostgreSQL function unit tests. Individual feature commands remain available
for targeted reruns. A dry-run checks scenario discovery only.

### Registration deadline boundary scenarios

Run `behave features/registration_deadline.feature -D api_base_url=http://localhost:8000 -D deadline_clock_file=/absolute/path/to/clock` against an isolated, disposable backend and database. Initialize the existing file to `2027-06-28 00:00:00` UTC. Configure `backend/test_support/clock.py file <server-path>` to read the same file on the PostgreSQL host. The isolated Compose override provides the shared mount. Execute serially and use `clock.py reset` after the feature. The clock is external test infrastructure and all business requests use HTTP.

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
observable results over HTTP. Use `backend/test_support/registration_fixtures.py` to provision the manifests.

## Supporting-document scenarios with scheduled-start boundaries

Run `behave features/supporting_documents.feature -D api_base_url=http://localhost:8000`.
For the results scenarios, additionally supply
`-D document_clock_fixture=/absolute/path/to/clock-fixture` pointing to a
test-environment executable. It must freeze the isolated API and its database
clock together at the UTC RFC 3339 timestamp passed as its single argument, and
restore normal time when invoked with `reset`. The clock must remain fixed
until the next invocation, including during requests and transactions. Use
an isolated backend and run these scenarios serially. The fixture is external
to the application and requires no HTTP clock endpoint. The scenarios create
their accounts, Edition, Teams and entries via HTTP and verify their state
before making document requests. Without a configured fixture, results
scenario setup reports an explicit failure. Use `backend/test_support/clock.py` as the executable.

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
scheduled start. No runtime API clock override is used. Use `backend/test_support/clock.py` as the executable. Missing clock configuration fails
the precondition explicitly.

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

Use `backend/test_support/clock.py` as the executable.
