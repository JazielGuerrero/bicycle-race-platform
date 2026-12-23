# Cancellation acceptance fixtures

Run from `scenarios/`:

```sh
behave features/edition_cancellation.feature --dry-run
behave features/edition_cancellation.feature -D api_base_url=http://localhost:8000 -D cancellation_fixtures=/absolute/path/to/fixtures.json
```

Draft and planned cases independently create all resources through HTTP. The remaining cases need time-controlled, independently provisioned fixture records because the API cannot publish retrospectively or manually set confirmed. The scaffold has no persistent fixture loader or clock-control mechanism.

Supply a JSON object keyed by phase, with a different owned Edition and account for every key. Each entry has:

- `owner`: an object with the fictional Organiser's email and password.
- `edition_identifier`: the canonical UUID of a previously published, nonfinal Edition, with complete valid setup and a ready setup PDF.
- `scenario_time`: the RFC 3339 instant at which the isolated backend/database clock is held for the scenario.

Required phases and conditions:

| Phase | Time and participation |
| --- | --- |
| confirmed before start | Strictly after registration closes and before start. |
| confirmed after start | Strictly after start, with no completion. |
| at registration deadline | Exactly at the registration deadline; fewer participating Teams than min_teams. |
| confirmed before start without cancellation | Strictly after deadline and before start; fewer participating Teams than min_teams. |
| prepared results | Strictly after start; exactly one participating Team with frozen selection, no result or results PDF yet. |

The prepared-results fixture additionally has a `lead` credential object for the owner of that participating Team. The scenario prepares its result and PDF via HTTP.

Provision the fixtures in an isolated backend with scenario-controlled time (including the persistence clock), using deployment/test fixture facilities when available. The manifest describes the provisioned state and clock; it does not control time or substitute responses. A per-scenario invocation using Behave's name filter can run phases at distinct fixed instants. Draft/planned cases use schedules well ahead of the wall clock and should run with ordinary current time. Missing fixture input is an explicit test failure. No runtime API clock endpoint is required.

For the lifecycle-only cases, provision the four independent confirmed-phase
fixtures using the same clock-file harness described for the registration
deadline scenarios. From the repository root, with the backend and PostgreSQL
reading that clock file:

```sh
python backend/test_support/cancellation_fixtures.py http://localhost:8000 /absolute/path/to/clock /absolute/path/to/fixtures.json
```

The helper publishes at the exact seven-day cutoff. Before running each
confirmed-phase example, atomically replace the clock file with its manifest
`scenario_time` in `YYYY-MM-DD HH:MM:SS` UTC format (write a temporary file
and rename it over the clock file). Run the applicable example by its feature
line selector with `-D cancellation_fixtures=/absolute/path/to/fixtures.json`.
Restore the ordinary clock before the draft/planned examples. The prepared
results fixture requires participation and results support.
