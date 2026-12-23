# Bicycle race platform — initial PoC product specification

## 1. Purpose and scope

The platform shall support one-day bicycle race Editions, Team participation, and publication of Team Results.

The PoC shall support the following journey:
1. Organisers and Team Leads sign up and sign in.
2. An Organiser creates and edits a private draft Edition.
3. The Organiser publishes the Edition as planned.
4. Team Leads create Teams and Rider profiles and register selected Riders for the Edition.
5. Registration closes and the system confirms the Edition.
6. Racing takes place outside the platform.
7. The Organiser manually records Team Results and uploads the shared results document.
8. The Organiser completes the Edition, publishing its results.

This task defines product requirements. Technical architecture and application implementation are outside its scope.

Demonstration data shall be fictional and coherent, using meaningful names and values such as John Doe, Jane Doe, and Tour Sky 2026. Lorem ipsum shall not be used as domain data. Real participants and live real-world Editions are not required.

The attached “Bicycle Race Platform - Take-Home Task.pdf” is reference material. It shall not expand the functionality defined in this specification.

## 2. Domain definitions

| Concept | Definition |
|---|---|
| Edition | A specific occurrence/year of a competition. Its type is one_day. |
| Race | The individual competition within an Edition. Each Edition contains exactly one Race. |
| Organiser | The individual or organisation responsible for an Edition. The responsible Organiser and its owning user account are distinct concepts. |
| Team Lead | A user who creates Teams and Rider profiles and manages Team participation. |
| Team roster | Rider records associated with a Team, independently of selection for an Edition. |
| Edition Team Entry | A Team's participation in one Edition, including its selected Riders, participation status, and Edition-specific Team/Rider details. |
| Team Result | A Team's recorded outcome: a finishing position and elapsed duration, or did_not_finish. |
| Supporting document | A PDF used as Edition setup documentation or as the shared Race results document. |

Results shall be recorded per Team. Individual Rider results shall not be recorded.

Routes shall be informational free text supplied by the Organiser. The platform shall not validate route data or require structured geometry, mapping, distance, start/finish locations, or an external route link.

## 3. Accounts, access, and ownership

Each account shall have exactly one role: Organiser or Team Lead. Sign-in shall use email and password.

| Record | Required profile inputs |
|---|---|
| User account | Name, email, password, and exactly one role. |
| Organiser | Name. |
| Team | Name. |
| Rider | Name. |

Additional contact information, Rider licence identifiers, date of birth, and nationality shall not be mandatory.

| Role / audience | Capabilities |
|---|---|
| Organiser | Create private draft Editions; edit owned drafts; publish owned drafts as planned; cancel owned non-final Editions; enter results and complete owned Editions when permitted. |
| Team Lead | Create Teams and Rider profiles; maintain owned Rider information; associate owned Riders with Teams; select Riders for entries; register, withdraw, and re-enter Teams under the participation rules. |
| Public visitor | View published Edition information and setup documents without signing in; view Team Results and the shared results document only after completion. |

Accounts and Team entries shall be accepted immediately without manual approval. Ownership, deadlines, participation limits, and scheduling checks shall still apply.

Only Organisers shall create Editions. Only the owning Organiser shall edit a draft, publish it, manage its documents/results, or change its status.

Each Edition shall have one responsible Organiser. Co-organiser management and additional authenticated roles shall not be required.

### Rider ownership and identity

Each Rider record shall belong exclusively to the Team Lead who created it. Only that Team Lead shall edit or select the record for their Teams. Other Team Leads shall not reuse, select, or edit it.

Rider records owned by different Team Leads shall represent different Riders in the platform, even if their information is identical or they describe the same real-world person.

The platform shall not match, merge, share, or deduplicate Riders across Team Leads.

A Rider record may belong to multiple Team rosters managed by its owning Team Lead. Scheduling checks shall use that Rider record across the Team Lead's relevant entries, rather than compare personal information across leads.

## 4. Edition information

A published Edition shall include:
- Name and edition/year.
- Type: one_day.
- Responsible Organiser and owning Organiser user.
- Scheduled start and end dates/times.
- Edition local time zone.
- Status.
- One setup PDF.
- Minimum and maximum participating Teams.
- Minimum and maximum selected Riders per Team.
- Informational route text for its Race.

