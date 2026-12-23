# Withdrawal scenario time fixture

The ordinary withdrawal scenarios create fresh users, Teams, Riders, an
Organiser and published Editions via HTTP. Exact-time scenarios use the same
setup before moving time. Run them against an isolated backend and persistence
instance.

The repository scaffold has no controlled server-time fixture. Exact-time
scenarios require a test-environment executable supplied through Behave's
`isolated_clock_command` setting. The executable is invoked without a shell:

- `<command> freeze <UTC ISO-8601 timestamp>` freezes the isolated API and
  persistence clocks at the supplied instant, retaining the created records
  and sessions. It returns only when the clock is effective for HTTP requests
  and transaction-time decisions.
- `<command> restore` restores the original clocks, including after failed
  assertions. Both actions must exit successfully.

This is an external test fixture contract. It requires a clock-controllable
test deployment and adds no runtime API. Missing configuration and failed
fixture commands fail the scenario. The fixture must never advance a shared
or production deployment's clock.

Run from `scenarios/`:

```sh
behave --dry-run features/team_withdrawal.feature
behave -D api_base_url=http://localhost:8000 \
  -D isolated_clock_command=/path/to/isolated-clock-fixture \
  features/team_withdrawal.feature
```

All entry requests and verification reads go through the documented HTTP API.
