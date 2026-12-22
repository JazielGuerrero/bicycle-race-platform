# API proposal

This document proposes the following REST contract. This is a proposal for agreement before implementing endpoints or scenarios; it replaces the earlier action-style paths such as /publish and /withdraw.

## 1. Contract conventions

Base path: /api/v1

UUID identifiers; JSON properties use snake_case.

JSON request/response bodies, except PDF uploads/downloads.

POST creates resources; GET reads; PUT replaces a resource; PATCH partially updates it.

Creates return 201 with Location; successful updates return 200 with the updated representation.

PATCH uses application/merge-patch+json: omitted fields remain unchanged; null removes an optional field. Arrays replace the previous array.

Unknown fields and attempts to supply server-controlled ownership fields are rejected.

All mutations are atomic. Rejection leaves the relevant state unchanged.

These conventions follow HTTP semantics and JSON Merge Patch.

## 2. Accounts and sessions

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /users | Register an immediately accepted account. |
| POST | /sessions | Sign in and issue the session cookie. |
| GET | /sessions/current | Read the authenticated user and CSRF token. |
| DELETE | /sessions/current | Sign out; return 204. |
| POST | /organisers | Create the authenticated Organiser’s named responsible identity. |
| GET | /me/organisers | List responsible identities owned by the Organiser. |

Account registration:

```json
{
  "name": "Jane Doe",
  "email": "jane@example.test",
  "password": "example-password",
  "role": "organiser"
}
```

role is exactly one of organiser or team_lead. Registration returns the user summary without credentials. It does not automatically sign in.

Sign-in:

```json
{
  "email": "jane@example.test",
  "password": "example-password"
}
```

Response:

```json
{
  "user": {
    "id": "<user-id>",
    "name": "Jane Doe",
    "role": "organiser"
  },
  "csrf_token": "<token>"
}
```

Use the agreed HttpOnly session cookie. Unsafe requests require the CSRF token. Behave steps should use an HTTP client with a cookie jar.

POST /organisers requires only:

```json
{
  "name": "Sky Events"
}
```

This preserves the distinction between the user account and responsible Organiser without adding mandatory signup inputs.

## 3. Teams, Riders and rosters

All operations below require the owning Team Lead.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /teams | Create a Team using { "name": "Blue Heron Cycling" }. |
| GET | /me/teams | List owned Teams. |
| GET | /teams/{team_id} | Read an owned Team. |
| PATCH | /teams/{team_id} | Update its name. |
| POST | /riders | Create a Rider using { "name": "John Doe" }. |
| GET | /me/riders | List owned Riders. |
| GET | /riders/{rider_id} | Read an owned Rider. |
| PATCH | /riders/{rider_id} | Update its name. |
| PUT | /teams/{team_id}/roster-memberships/{rider_id} | Associate an owned Rider with an owned Team. |
| GET | /teams/{team_id}/roster-memberships | Read the full roster. |

The membership PUT has no request body. First creation returns 201; repeating an existing association returns 200 without duplication.

A Rider may appear in several Teams under the same lead. Identical profiles created by different leads remain separate resources. No cross-lead lookup or matching endpoint is provided.

Roster responses and Edition selection responses remain separate.

## 4. Editions and lifecycle

| Method | Endpoint | Access |
| --- | --- | --- |
| POST | /editions | Organiser; create a private draft. |
| GET | /editions | Public; published Editions only. |
| GET | /me/editions | Organiser; owned Editions, including private drafts/cancellations. |
| GET | /editions/{edition_id} | Public when published; otherwise owner-only. |
| PATCH | /editions/{edition_id} | Owning Organiser; edit draft setup or request a lifecycle transition. |

### Draft creation

POST /editions uses multipart/form-data with exactly:

| Part | Content |
| --- | --- |
| name | Edition name. |
| setup_document | One PDF, at most 10,485,760 bytes. |

The server creates the ownership association, draft status, one_day type and single Race.

Example response:

```json
{
  "id": "<edition-id>",
  "name": "Tour Sky 2027",
  "type": "one_day",
  "status": "draft",
  "owner_user_id": "<user-id>",
  "race": {
    "id": "<race-id>"
  },
  "setup_document": {
    "href": "/api/v1/editions/<edition-id>/setup-document"
  }
}
```

Incomplete optional draft fields are omitted.

### Draft setup update

```http
PATCH /api/v1/editions/{edition_id}
Content-Type: application/merge-patch+json
```

```json
{
  "edition_year": 2027,
  "responsible_organiser_id": "<organiser-id>",
  "scheduled_start": "2027-07-20T09:00:00+02:00",
  "scheduled_end": "2027-07-20T18:00:00+02:00",
  "time_zone": "Europe/Paris",
  "route_text": "Start at Sky Square; finish at Cedar Park.",
  "min_teams": 2,
  "max_teams": 20,
  "min_riders_per_team": 3,
  "max_riders_per_team": 6
}
```