### Draft creation and publication completeness

Draft creation shall require the Edition name and one setup PDF. The owning Organiser association, draft status, and one_day type shall apply to the draft.

Other setup information may remain incomplete while the Edition is draft. Before publication as planned, all Edition setup fields listed above shall be complete, including edition/year, responsible Organiser, scheduled start/end, local time zone, route text, and all four participation limits.

Publication shall be rejected when required setup information is missing or invalid, or when the publication timing rule is not satisfied.

### Schedule validation

The scheduled end shall be strictly after the scheduled start. Both shall fall on the same calendar date in the Edition's local time zone. Equal start/end times and schedules crossing local midnight shall be rejected.

For example, 09:00–18:00 on one local date is valid; 22:00–02:00 on the following local date is invalid.

The Organiser shall specify all four participation limits for each Edition before publication. Limits shall not be fixed globally.

Insufficient Team participation shall not automatically cancel an Edition or prevent its automatic confirmation. The Organiser shall decide whether to cancel. External Organiser criteria shall remain outside platform assessment.

Detailed federation/category-specific rules for prescribed Team selections and minimum starters shall not be required.

## 5. Publication and registration deadlines

The registration deadline shall be calculated as follows:
1. Determine the scheduled start's calendar date in the Edition's local time zone.
2. Subtract 14 calendar days.
3. Use 00:00 UTC on the resulting date as the deadline instant.

The deadline shall not be calculated as 336 elapsed hours before the scheduled start.

Draft creation shall not be restricted by the publication or registration deadline. A draft shall remain a private record until explicitly published.

To transition from draft to planned, the Edition shall leave at least seven full days before the registration deadline:
- Exactly seven days remaining shall be accepted.
- Less than seven days remaining shall be rejected.
- The seven-day interval shall be measured before the fixed registration-deadline instant.

Example for an Edition with a local start date of 20 July, regardless of start time:
- Registration deadline: 6 July at 00:00 UTC.
- Latest permitted publication: 29 June at 00:00 UTC.

Registration, re-entry, and Rider-selection changes shall be rejected at or after the registration deadline.

At the deadline:
- The system shall transition a non-cancelled planned Edition to confirmed.
- Registration and Rider-selection changes shall close.
- Edition-specific Team/Rider details shall freeze.
- Normal withdrawal shall remain permitted exactly at the deadline; strictly later withdrawal shall use the late-withdrawal rule.

Withdrawal shall close at the scheduled start instant. Results submission and completion shall be permitted after the scheduled start, subject to their other prerequisites.

## 6. Edition lifecycle and immutability

| Status | Visibility | Behaviour |
|---|---|---|
| draft | Private to the owning Organiser. | The Organiser may edit all Edition setup information, schedule, participation limits, route text, and setup document. Teams shall not discover or register for the Edition. |
| planned | Public Edition information and setup document. | Explicit publication by the owning Organiser. Edition setup shall be immutable. Teams may register within the registration window. The Organiser may cancel. |
| confirmed | Public Edition information and setup document. | Applied automatically at the registration deadline. Teams shall not register or change selections. The Organiser may cancel and, after the scheduled start, submit results and complete the Edition. |
| completed | Public Edition information, setup document, Team Results, and shared results document. | Final and immutable. |
| cancelled | Public if the Edition was published; private drafts shall not become public merely through cancellation. | Final and immutable. |

Publication shall require an explicit transition from draft to planned. The system shall not assess the Organiser's external sporting acceptance criteria or add a manual Team-entry approval workflow.

After publication:
- The Organiser shall not edit Edition setup information, schedule, participation limits, route text, or setup documentation.
- The Edition shall not return to draft or planned from confirmed.
- Registration shall not reopen.
- Changes requiring different published setup shall require cancellation and creation of another Edition.
- The Organiser shall retain cancellation, permitted lifecycle transitions, and post-start Team Result/results-document management until a final state.

Results and their document shall remain unpublished while being prepared. Completion shall require an explicit action.

Completed and cancelled Editions shall not be edited, corrected, reopened, reactivated, or have documents replaced.

