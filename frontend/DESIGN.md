# WorkDock UI

HeroUI v3 is the application’s general-purpose component library. Use components directly from `@heroui/react/<component>` entry points; avoid custom primitive wrappers.

## Theme

- Import Tailwind CSS v4 before `@heroui/styles` in `src/style.css`.
- Use the default HeroUI theme, with the requested compact radius scale and distinct field backgrounds; keep its palette, typeface, and focus styles.

- The root `data-theme` follows the system light/dark preference, including changes while the app is open. Keep overlay portals under the same document theme.
- Use HeroUI semantic colors: `background`, `foreground`, `surface`, `surface-secondary`, `muted`, `border`, `accent`, `success`, `warning`, and `danger`.
- Charts use these same CSS variables so they adapt to the active theme.

## Components

- Use HeroUI Typography for text and headings, and Label for form labels. Preserve semantic heading levels and label associations.

- Compose HeroUI Select, Dropdown, Modal, Tabs, Card, Table, ProgressBar, Checkbox, Avatar, and Toast using their documented anatomy.
- Let the library own control appearance, keyboard interaction, focus indicators, and overlay behavior. Use Tailwind for application layout and responsive sizing.

- Keep UI state in Preact Signals in the owning feature/page. Keep domain logic and backend calls independent of UI.

- Retain custom components only for application-specific behavior or unsupported functionality, such as interactive d3 charts and the assistant conversation runtime. Compose their ordinary controls from HeroUI.
- Preserve existing navigation, form validation, loading/error states, and action behavior.

## Bicycle race platform PoC

This section specifies the product interface for the one-day bicycle race journeys in [PRODUCTS.md](../PRODUCTS.md), [docs/api.md](../docs/api.md), and [ARCHITECTURE.md](../ARCHITECTURE.md). Follow [AGENTS.md](AGENTS.md) for implementation boundaries. The [wireframes](WIREFRAMES.md) illustrate the screens and their responsive variants. Examples use fictional data.

### Visual direction and information hierarchy

The platform is a compact race calendar and administration workspace. Give priority to Edition names, year, local race dates, registration deadlines, Team names, positions and elapsed times. Use whitespace, aligned numeric columns, recognizable status text and restrained accents to establish the sporting identity. A consistent text wordmark, “Bicycle Race”, leads to the public calendar. Use the default HeroUI typography and theme, with tabular numerals for results, times and counts. Use one h1 per page, h2 for sections, and body-sized labels for metadata. Allow long names and route text to wrap; preserve route line breaks as plain text.

| Purpose | HeroUI / Tailwind treatment |
| --- | --- |
| Shell and panels | background page, surface cards, border dividers, foreground text, surface-secondary for grouped read-only fields |
| Primary actions | accent Button, one principal action per section, secondary/default buttons for alternatives |
| Statuses | Chip with explicit label: Draft (muted/default), Planned (accent), Confirmed (default), Completed (success), Cancelled (danger) |
| Entries | Participating (success), Withdrawn (muted/default), Disqualified (danger); separate text for Frozen details |
| Feedback | success for saved, warning for approaching/closed deadline and insufficient Teams, danger for failure; persistent inline text for actionable errors |
| Readable sporting data | Table with column headings, end-aligned position and duration, left-aligned names, DNF written as “Did not finish” with unavailable position/time shown as an em dash |
| Controls | HeroUI Button, Input, TextArea, Select, Checkbox, RadioGroup, Card, Table, Modal, Tabs, Skeleton, ProgressBar, Toast and Label; use native file input with visible label and a selected-file summary |

Use semantic colors in both themes; retain the system preference and live theme updates from the existing theme guidance. Keep the same hierarchy and contrast in dark mode, including overlays, focus rings, links and disabled controls. No custom palette or font is required.

### Responsive shell and navigation

Use a header with brand, public Editions link, role links, user name/role and Sign out. On narrow screens keep brand and a labelled navigation menu in the header; the menu holds the same links in the same order. Show the active link with text/underline or surface treatment and aria-current. A skip link leads to main. Use a centred max-w-6xl content area with 16px mobile, 24px tablet and 32px desktop gutters, 8–16px within groups and 24–32px between sections. Parent compositions own external spacing.