Only drafts permit these changes. Missing fields may remain absent until publication. Supplied values must be valid; an incomplete schedule cannot be published.

The server returns normalized timestamps, the named time zone and computed registration_deadline when the required schedule inputs are available.

### Lifecycle transitions

Use a status-only PATCH, separate from setup edits:

```json
{ "status": "planned" }
```

```json
{ "status": "cancelled" }
```

```json
{ "status": "completed" }
```

| Requested transition | Preconditions |
| --- | --- |
| draft → planned | Complete valid setup and at least seven full days before registration closes. |
| Nonfinal → cancelled | Owning Organiser. Preserve prior publication visibility. |
| confirmed → completed | Strictly after scheduled start, every participating entry has a valid result, shared PDF present. |

There is no request to manually set confirmed: the server derives it at the deadline.

Requests to return to draft, reopen registration, reactivate or alter a final state return 409. Combining setup fields and a status transition in one PATCH returns 422, keeping validation and BDD expectations unambiguous.

## 5. Edition entries, selections and withdrawal

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /editions/{edition_id}/entries | Register a Team. |
| GET | /me/entries | List the Team Lead’s entries. |
| GET | /entries/{entry_id} | Read an entry; owning lead or Edition Organiser. |
| GET | /editions/{edition_id}/entries | Organiser-only participation/preparation view. |
| PUT | /entries/{entry_id}/selection | Replace the selected Rider set. |
| PATCH | /entries/{entry_id} | Withdraw or re-enter. |

Registration:

```json
{
  "team_id": "<team-id>",
  "selected_rider_ids": [
    "<rider-1-id>",
    "<rider-2-id>",
    "<rider-3-id>"
  ]
}
```

The representative is the authenticated Team Lead; no extra contact input is required.

Entry response:

```json
{
  "id": "<entry-id>",
  "edition_id": "<edition-id>",
  "team_id": "<team-id>",
  "representative_user_id": "<lead-id>",
  "status": "participating",
  "team": {
    "id": "<team-id>",
    "name": "Blue Heron Cycling"
  },
  "selected_riders": [
    { "id": "<rider-1-id>", "name": "John Doe" }
  ],
  "details_frozen": false,
  "scheduling_conflicts": []
}
```

Names in this representation are the Edition-specific values. They follow profile updates before the deadline and remain frozen afterward.

Selection replacement:

```json
{
  "selected_rider_ids": ["<rider-1-id>", "<rider-2-id>", "<rider-3-id>"]
}
```

Withdrawal:

```http
PATCH /api/v1/entries/{entry_id}
```

```json
{ "status": "withdraw" }
```

The server determines the stored outcome:

At/before C: withdraw.

After C and before S: disqualified.

At/after S: reject.

Clients cannot directly assign disqualified.

Re-entry:

```json
{
  "status": "participating",
  "selected_rider_ids": ["<rider-1-id>", "<rider-2-id>", "<rider-3-id>"]
}
```

This updates the same withdrawn entry atomically, rechecking deadline, capacity, roster, Rider counts and conflicts. Re-entry from disqualified is prohibited.

Repeated registration of an already participating Team returns 409 ENTRY_ALREADY_EXISTS, including its existing entry ID for the owner.

## 6. Documents

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /editions/{edition_id}/setup-document | Download the current setup PDF. |
| PUT | /editions/{edition_id}/setup-document | Replace it while draft. |
| GET | /races/{race_id}/results-document | Download the shared results PDF. |
| PUT | /races/{race_id}/results-document | Create/replace it after start, before final state. |

PUT requests use multipart/form-data containing one file part. Responses return document metadata; first results-document creation returns 201, replacement returns 200.

GET returns application/pdf with attachment disposition.

Access rules:

Draft setup PDF: owner-only.

Published setup PDF: public, including after cancellation.

Results PDF: Organiser owner-only before completion; public afterward.

Cancellation never publishes prepared results.

All replacement operations are prohibited in final states.

Exactly 10,485,760 file bytes are accepted; one byte more returns 413. Multipart overhead must not cause a valid boundary-sized file to fail.

No separate per-Team/Rider document endpoint or direct storage URL is exposed.

## 7. Team Results and completion preparation

| Method | Endpoint | Access |
| --- | --- | --- |
| PUT | /races/{race_id}/results/{entry_id} | Owning Organiser; create/replace result. |
| GET | /races/{race_id}/results/{entry_id} | Owner before completion; public after completion. |
| GET | /races/{race_id}/results | Owner preparation view before completion; public afterward. |

Finished result:

```json
{
  "outcome": "finished",
  "position": 1,
  "duration_seconds": "16338"
}
```

DNF:

```json
{
  "outcome": "did_not_finish"
}
```

duration_seconds remains a positive decimal-digit string to preserve arbitrarily large whole-second values through JavaScript. "0", negative values and fractional notation are rejected. Position is a positive JSON integer.