## 7. Team registration, re-entry, and historical details

A Team Lead shall create Teams and Rider profiles and select Riders from a Team's roster for an Edition.

The full roster and the Edition-specific selection shall be distinct.

Each Team shall have at most one active entry per Edition. Withdrawal and re-entry shall update the same entry:
- participating: active participation.
- withdraw: normal withdrawal.
- disqualified: late withdrawal.

Re-entry shall change withdraw to participating only before the registration deadline and only when capacity, Rider-selection limits, and scheduling checks succeed.

Withdrawal shall release the active participation place. Re-entry shall not guarantee that the released place remains available.

Team registration shall validate the Edition's maximum Team capacity and minimum/maximum selected Riders per Team. The minimum overall Team count shall remain an Organiser decision rather than an automatic registration or confirmation gate.

### Profile updates and freezing

Team/Rider profile updates shall flow into an Edition entry until the registration deadline.

At the deadline, the selected Riders and Edition-specific Team/Rider details shall freeze. Subsequent profile edits shall not alter those frozen records.

The freeze shall apply to the Edition record, not prohibit maintaining Team/Rider profiles for other Editions.

### Withdrawal

| Time | Entry outcome |
|---|---|
| Before or exactly at the registration deadline | Status becomes withdraw. |
| Strictly after the deadline and before scheduled start | Status becomes disqualified. Withdrawal remains permitted. |
| At or after scheduled start | Withdrawal is prohibited. |

After the registration deadline, withdrawal shall be the Team Lead's only participation-changing action for that Edition.

Withdrawal/disqualification shall affect only the Edition Team Entry. It shall not delete the Team or change its entries in other Editions.

## 8. Rider scheduling checks

Scheduling checks shall apply only to selected Rider records, not unselected roster members.

For the same Rider record, participation through different Teams shall be rejected when schedules conflict. This rule shall also apply to selecting that Rider through two Teams in the same Edition.

Time intervals shall conflict if they share any instant, including a common end/start boundary.

| First Edition ends | Second Edition starts | Same Rider in both |
|---|---|---|
| 12:00 | 12:00 | Prohibited. |
| 11:59 | 12:00 | Permitted. |

Withdrawn entries, disqualified entries, and cancelled Editions shall be excluded from scheduling-conflict checks.

The platform shall not compare duplicate Rider profiles across Team Leads. No travel-time buffer shall be required.

Any scheduling-conflict alert shall clear automatically when its conflict is resolved. Published schedules shall be immutable; schedule-change-driven alert generation and email notifications shall not be required.

## 9. Team results and validation

Racing, timing, and determination of sporting results shall take place outside the platform.

After the scheduled start, the owning Organiser shall manually enter Team Results and upload the shared results PDF. Results preparation shall not require waiting until the scheduled end.

| Outcome | Required fields |
|---|---|
| Finished | Positive whole-number finishing position and an externally determined duration greater than zero, expressed in whole seconds, e.g. 04:32:18. |
| did_not_finish | Outcome only; finishing position and duration shall be absent. |

Positive finishing positions shall permit gaps and ties. Positions shall not be required to be unique or consecutive.

Finishing Team durations shall be greater than zero and shall use whole seconds. Zero, negative durations, and fractional-second values shall be rejected. No product-defined upper limit shall apply to a duration.

The platform shall not validate finishing-position order against entered durations, calculate Team duration from individual Rider times, or extract authoritative results from PDFs.

### Completion prerequisites

The owning Organiser shall be permitted to mark an Edition completed only when:
1. The scheduled start instant has passed.
2. Every non-withdrawn, non-disqualified participating Team has a recorded result: either a position/duration or did_not_finish.
3. The shared results PDF is attached.

Completion shall not require the scheduled end instant to have passed.

Completion shall publish Team Results and the shared document together. Before completion, neither shall be publicly accessible.

After completion, all Edition information, results, documents, and status shall be immutable.

## 10. Supporting documents

| Document | Count | Requirement | Format | Maximum size |
|---|---|---|---|---|
| Edition setup | Exactly one. | Mandatory on Edition creation. | PDF only. | 10 MiB per file. |
| Shared Race results | Exactly one. | Mandatory for completion; associated with all Team Results for the Race. | PDF only. | 10 MiB per file. |