- Phone (<640px): single column, full-width forms and primary actions, status beneath or beside wrapping heading, list cards for management and participation. Results remain a labelled table in a contained horizontal scroll region if required. Modal content fits the viewport, scrolls internally and keeps actions visible.
- Tablet (640–1023px): horizontal header when room permits, two-column card grids and forms for logically paired fields. Details and action panel stack until enough width is available.
- Desktop (≥1024px): full header, two-column detail/editor layout (main content approximately two thirds and action/status panel one third), lists in tables or a three-column calendar grid. Keep long forms readable with max-w-2xl. No hover-only controls.
- Use a minimum 44px target for primary touch actions, including menu and row actions. Preserve reading/tab order when columns stack. At 320 CSS px and 200% text zoom, all forms and navigation reflow; only intrinsically tabular content may scroll horizontally within its own region.

| Audience | Navigation order | Landing after sign-in without a return destination |
| --- | --- | --- |
| Anonymous | Editions, Sign in, Create account | Editions |
| Organiser | Editions, My Editions, Organisers, account/Sign out | My Editions |
| Team Lead | Editions, My entries, Teams, Riders, account/Sign out | My entries |

### Route and access plan

Browser paths below are SPA routes, independent of API paths. IDs are canonical UUIDs. Use ordinary links for navigation and direct-load support. Resolve current session before protected content or owner actions appear; retain a loading shell while checking. A public page works without a session. An authenticated user may browse the same public pages as a visitor.

| Browser route | Audience and layout | Main actions / destination |
| --- | --- | --- |
| /, /editions | Everyone, calendar (root leads to Editions) | Open Edition; filter by status, switch to Completed for results discovery |
| /editions/:editionId | Everyone for published records, owner also for private | Setup PDF; results section for completed; Team Lead register or view own entries; owner link to management |
| /sign-in, /sign-up | Anonymous, centred form | Sign in / create account; link between forms |
| /organiser/editions | Organiser, owned list | New draft, open owned Edition, public link when published |
| /organiser/editions/new | Organiser, short form | Create draft then open its management page |
| /organiser/editions/:editionId | Owning Organiser, setup/participation/results sections | Save draft, publish, cancel, manage results, complete, inspect entries |
| /organiser/identities | Organiser, name list | Create responsible Organiser, return to draft |
| /lead/teams | Team Lead, owned list | Create Team, open Team |
| /lead/teams/:teamId | Owning Lead, profile and roster | Rename Team, associate owned Rider, open Rider |
| /lead/riders | Team Lead, owned list | Create Rider, open Rider |
| /lead/riders/:riderId | Owning Lead, profile | Rename Rider |
| /lead/entries | Team Lead, entry list | Browse Editions, open entry |
| /lead/entries/:entryId | Owning Lead, Edition and selected Riders | Edit selection, withdraw, re-enter |
| /editions/:editionId/register | Team Lead, selection form | Choose Team and Riders, register; existing entry routes to entry detail |

Wrong role on a protected route shows a forbidden page with a link to the user's home. Unauthenticated protected navigation goes to Sign in with an internal return destination. On success recheck the target role and ownership, then navigate there or to the role landing. Never expose private content before checks resolve. Unknown and inaccessible private Edition URLs share “Edition unavailable” with a link back. Owner-only management validates the Edition's owner_user_identifier before exposing controls. For entry/profile authorization rely on protected reads. Unknown routes show “Page unavailable”.

### Screen specifications and endpoint mapping

All API paths in the following sections are relative to /api/v1. The contract uses JSON data/status or error/status, except for PDF responses and 204. Merge PATCH requests use application/merge-patch+json. Use server-provided identifiers, metadata and lifecycle states, preserve default collection ordering, and refresh affected reads after successful mutations. Local filters operate on the full permitted collection. Screen IDs refer to the wireframes.

#### A. Public discovery

