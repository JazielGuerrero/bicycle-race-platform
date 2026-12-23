# API specification

This document defines the HTTP contract for the one-day bicycle race platform. The frontend is a single-page application (SPA); the backend exposes a RESTful API. All endpoint paths are relative to `/api/v1`.

## 1. Contract conventions

Base path: /api/v1

Every resource identifier is a UUID string in canonical hyphenated form. All detail paths and related-resource fields use the UUID `identifier`; internal database IDs are never exposed. JSON properties use snake_case.

Every JSON success response is `{"data": <value>, "status": <HTTP status>}`. Every JSON error response is `{"error": "<cause>", "status": <HTTP status>}`. The numeric status matches the HTTP response status. Exactly one of `data` and `error` is present. Collections return all visible records without pagination. PDF downloads and 204 responses are exceptions to the JSON envelope.

Resource response schemas below describe the value of `data`; error examples show the complete envelope. Request examples are sent directly. For example, an empty collection is returned as `{"data": [], "status": 200}`. JSON responses use `application/json`.

JSON request/response bodies, except PDF uploads/downloads.

POST creates resources; GET reads; PUT replaces a resource; PATCH partially updates it.

Creates return 201 with Location when a resource URI is available; successful updates return 200 with the updated representation.

PATCH uses application/merge-patch+json: omitted fields remain unchanged; null removes an optional field. Arrays replace the previous array.

Unknown fields and attempts to supply server-controlled ownership fields are rejected.

All mutations are atomic. Rejection leaves the relevant state unchanged.

These conventions follow HTTP semantics and JSON Merge Patch.

