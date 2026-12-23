# Rider scheduling fixtures

Run the feature with:

```sh
behave -D api_base_url=http://localhost:8000 features/rider_scheduling.feature
```

Ordinary scenarios create independent accounts, schedules, Teams and entries via HTTP.
The existing-alert cases require intentionally seeded overlapping entries, because
the API rejects attempts to create such conflicts. The disqualification case
requires an already disqualified entry and a still-open overlapping Edition.
Use a controlled, isolated backend fixture at a time between those Editions'
registration deadlines (different local calendar dates can produce different
deadlines for overlapping UTC schedules). The fixture must include published
Edition setup documents, independent Organiser and Team Lead accounts, and
owned Team rosters. The disqualified scenario requires prior late withdrawal
in the first Edition. Existing-alert withdrawal must be before its deadline.
The cancellation fixture must have a nonfinal first Edition. Provide distinct
records for all three cases and reset them before running again.

Supply the fixture coordinates with
`-D scheduling_fixture_file=/path/to/fixtures.json`. The JSON contains three
objects keyed by `disqualified`, `alert_withdraw` and `alert_cancel`.
Each object's fields are:

- `lead`, `organiser`: email/password sign-in objects for the scenario's own accounts.
- `editions`: first/second Edition UUIDs.
- `teams`: Blue/Cedar Team UUIDs, named Blue Cycling and Cedar Cycling.
- `rider`: UUID of their shared John Doe Rider.
- `entries`: Blue/Cedar entry UUIDs (only Blue for disqualified).

For alert cases both entries are participating, select John alone, and have
overlapping schedules. For disqualified, only Blue's entry exists and selects
John, and Cedar can register. Fixture accounts must own only the entries under
test. The Given steps authenticate and read these records through the HTTP
API and assert the preconditions. A missing fixture fails the scenario.
The current repository scaffold supplies no database schema or fixture
provisioning infrastructure.