| Screen / action | API | Content, interaction and outcome |
| --- | --- | --- |
| A1 Calendar | GET /editions | Cards with name, edition/year, One-day race, responsible Organiser, local date/time zone, status and registration deadline. All statuses visible by default; optional local status filter. Open details by name. Empty calendar says “No published Editions yet”; empty filter offers Clear filter. |
| A2 Edition detail | GET /editions/{edition_identifier} | Heading and status, schedule, Organiser, registration date/time, Team and Rider limits, route text, setup document card. Cancelled shows prominent final notice. No public entry roster, account details or capacity count is supplied by this API. |
| A2 Setup download | GET /editions/{edition_identifier}/setup-document | Display filename, PDF and size, Download setup PDF. Use metadata href, authenticated same-origin download as appropriate. |
| A2 Results section | GET /races/{race_identifier}/results | Only request in public context when completed. Present ordered Team results from items and shared document together; no results yet notice for planned/confirmed; cancelled notice says results will not be published. Completed empty items: “No participating Team results” with PDF still available. |
| A2 Results download | GET /races/{race_identifier}/results-document | Download shared results PDF from metadata. |
| A2 Lead action | GET /me/entries | Match entries by Edition and Team IDs. Show existing entries with status and links. Register a Team is available for planned Edition before deadline; anonymous sees Sign in to register, sign-up linked on sign-in. Other roles have browsing only unless owner. |

Display scheduled start/end in the Edition local time zone with named IANA zone and offsets as needed; print deadline explicitly in UTC, including date and time. Show lifecycle text “Registration open”, “Registration closed”, “Results published” or “Cancelled” with corresponding status. No live-race timer or map. Use completed results section on detail as the public results destination.

#### B. Account access

| Screen / action | API | Interaction |
| --- | --- | --- |
| B1 Create account | POST /users | Name, email, password, role radio (Organiser or Team Lead). Helper text describes each role's capabilities. Name and email trimmed, email normalized to lowercase, valid syntax; password nonempty and preserved exactly. Required labels. On 201 show “Account created. Sign in to continue.” and navigate to Sign in with email prefilled in memory, no password carried forward. |
| B2 Sign in | POST /sessions | Email/password, generic invalid-credentials message, link to Create account and return to Editions. On 201 use returned user summary and navigate. |
| Shell session restore | GET /sessions/current | On entry/refresh load summary; 401 means anonymous. Network/5xx provides retry and avoids showing signed-in controls until resolved. |
| Shell Sign out | DELETE /sessions/current | On 204 clear private data and navigate to public Editions. On failure keep current session presentation and offer retry. |

Password input uses autocomplete new-password or current-password; email uses email autocomplete. Allow password managers and paste. Show 429 “Too many sign-in attempts. Try again shortly.” No countdown derived from an unavailable retry timestamp. No third-party login or role switch. Cookie authentication stays same-origin, with no JavaScript token handling. Include README-provided fictional demo credentials in sign-in help when available.

#### C. Organiser workflow

| Screen / action | API | Interaction |
| --- | --- | --- |
| C1 My Editions | GET /me/editions | Owned list including drafts without dates and private cancellations. Show name/year (if supplied), date or “Schedule not set”, status and Manage. New draft leads to C2. |
| C2 New draft | POST /editions | Name + required PDF only, multipart name and setup_document. Create draft then navigate C3. Race, one_day, owner and draft status assigned by server. |
| C3 Setup read / edit | GET /editions/{edition_identifier}; GET /me/organisers; PATCH /editions/{edition_identifier} | Draft form sections: name/year, responsible identity select, start/end local date/time + IANA zone, route text, min/max Teams and min/max selected Riders per Team. Save draft sends only intended fields; optional cleared fields use null. Name and PDF remain mandatory. Read-only definition list after publication or cancellation. |
| C4 Responsible identities | GET /me/organisers; POST /organisers | Name-only create form, list owned identities. From C3 allow creating inline in a dialog composed by the page, select returned identity and preserve unsaved setup. Separate account identity from responsible Organiser. |
| C3 Setup PDF | GET /editions/{edition_identifier}/setup-document; PUT /editions/{edition_identifier}/setup-document | Download always for owner; draft-only replace using one multipart file. Refresh metadata after success. |
| C3 Publish | PATCH /editions/{edition_identifier} | Save draft values first, review checklist, confirm via dialog, submit only {"status":"planned"}. On success show locked setup and public link. |
| C3 Cancel | PATCH /editions/{edition_identifier} | Confirm cancellation of any nonfinal Edition with visibility consequence (private stays private, previously public stays public); send only {"status":"cancelled"}. Show immutable cancelled state. |
| C5 Participation | GET /editions/{edition_identifier}/entries; GET /entries/{entry_identifier} | Owner table with Edition-specific Team name, participating/withdrawn/disqualified, selected count, frozen details. Expand/open detail for selected Rider names and conflict strings. No entry mutation. Count participating only; show count vs min/max and warn below minimum without blocking confirmation or completion. |