10 MiB shall equal 10,485,760 bytes.

Setup documents shall remain private while the Edition is draft and become public when published as planned. Setup documents shall not be replaced after publication.

The results document shall contain all Race results. Separate documents per Team or Rider shall not be required. Public access after completion shall intentionally expose all results contained in the document.

The platform shall enforce format and size restrictions without verifying sporting content, authenticity, or consistency with entered results. Uploading a document shall not constitute independent certification or federation approval.

## 11. Conceptual data model

This model defines domain concepts and relationships rather than a database schema or API. Edition setup fields may be incomplete in draft under section 4; all required setup fields shall be complete before publication.

| Entity / relationship | Information | Relationships |
|---|---|---|
| User | Name, email, password credentials, exactly one Organiser or Team Lead role. | Organiser users own Editions. Team Lead users own Rider records and manage Teams/entries. |
| Organiser | Name and identity of the responsible individual or organisation. | One responsible Organiser per Edition; one Organiser may organise multiple Editions. |
| Edition | Name, edition/year, one_day type, owning user, responsible Organiser, scheduled start/end, local time zone, draft/planned/confirmed/completed/cancelled status, publication time, registration deadline, min/max Teams, min/max Riders per Team, setup document. | Contains exactly one Race; has Edition Team Entries. |
| Race | Name, informational route text, schedule associated with its Edition. | Belongs to one Edition; has Team Results and one shared results document. |
| Team | Name, Team Lead association, roster. | Has owned Rider records through memberships; participates in Editions through entries. |
| Rider | Name and owning Team Lead. | May belong to multiple Teams managed by the same lead; distinct from identical profiles belonging to other leads. |
| Team Roster Membership | Rider-Team association. | Connects a Rider record to a Team; supports multiple memberships under the same Team Lead. |
| Edition Team Entry | Edition, Team, representative, selected Rider records, participating/withdraw/disqualified status, Edition-specific Team/Rider details, frozen state. | One Team's entry in one Edition; re-entry updates the same entry; links to a Team Result when applicable. |
| Team Result | Team/entry, Race, outcome, position and duration for finishers; no position/duration for did_not_finish. | Describes one Team in one Race; associated with the shared results document. |
| Supporting document | PDF file, setup/results purpose, size, association. | One setup PDF per Edition; one shared results PDF per Race associated with all Team Results. |

Teams and Editions shall have a many-to-many relationship through Edition Team Entries. A Team's full roster shall remain distinct from selected Riders.

The Race and Edition shall have one consistent schedule and time zone for deadlines and overlap checks. Allocation of persisted schedule fields between them shall be an architecture decision.

Structured route data, actual start/finish tracking, detailed historical membership periods, and transfer workflows shall not be required.

## 12. Out of scope

The PoC shall not require:
- Multi-stage Editions, stages, or overall standings across stages.
- Individual Rider results, Team-time calculations, time gaps, points/mountains/youth classifications, or detailed sporting penalties.
- Live tracking, simulation, automated timing feeds, or racing within the platform.
- Tactical Team roles or specialist positions.
- Mandatory profile/contact fields beyond those specified.
- Cross-lead Rider sharing, identity matching, merging, or deduplication.
- Structured route authoring, mapping, route-data validation, or road-closure/permit-management workflows.
- Manual account/entry approval, Organiser verification, or federation/authority approval workflows.
- Document-content validation, authenticity checks, or independent certification.
- Editing published Edition setup, schedule, participation limits, or setup documents.
- Rescheduling, registration reopening, or schedule-change notification workflows.
- Email conflict notifications.
- Editing or reactivation of completed/cancelled Editions.
- Additional authenticated roles such as Rider, Commissaire, Media, or approval staff.

Formal approval/verification and detailed Team-time rules are reserved for later product phases.

Technical stack selection, architecture, database schema, APIs, deployment, implementation, and technical deliverables from the reference attachment are outside this product-definition task.

Real-world responsibilities unsupported by the PoC shall remain outside the platform.

## 13. Unspecified product details

The following shall not be silently assumed:
- Delegation or ownership transfer beyond the defined roles.