For DNF, position and duration must be absent, including no explicit null.

Collection response:

```json
{
  "race_id": "<race-id>",
  "published": false,
  "items": [
    {
      "entry_id": "<entry-id>",
      "team": {
        "id": "<team-id>",
        "name": "Blue Heron Cycling"
      },
      "outcome": "finished",
      "position": 1,
      "duration_seconds": "16338"
    }
  ],
  "results_document": {
    "href": "/api/v1/races/<race-id>/results-document"
  }
}
```

The owner-only response additionally includes:

```json
{
  "completion_requirements": {
    "start_has_passed": true,
    "missing_result_entry_ids": [],
    "results_document_present": true,
    "can_complete": true
  }
}
```

Before completion, public requests receive 404 rather than an empty results collection. After completion, the result rows and shared-document link become available through the same committed publication gate.

## 8. Stable error contract

Use application/problem+json following RFC 9457, with stable application codes:

```json
{
  "type": "urn:bicycle-race-platform:problem:registration-closed",
  "title": "Registration is closed",
  "status": 409,
  "code": "REGISTRATION_CLOSED",
  "instance": "/api/v1/editions/<edition-id>/entries",
  "registration_deadline": "2027-07-06T00:00:00Z"
}
```

| HTTP status | Principal codes |
| --- | --- |
| 400 | MALFORMED_REQUEST |
| 401 | AUTHENTICATION_REQUIRED, INVALID_CREDENTIALS |
| 403 | ROLE_FORBIDDEN, OWNERSHIP_FORBIDDEN, CSRF_FAILED |
| 404 | NOT_FOUND |
| 409 | EMAIL_ALREADY_EXISTS, SETUP_LOCKED, PUBLICATION_TOO_LATE, REGISTRATION_CLOSED, CAPACITY_REACHED, ENTRY_ALREADY_EXISTS, RIDER_CONFLICT, WITHDRAWAL_CLOSED, REENTRY_NOT_ALLOWED, RESULTS_NOT_OPEN, COMPLETION_INCOMPLETE, INVALID_TRANSITION, FINAL_STATE |
| 413 | FILE_TOO_LARGE |
| 415 | UNSUPPORTED_MEDIA_TYPE, PDF_REQUIRED |
| 422 | VALIDATION_FAILED, PUBLICATION_INCOMPLETE, RIDER_NOT_IN_ROSTER, RIDER_COUNT_OUT_OF_RANGE |

Field errors use an errors array with JSON-pointer paths and stable codes. Conflict details contain only information the caller is permitted to see.

For deterministic scenarios:

Authenticate and authorize first.

Resolve resource visibility.

Validate the request shape.

Check final state, lifecycle/deadline and business prerequisites.

Private Edition/document/result reads return 404 for unauthorized readers. Authenticated non-owner mutation attempts return 403.

BDD assertions should compare status and code, not human-readable titles.

## 9. Deadlines, retries and BDD fixtures

All deadline decisions use server time after transactional locks.

Responses expose the computed registration deadline.

No /confirm, clock-advance, database-reset or fixture-creation endpoint belongs to the product API.

Test fixtures must control exact time through an isolated test environment, without sleeping for real deadlines.

Each scenario independently establishes its Given state. Only the behavior under test must exercise the relevant endpoint; it need not depend on another task’s scenario.

POST creates and transition PATCH requests use an Idempotency-Key. Replaying the same key/payload returns the original receipt; conflicting reuse returns 409. This preserves withdrawal outcomes across deadline boundaries.

Results and selection PUTs address stable resources and do not create duplicates.

## 10. Mapping to the 12 BDD tasks

| Task | Contract exercised |
| --- | --- |
| 01 Accounts | /users, /sessions, role enforcement. |
| 02 Teams/Riders | Team/Rider resources and roster memberships. |
| 03 Drafts | Multipart Edition creation, draft PATCH, private reads. |
| 04 Publication | Edition status PATCH, completeness, seven-day boundary, setup lock. |
| 05 Registration | Entry POST, capacity/count validation, duplicate prevention. |
| 06 Conflicts | Entry POST, selection PUT, re-entry PATCH and conflict read model. |
| 07 Confirmation/freezing | Edition/entry GET, computed deadline, profile PATCH and frozen snapshots. |
| 08 Withdrawal/re-entry | Entry PATCH and unchanged entry identity. |
| 09 Documents | Setup/results document GET/PUT, size and access rules. |
| 10 Results | Result PUT/GET, finished/DNF validation and private preparation. |
| 11 Completion | Edition status PATCH, completion prerequisites and atomic public results/document access. |
| 12 Cancellation | Edition status PATCH, publication-history visibility and final-state rejection. |

The next contract artifact should be OpenAPI 3.1, containing these paths, schemas, examples, security requirements and named errors, so backend and Behave work share a reviewable specification. OpenAPI specification.