Draft editor validates supplied fields while permitting incomplete saves. Year and all limits are positive integers; minimum ≤ maximum in both pairs; name and route text trimmed and nonempty when required. Schedule uses explicit offset RFC 3339 values consistent with the named zone. Provide local date/time fields and named time zone selector, reject nonexistent DST times and offer explicit offset choices for ambiguous times. Require end strictly later than start, same local calendar date. Display server deadline when computable and latest publication instant (deadline minus seven elapsed days). E.g. local 20 July 2027 gives 6 July 00:00 UTC deadline and 29 June 00:00 UTC publication cutoff. Deadline is derived from local calendar date minus 14 days at 00:00 UTC. Publication is available at exactly seven days remaining; draft saving has no time cutoff.

Publication checklist lists missing/invalid fields, the setup PDF, schedule and cutoff. Disable Publish with visible reason while incomplete or unsaved, allow Save draft, re-read and then publish. Confirm copy: “Publish this Edition? It becomes public, registration opens, and setup and setup PDF become permanent.” Cancellation copy: “Cancel [Edition]? This is permanent. Registration and results preparation will close.” Include public/private visibility and unpublished results consequences. No automatic cancellation below the Team minimum and no manual Confirm button.

#### D. Team Lead profiles and rosters

| Screen / action | API | Interaction |
| --- | --- | --- |
| D1 Teams | GET /me/teams; POST /teams | List owned names, Create Team opens name-only dialog. Empty state offers Create Team. On success open new Team. |
| D2 Team detail | GET /teams/{team_identifier}; PATCH /teams/{team_identifier} | Show current name, edit name and Save, link to roster and entry list. |
| D2 Roster | GET /teams/{team_identifier}/roster-memberships; GET /me/riders; PUT /teams/{team_identifier}/roster-memberships/{rider_identifier} | Show full roster separately from Edition selections. Add Rider opens owned Rider picker, marks existing associations and excludes them from selectable list. PUT has no body, repeat association is safe. On success refresh roster; empty owned Riders provides Create Rider link. |
| D3 Riders | GET /me/riders; POST /riders | Owned name list and Create Rider name-only dialog. |
| D4 Rider detail | GET /riders/{rider_identifier}; PATCH /riders/{rider_identifier} | Rename Rider and Save, return to Riders. |

Names must be trimmed and nonempty. Use resource UUIDs for every action and list identity; identical names remain independently selectable. One Rider may be in multiple owned rosters. Profile edits remain available independently of Edition status. Explain on edit that linked entry names update only before registration deadline and while nonfinal. No deletion, roster removal, transfer or cross-lead search endpoints exist. Association leaves any existing Edition selection unchanged.

#### E. Registration and entry management