## 2. Accounts and sessions

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /users | Register an immediately accepted account. |
| POST | /sessions | Sign in and issue the session cookie. |
| GET | /sessions/current | Read the authenticated user. |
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
    "identifier": "<user-uuid>",
    "name": "Jane Doe",
    "role": "organiser"
  }
}
```

### Authentication and authorization

Authentication uses email/password credentials. Passwords are hashed with Argon2. On successful `POST /sessions`, the backend generates a JWT session and delivers it in a sealed HttpOnly cookie through `Set-Cookie`. The JWT is not returned in the JSON response. Invalid credentials return a generic `401` response. Limit failed sign-in attempts to ten per normalized email and client address pair in a rolling 60-second window; further attempts return 429 until the window permits another attempt.

The session cookie is named `session`, with `Path=/`, `HttpOnly`, `SameSite=Lax` and a fixed Max-Age of 2592000 seconds (30 days). The JWT is signed and encrypted using backend-configurable secret material; it contains the user UUID as `sub`, issuance time `iat` and expiration `exp`. The backend verifies the encryption, signature and expiry, and resolves the current user and role from the database. The lifetime is fixed from sign-in, with no renewal. HTTPS deployments set `Secure`; local HTTP uses explicit localhost settings. The browser sends the cookie on authenticated API requests; SPA JavaScript cannot read it. Session tokens must not be stored in localStorage. The SPA and API use the same origin. The backend validates the sealed JWT cookie on each authenticated request.

`DELETE /sessions/current` signs out by expiring the session cookie through `Set-Cookie` and returns `204 No Content` with no response body. Sign-out clears the cookie only; issued JWTs remain valid until expiration.

CSRF tokens and third-party authentication are deferred for the PoC.

Protected operations require a valid, unexpired JWT session cookie; missing, invalid or expired authentication returns `401`. The backend validates the cookie and JWT before deriving the acting user from the JWT session. Clients cannot assign ownership or a representative user through request bodies.

Only `organiser` users create responsible Organiser identities and Editions. Only the owning Organiser may edit an Edition, change its status, manage its documents or prepare results. Only `team_lead` users create Teams and Riders, manage owned rosters and manage their entries. There is no delegation or ownership-transfer workflow.

A role failure returns `403`; an authenticated non-owner mutation returns `403`. Private Edition, document and result reads return `404` to unauthorized readers. Public Edition/setup reads require prior publication; public results and results-document reads require completion. Private responses use `Cache-Control: no-store`.

The user summary has `identifier`, `name` and `role`. Both session creation and current-session reads return an object containing `user` with that summary.

POST /organisers requires only:

```json
{
  "name": "Sky Events"
}
```

The responsible Organiser is a separate resource from the user account. Its ownership is assigned from the authenticated user.

## 3. Teams, Riders and rosters

All operations below require the owning Team Lead.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /teams | Create a Team using { "name": "Blue Heron Cycling" }. |
| GET | /me/teams | List owned Teams. |
| GET | /teams/{team_identifier} | Read an owned Team. |
| PATCH | /teams/{team_identifier} | Update its name. |
| POST | /riders | Create a Rider using { "name": "John Doe" }. |
| GET | /me/riders | List owned Riders. |
| GET | /riders/{rider_identifier} | Read an owned Rider. |
| PATCH | /riders/{rider_identifier} | Update its name. |
| PUT | /teams/{team_identifier}/roster-memberships/{rider_identifier} | Associate an owned Rider with an owned Team. |
| GET | /teams/{team_identifier}/roster-memberships | Read the full roster. |

The membership PUT has no request body. First creation returns 201; repeating an existing association returns 200 without duplication.

A Rider may appear in several Teams under the same lead. Identical profiles created by different leads remain separate resources. No cross-lead lookup or matching endpoint is provided.

Team, Rider and responsible Organiser objects contain exactly `identifier` and `name`. The roster-membership PUT returns the associated Rider object; roster GET returns an array of Rider objects. Collection GETs return arrays of their resource objects.

## 4. Editions and lifecycle

| Method | Endpoint | Access |
| --- | --- | --- |
| POST | /editions | Organiser; create a private draft. |
| GET | /editions | Public; published Editions only. |
| GET | /me/editions | Organiser; owned Editions, including private drafts/cancellations. |
| GET | /editions/{edition_identifier} | Public when published; otherwise owner-only. |
| PATCH | /editions/{edition_identifier} | Owning Organiser; edit draft setup or request a lifecycle transition. |

### Draft creation

POST /editions uses multipart/form-data with exactly:

| Part | Content |
| --- | --- |
| name | Edition name. |
| setup_document | One PDF, at most 10,485,760 bytes. |

The server creates the ownership association, draft status, one_day type and single Race. The Race representation contains its identifier and, when supplied, route_text; it has no name field.

Example response:

```json
{
  "identifier": "<edition-uuid>",
  "name": "Tour Sky 2027",
  "type": "one_day",
  "status": "draft",
  "owner_user_identifier": "<user-uuid>",
  "race": {
    "identifier": "<race-uuid>"
  },
  "setup_document": {
    "identifier": "<attachment-uuid>",
    "filename": "setup.pdf",
    "size_bytes": 2048,
    "media_type": "application/pdf",
    "href": "/api/v1/editions/<edition-uuid>/setup-document"
  }
}
```

Incomplete optional draft fields are omitted. The Edition representation additionally contains the supplied setup fields shown below, except that `responsible_organiser_identifier` is represented by `responsible_organiser` (identifier and name), and `route_text` is nested inside `race`. It includes `registration_deadline` when computable. Every Edition read and successful write returns this representation; collection reads return an array. The setup document uses Document metadata defined below. Public projections include the responsible Organiser object with its identifier and name. The owning user identifier is available only to the owning Organiser. Public projections omit the owning user account, including its name, email and other authentication details.

### Draft setup update

```http
PATCH /api/v1/editions/{edition_identifier}
Content-Type: application/merge-patch+json
```

```json
{
  "edition_year": 2027,
  "responsible_organiser_identifier": "<organiser-uuid>",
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

The server returns timestamps normalized to UTC RFC 3339 strings, the named time zone and computed registration_deadline when the required schedule inputs are available.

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

Requests to return to draft, reopen registration, reactivate or alter a final state return 409. Combining setup fields and a status transition in one PATCH returns 422.

## 5. Edition entries, selections and withdrawal

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /editions/{edition_identifier}/entries | Register a Team. |
| GET | /me/entries | List the Team Lead’s entries. |
| GET | /entries/{entry_identifier} | Read an entry; owning lead or Edition Organiser. |
| GET | /editions/{edition_identifier}/entries | Organiser-only participation/preparation view. |
| PUT | /entries/{entry_identifier}/selection | Replace the selected Rider set. |
| PATCH | /entries/{entry_identifier} | Withdraw or re-enter. |

Registration:

```json
{
  "team_identifier": "<team-uuid>",
  "selected_rider_identifiers": [
    "<rider-1-uuid>",
    "<rider-2-uuid>",
    "<rider-3-uuid>"
  ]
}
```

Only the owning Team Lead may register, replace selections, withdraw or re-enter; the Edition Organiser has read-only entry access. Authenticated actors without access to an existing entry receive 403 on entry reads; absent entries return 404. The representative is the authenticated Team Lead; no extra contact input is required.

Entry response:

```json
{
  "identifier": "<entry-uuid>",
  "edition_identifier": "<edition-uuid>",
  "team_identifier": "<team-uuid>",
  "representative_user_identifier": "<lead-uuid>",
  "status": "participating",
  "team": {
    "identifier": "<team-uuid>",
    "name": "Blue Heron Cycling"
  },
  "selected_riders": [
    { "identifier": "<rider-1-uuid>", "name": "John Doe" }
  ],
  "details_frozen": false,
  "scheduling_conflicts": []
}
```

Entry reads and writes return the Entry object above. Entry collections return arrays. `scheduling_conflicts` is an array of human-readable strings describing current conflicts visible to the caller.

Selection replacement is allowed only on a participating entry; withdrawn and disqualified entries return 409.

Names in this representation are the Edition-specific values. They follow profile updates before the deadline and remain frozen afterward.

Selection replacement:

```json
{
  "selected_rider_identifiers": ["<rider-1-uuid>", "<rider-2-uuid>", "<rider-3-uuid>"]
}
```

Withdrawal:

```http
PATCH /api/v1/entries/{entry_identifier}
```

```json
{ "status": "withdraw" }
```

Only participating entries may be withdrawn. A repeated withdrawal request against an entry already marked withdraw or disqualified returns 409 and preserves its status. The server determines the stored outcome:

| Withdrawal time | Outcome |
| --- | --- |
| At or before the registration deadline | Store `withdraw`. |
| After the registration deadline and strictly before the scheduled start | Store `disqualified`. |
| At or after the scheduled start | Reject with `409`. |

Clients cannot directly assign disqualified.

Re-entry:

```json
{
  "status": "participating",
  "selected_rider_identifiers": ["<rider-1-uuid>", "<rider-2-uuid>", "<rider-3-uuid>"]
}
```

This updates the same withdrawn entry atomically, rechecking deadline, capacity, roster, Rider counts and conflicts. Re-entry from participating or disqualified returns 409.

If an entry already exists for the Team and Edition, POST returns 409 for every existing status (participating, withdraw or disqualified), without changing that entry or creating another one. A Team Lead can retrieve the existing entry through GET /me/entries. Re-entry uses the PATCH operation above, subject to its prerequisites.

## 6. Documents

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /editions/{edition_identifier}/setup-document | Download the current setup PDF. |
| PUT | /editions/{edition_identifier}/setup-document | Replace it while draft. |
| GET | /races/{race_identifier}/results-document | Download the shared results PDF. |
| PUT | /races/{race_identifier}/results-document | Create/replace it after start, before final state. |

PUT requests use multipart/form-data containing exactly one part named `file`. Responses return document metadata; first results-document creation returns 201, replacement returns 200.

GET returns `200` with `Content-Type: application/pdf`, `Content-Disposition: attachment` and a safe filename, and `X-Content-Type-Options: nosniff`. Private downloads also return `Cache-Control: no-store`. Download access is checked for every request; direct storage URLs are not exposed.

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
| PUT | /races/{race_identifier}/results/{entry_identifier} | Owning Organiser; create/replace result. |
| GET | /races/{race_identifier}/results/{entry_identifier} | Owner before completion; public after completion. |
| GET | /races/{race_identifier}/results | Owner preparation view before completion; public afterward. |

A result write requires a participating entry belonging to the Race’s Edition. Withdrawn and disqualified entries return 409; an unknown entry or an entry belonging to a different Edition returns 404. Results collections contain only participating entries with recorded results.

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

For DNF, position and duration must be absent, including no explicit null. Tied and nonconsecutive positions are permitted. Position order is not validated against duration; durations have no sporting upper bound or 24-hour cap.

Collection response:

```json
{
  "race_identifier": "<race-uuid>",
  "published": false,
  "items": [
    {
      "entry_identifier": "<entry-uuid>",
      "team": {
        "identifier": "<team-uuid>",
        "name": "Blue Heron Cycling"
      },
      "outcome": "finished",
      "position": 1,
      "duration_seconds": "16338"
    }
  ],
  "results_document": {
    "identifier": "<attachment-uuid>",
    "filename": "results.pdf",
    "size_bytes": 2048,
    "media_type": "application/pdf",
    "href": "/api/v1/races/<race-uuid>/results-document"
  }
}
```

The owner-only response additionally includes the following property within the results collection:

```json
{
  "completion_requirements": {
    "start_has_passed": true,
    "missing_result_entry_identifiers": [],
    "results_document_present": true,
    "can_complete": true
  }
}
```

An individual result response is the result item shown in the collection. PUT creates with 201 or replaces with 200, returning that item. The results collection omits `results_document` until the PDF exists. Completion requirements are available to the owner only; `missing_result_entry_identifiers` lists participating entry UUIDs without valid results and `can_complete` accounts for all lifecycle, result and document prerequisites.

Before completion, public requests receive 404 rather than an empty results collection. After completion, the result rows and shared-document link become available through the same committed publication gate.

## 8. Error contract

All errors use the JSON error envelope, with a human-readable cause and numeric HTTP status.

```json
{"error": "Registration is closed", "status": 409}
```

| HTTP status | Cause |
| --- | --- |
| 400 | Malformed JSON or multipart request. |
| 401 | Missing, invalid or expired session; invalid credentials. |
| 403 | Role or ownership prohibits the operation. |
| 404 | Resource absent or private read inaccessible. |
| 409 | Duplicate email/entry, setup locked, publication too late, registration closed, capacity reached, Rider conflict, withdrawal closed, re-entry prohibited, results unavailable for writes, completion incomplete, invalid transition or final state. |
| 413 | File exceeds the maximum size. |
| 415 | Unsupported request media type or non-PDF document. |
| 422 | Invalid fields, incomplete publication, Rider outside roster or selection count outside limits. |
| 429 | Sign-in attempt limit reached. |
| 500 | Unexpected database or storage failure, including a missing referenced file. |
| 503 | Database or storage temporarily unavailable. |

Error messages reveal only information the caller may access. Sign-in failures use the same generic message for invalid email and password.

Request checks run in the following order:

1. Resolve visibility for reads that may be public or private, returning 404 when inaccessible.
2. For protected operations, authenticate and authorize.
3. Validate the request shape.
4. Check final state, lifecycle/deadline and business prerequisites.

Private Edition/document/result reads return 404 for unauthorized readers. Authenticated non-owner mutation attempts return 403.

## 9. Deadlines

All deadline decisions use server time after transactional locks. The registration deadline is 00:00 UTC on the date obtained by subtracting 14 calendar days from the local calendar date of the scheduled start in `time_zone`; it is not calculated by subtracting 336 hours from the scheduled start.

Schedules retain an IANA time-zone name. The scheduled end must be strictly after the scheduled start on the same local calendar date. Nonexistent local times are rejected; ambiguous times require explicit disambiguation.

Publication requires complete setup and at least seven full elapsed days remaining before the registration deadline; exactly seven days is accepted. Registration, re-entry and selection replacement are permitted only strictly before the registration deadline. At the registration deadline, a published nonfinal Edition is confirmed automatically, regardless of minimum Team participation. Results, results-document writes and completion are permitted only strictly after the scheduled start. Reaching the scheduled end does not complete the Edition.

A selected Rider cannot participate in another entry in the same Edition or another noncancelled Edition whose schedule overlaps this Edition. Schedules overlap when the other Edition starts at or before this Edition ends and ends at or after this Edition starts, including when one starts exactly as the other ends. Withdrawn and disqualified entries do not reserve capacity or cause conflicts. Rider identity is determined by resource identifier, never by matching names.

Scheduling conflict checks run on the server in the same transaction as registration, re-entry and selection replacement. If any proposed selected Rider conflicts, the entire mutation is rejected with 409 and the error envelope contains a human-readable cause. For an authenticated Team Lead, the cause identifies the conflicting owned Rider and names the other Edition when visible to the caller; it contains no inaccessible entry or account information.

The entry response always includes `scheduling_conflicts` as an array of strings. Each string describes one conflicting selected Rider and overlapping entry using only information visible to the caller. The array is computed from current participating entries and noncancelled Edition schedules when the entry is read or returned after a successful mutation. Withdrawn and disqualified entries and entries in cancelled Editions return an empty array. Successful participation changes normally return an empty array because conflicting selections are rejected. Once a conflict ceases, subsequent reads omit its alert automatically. The API does not maintain a separate alert resource.

Team and Rider names in entries follow profile edits only while the Edition is nonfinal and the registration deadline has not been reached. At the registration deadline they remain frozen; cancellation freezes them immediately. Profile and roster changes cannot delete locked selections. Published setup retains the responsible Organiser identity as published.

Responses expose the computed registration deadline.

Confirmation is derived by the server; there is no `/confirm` endpoint.

Results and selection PUTs address stable resources and do not create duplicates.

## 10. Endpoint request and response reference

The following table specifies success payloads and endpoint-specific error statuses. All errors have the envelope in section 8. Invalid media type, malformed request, invalid route identifier, and operational failure can additionally return 415, 400, 422, 500 or 503 as applicable. A dash indicates no request body or no endpoint-specific error beyond the common errors.

| Method and path | Request body | Success HTTP status and data | Endpoint errors |
| --- | --- | --- | --- |
| POST /users | Account registration object | 201 User | 409, 422 |
| POST /sessions | Sign-in object | 201 Session user object and Set-Cookie | 401, 422, 429 |
| GET /sessions/current | — | 200 Session user object | 401 |
| DELETE /sessions/current | — | 204, clear cookie | — |
| POST /organisers | Name object | 201 Organiser | 401, 403, 422 |
| GET /me/organisers | — | 200 Organiser array | 401, 403 |
| POST /teams | Name object | 201 Team | 401, 403, 422 |
| GET /me/teams | — | 200 Team array | 401, 403 |
| GET /teams/{team_identifier} | — | 200 Team | 401, 403, 404 |
| PATCH /teams/{team_identifier} | Name object | 200 Team | 401, 403, 404, 422 |
| POST /riders | Name object | 201 Rider | 401, 403, 422 |
| GET /me/riders | — | 200 Rider array | 401, 403 |
| GET /riders/{rider_identifier} | — | 200 Rider | 401, 403, 404 |
| PATCH /riders/{rider_identifier} | Name object | 200 Rider | 401, 403, 404, 422 |
| PUT /teams/{team_identifier}/roster-memberships/{rider_identifier} | — | 201 or 200 Rider | 401, 403, 404, 409 |
| GET /teams/{team_identifier}/roster-memberships | — | 200 Rider array | 401, 403, 404 |
| POST /editions | Multipart name and setup_document | 201 Edition | 401, 403, 413, 415, 422 |
| GET /editions | — | 200 Edition array | — |
| GET /me/editions | — | 200 Edition array | 401, 403 |
| GET /editions/{edition_identifier} | — | 200 Edition | 404 |
| PATCH /editions/{edition_identifier} | Draft setup or status-only merge patch | 200 Edition | 401, 403, 404, 409, 422 |
| POST /editions/{edition_identifier}/entries | Registration object | 201 Entry | 401, 403, 404, 409, 422 |
| GET /me/entries | — | 200 Entry array | 401, 403 |
| GET /entries/{entry_identifier} | — | 200 Entry | 401, 403, 404 |
| GET /editions/{edition_identifier}/entries | — | 200 Entry array | 401, 403, 404 |
| PUT /entries/{entry_identifier}/selection | Selection replacement object | 200 Entry | 401, 403, 404, 409, 422 |
| PATCH /entries/{entry_identifier} | Withdrawal or re-entry object | 200 Entry | 401, 403, 404, 409, 422 |
| GET /editions/{edition_identifier}/setup-document | — | 200 PDF | 404 |
| PUT /editions/{edition_identifier}/setup-document | Multipart file | 200 Document | 401, 403, 404, 409, 413, 415, 422 |
| GET /races/{race_identifier}/results-document | — | 200 PDF | 404 |
| PUT /races/{race_identifier}/results-document | Multipart file | 201 or 200 Document | 401, 403, 404, 409, 413, 415, 422 |
| PUT /races/{race_identifier}/results/{entry_identifier} | Finished or DNF result | 201 or 200 Result | 401, 403, 404, 409, 422 |
| GET /races/{race_identifier}/results/{entry_identifier} | — | 200 Result | 404 |
| GET /races/{race_identifier}/results | — | 200 Results collection | 404 |

### Collection ordering

All collection GET responses return the full permitted set in the following default order. Use ascending UUID identifier order as the final tie-breaker unless another tie-breaker is specified. Compare names case-insensitively with a consistent ordering for all requests.

| Collection | Order |
| --- | --- |
| Organisers, Teams, Riders and Team rosters | Name ascending, then resource identifier. |
| Public and owned Editions | Scheduled start ascending; Editions without a scheduled start last; then Edition identifier. |
| Owned entries and Edition entries | Edition-specific Team name ascending, then entry identifier. |
| Team Results | Finished before did_not_finish; finished results by position ascending; ties and did_not_finish by entry identifier. |

Nested selected Riders use the same name/identifier order as rosters. Missing-result entry identifiers are sorted by UUID. Scheduling conflict strings are sorted lexicographically.

### Field validation

All fields in creation and replacement requests are required unless explicitly identified as optional. Name and route text are trimmed nonempty strings. Email is trimmed and normalized to lowercase before uniqueness checks and sign-in; it must have valid email syntax. Password is a nonempty string, preserved without trimming. Roles and status values are restricted to the enumerations in this specification. The name object contains only `name`. A name PATCH may contain only `name`. An Edition setup PATCH may include `name` along with the setup fields shown in section 4. UUID fields accept canonical UUID strings. Selection arrays contain distinct Rider identifiers. The four participation limits are positive JSON integers, with each minimum at most its corresponding maximum. Edition year is a positive integer. Schedules use RFC 3339 timestamp strings with explicit offsets and an IANA time-zone name; supplied offsets must agree with that zone. Draft setup fields other than name and the PDF may be omitted or removed with null before publication. Document multipart parts use the exact field names specified above.

Creation responses set Location to the resource URI when it has a detail URI, or the current-session URI for session creation. JSON responses never include password hashes, sealed JWTs, internal database IDs or storage keys.