| Screen / action | API | Interaction |
| --- | --- | --- |
| E1 Register | GET /editions/{edition_identifier}; GET /me/teams; GET /me/entries; GET /teams/{team_identifier}/roster-memberships | Display schedule, UTC deadline, limits; choose owned Team, then select from its roster using labelled checkboxes and count “3 selected · 3–6 required”. On Team change clear previous selections. Existing entry link replaces registration for that Team. No Teams/insufficient roster: link to Teams and Riders. |
| E1 Register submit | POST /editions/{edition_identifier}/entries | Review Team and selected Riders, submit team_identifier and distinct selected_rider_identifiers; 201 immediately accepted, navigate existing-entry detail with success. |
| E2 My entries | GET /me/entries; GET /editions/{edition_identifier} for linked Edition context | List Edition name/date/status, historical Team name, entry status, selected count, frozen label; open E3. Empty state links to calendar. |
| E3 Entry detail | GET /entries/{entry_identifier}; GET /editions/{edition_identifier} | Display Edition context, historical Team and selected Rider names from entry, details_frozen, scheduling_conflicts (inline warning when nonempty). Link to public Edition and current Team profile separately. |
| E3 Edit selection | GET /teams/{team_identifier}/roster-memberships; PUT /entries/{entry_identifier}/selection | Preselect current Rider IDs, show full roster and limits, save replacement selected_rider_identifiers, refresh entry. |
| E3 Withdraw | PATCH /entries/{entry_identifier} | Confirm effect, send {"status":"withdraw"}. Render returned withdraw/disqualified status; active place released, Team/other entries unaffected. |
| E3 Re-enter | GET /teams/{team_identifier}/roster-memberships; PATCH /entries/{entry_identifier} | Start from prior selection intersected with current roster; allow changes, confirm re-entry, send status participating and selected_rider_identifiers. On success same entry ID, refresh. |

Selection must be within Edition min/max, contain distinct owned roster Rider IDs. Capacity and overlaps validated atomically by server: overlapping or touching intervals and selection through another Team in same Edition are conflicts. Show returned cause on form, preserve chosen Riders for correction; no conflict checks on unselected roster members or name matching. Withdrawn/disqualified and cancelled participation does not reserve Riders or capacity. Current alert strings are fetched on navigation, explicit refresh and entry-affecting changes; replace list entirely so resolved alerts disappear. Duplicate POST 409 leads to refetched My entries and existing entry link. Capacity failure stays on selection with message and retry after reviewing current state; a released place is never reserved for re-entry.

Withdrawal confirmation before/at deadline: “Withdraw [Team] from [Edition]? Its place will be released. Re-entry is subject to availability before registration closes.” Strictly after deadline and before start: “Withdraw [Team]? Late withdrawal disqualifies this entry. Re-entry is unavailable.” Since time may advance during dialog, re-evaluate on confirmation and refresh on rejection; server outcome governs. At/after start or final Edition display closed reason. Frozen names remain rendered from entry DTO, even if profile name changes. A cancelled Edition freezes details immediately.

#### F. Results preparation and completion

| Screen / action | API | Interaction |
| --- | --- | --- |
| F1 Preparation | GET /editions/{edition_identifier}/entries; GET /races/{race_identifier}/results | Join by entry_identifier, show participating rows including missing results, separate inactive entries from eligible rows. Owner view shows “Unpublished” and checklist from completion_requirements. |
| F2 Record/Edit result | GET /races/{race_identifier}/results/{entry_identifier} (existing result); PUT /races/{race_identifier}/results/{entry_identifier} | Select Finished or Did not finish. Finished fields position and elapsed hours/minutes/seconds; position positive integer, minutes/seconds 0–59, total strictly positive. Hours nonnegative whole digits, unrestricted. Convert total to decimal digit string without Number precision loss, format back HH:MM:SS with hours growing as needed. DNF clears and omits position/duration. Save result and refresh collection/checklist. |
| F1 Results PDF | GET /races/{race_identifier}/results-document; PUT /races/{race_identifier}/results-document | Upload/replace one shared PDF after start. Download once metadata present, refresh preparation after success. |
| F1 Complete | PATCH /editions/{edition_identifier} | Checklist: start passed, all participating entries recorded, shared PDF present. Use can_complete from server and refresh before confirmation. Confirm then send only {"status":"completed"}. On success refetch Edition and results, read-only and public link. |

Missing results are identified by missing_result_entry_identifiers; show count and specific Team rows with Record result controls, a recorded row can be corrected before final state. Preserve ties, gaps and API ordering for published results; no duration/position correlation validation. A DNF has no numeric result. Scheduled end need not have passed, minimum Team count is advisory. A zero-participant Edition can complete if backend prerequisites hold. Completion confirmation: “Complete [Edition] and publish all Team results and the shared PDF? The Edition becomes permanent.” If rejected, keep existing results and document, refresh checklist and show exact cause. Cancelled preparation remains owner-only and read-only; never link it publicly.

### Lifecycle and action matrix

Server decisions use time after transactional locks. Display server status and exact timestamps, derive helpful availability from known data/time, refresh at deadline/start boundaries, on route entry, when returning to a visible tab and after mutations. Re-fetch on 409 and retain unsaved input as appropriate. Client clock is a presentation hint; server response is authoritative. Do not let a UI timer assert successful state transition.

| Edition / timing | Owner | Owning Team Lead | Public |
| --- | --- | --- | --- |
| Draft, any time | Edit setup/PDF, publish if eligible, cancel | Unavailable | Unavailable |
| Planned, before deadline | Read locked setup, inspect entries, cancel | Register, replace participating selection, withdraw, re-enter withdrawn | Setup and schedule |
| Confirmed, exactly deadline | Read locked setup, inspect, cancel | Withdraw participating only (normal withdrawal) | Setup, registration closed |
| Confirmed, after deadline and before start | Inspect, cancel | Withdraw participating only (disqualified) | Setup |
| Exactly scheduled start | Inspect, cancel | Read only | Setup |
| Strictly after start, nonfinal | Prepare/correct participating results, manage shared PDF, complete if eligible, cancel | Read only | Setup, results pending |
| Completed | Read only | Read only | Setup, results and shared PDF |
| Cancelled | Read only, prepared results private | Read existing entry only | Setup if previously published; no results |

Hide controls for roles without authority. For owners, show the reason alongside disabled actions where availability can change (publication prerequisites, deadline, result readiness). Final pages replace toolbars with read-only status text. Team Lead re-entry/selection additionally depends on entry status: participating permits selection/withdrawal as above, withdrawn permits re-entry strictly before deadline, disqualified is always read-only. Public discovery uses published projection; private cancellation appears only in owner list.

### PDF interaction pattern

Show accepted type “PDF, up to 10 MiB (10,485,760 bytes)” beside input. Use file name and byte size summary, choose another file before submission, validate one nonempty PDF and byte limit, with server format validation authoritative. Accept the exact limit. Draft create multipart uses setup_document plus name; replacements use file only. Upload button becomes “Uploading…” with progress indicator (indeterminate if length unknown); prevent duplicate submission. Preserve old document until success and show its name/download while replacement pending. On error keep current saved metadata, selected file if safe and provide retry. On successful upload clear picker and display new metadata with success feedback. Download action reads same-origin protected endpoint, handles non-200 JSON errors before offering attachment, uses safe filename and releases any temporary object URL. Never cache private resources in shared storage. No document preview, direct storage URL, content verification or per-Team PDF.

### Interaction states and accessibility

| State | Presentation / recovery |
| --- | --- |
| Initial loading | Skeleton matching list/form geometry with accessible busy status, avoid false empty state. Only show actions after permissions/data resolve. |
| Mutation pending | Keep form visible and entered values, disable submit and conflicting operations, label progress. No optimistic lifecycle/entry changes. |
| Empty | Domain-specific message and next action as in screen specs; results with zero participants remain distinct from unpublished. |
| Validation | Persistent label, help text, inline field error with aria-describedby and aria-invalid. On submit focus first invalid field or error summary linked to fields. Preserve draft values and selected IDs. Server error without field attribution appears in form-level alert. |
| 400 / 422 | Show actionable validation/request error and correct input; no invented field mapping from the API error string. |
| 401 | Generic invalid login on sign-in; elsewhere clear private session state and route to sign-in for protected work; keep public page usable. Never persist private form values or passwords in return URL. |
| 403 / 404 | Forbidden screen for explicit role/ownership denial; unavailable screen for absent/private resources. No leak of resource names from inaccessible reads. |
| 409 | Show server cause, refresh relevant record/list/requirements, preserve compatible form fields and update availability; no automatic retry of mutation. |
| 413 / 415 | File too large / PDF or media type rejected; provide reselect action and retain current saved file. |
| 429 | Sign-in throttled message and later retry. |
| 500 / 503 / network | Inline failure and Retry for reads. For ambiguous write outcome, read current resource/list before offering retry, especially creation/registration. Download failure has retry, no broken attachment. |
| Success | Inline status or polite Toast and updated canonical data. Toast never the only representation of meaningful state. |
| Unsaved edits | Cancel resets form to saved values; navigating away with changes prompts Discard changes / Keep editing. Successful save clears dirty state. |

Confirm destructive/final lifecycle actions with a HeroUI Modal named for the action and Edition/Team. Include consequence text, Cancel and explicit Publish Edition, Cancel Edition, Complete Edition, Withdraw Team or Re-enter Team button. Initial focus on Cancel, trap focus, Escape dismisses before submit, return focus to trigger on dismissal. While saving, avoid duplicate actions and announce pending. On success focus the updated page heading/status if the trigger disappears; on rejection keep dialog open with error or close to the refreshed screen when the action is no longer available. Ordinary save/create/selection operations use explicit submit and review within their forms.

Keyboard and assistive technology requirements: use semantic landmark/nav/main/form/table structures, visible focus rings in both themes, native links for routes, buttons for commands. Tab follows visual reading order; Enter submits valid forms and activates links, Space toggles selection, HeroUI supplies menu/select/tab arrow navigation and Escape handling. Avoid nested interactive controls in cards and table rows. Icon-only buttons require accessible names; use text labels for primary actions. Announce selection counts, error/status and completed async actions through appropriate polite live regions or alerts without repeated announcements. Move focus to h1 on SPA route changes, preserve focus on background refresh. Use table captions, scoped headers, accessible names for contained scroll areas and per-row actions including Team name. Meet WCAG AA text contrast (4.5:1 normal, 3:1 large) and 3:1 control/focus contrast; status conveyed by text in addition to color. Respect reduced-motion preference, avoid animated countdowns and autoplay.

### Implementation handoff and review coverage

Follow four layers: pages compose shell and route access, features own screen forms, filters, selection, dialogs and pending/error signals, state owns API DTOs, domain validation/transformation and resources/actions using the module structure in AGENTS.md, components contain shared presentation only. Use Preact Signals and HeroUI directly, no extra UI dependencies. State domain helpers include exact precision duration and schedule conversion, status/lifecycle checks, entry selection validation and PDF constraints; backend guards remain mandatory. Keep auth credentials and transient form state local, private data scoped to session, and clear it on session loss. Use existing API configuration and response conventions.

The subsequent frontend work should use the following review checklist against the existing scenarios; the named feature files are backend HTTP acceptance coverage. These are design review cases, with future browser verification and state tests only as permitted by AGENTS.md.

| Journey / scenario file | Design review and future walkthrough |
| --- | --- |
| account_access.feature | Both roles register/sign in, role nav restore/sign out, invalid/expired session, duplicate email, throttling and forbidden access B |
| private_draft_editions.feature | Name/PDF creation even after proposed deadlines, private owner read, incomplete editor and wrong owner C |
| edition_publication.feature | All required fields, timezone/DST, same-day schedule, exact cutoff, locked setup and separate transition C |
| edition_cancellation.feature | Draft vs published privacy, final immutable views, private prepared results, advisory minimum C/A/F |
| team_lead_rosters.feature | Create/rename, association to multiple Teams, duplicate association, current roster distinct from selection D/E |
| team_registration.feature | Limits, capacity race, duplicate entry, correct ownership, deadline closure and immediate success E |
| registration_deadline.feature | UTC deadline, automatic confirmation, frozen entry names vs editable profiles C/D/E |
| rider_scheduling.feature | Same-ID conflicts including touching intervals, selection-only, current alert clearance, safe error copy E |
| team_withdrawal.feature | Normal/late boundaries, released capacity, same ID re-entry, final-state and start restrictions E |
| team_results.feature | Strict post-start, positive arbitrary precision durations, DNF omission, ties/gaps, corrections and privacy F |
| supporting_documents.feature | Multipart names, exact byte boundary, non-PDF, replacement failure, download visibility C/A/F |
| edition_completion.feature | All prerequisites, before end, explicit atomic publication, final read-only F/A |

Review each wireframe group at 320, 768 and 1440 CSS px in light and dark with keyboard only, plus zoom and long content. Inspect every applicable action against the lifecycle matrix and endpoint table. During implementation, run the configured frontend gates and manually verify HeroUI/Preact compatibility, focus, uploads and the end-to-end account-to-public-results journey. This change supplies design specifications only.
