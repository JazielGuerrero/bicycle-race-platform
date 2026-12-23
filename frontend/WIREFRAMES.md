# Bicycle Race PoC — screen wireframes

Companion to [DESIGN.md](DESIGN.md). These low-fidelity layout drawings are reviewable directly in Markdown. Brackets denote interactive controls, underlined concepts are represented as named links, and each screen inherits the common shell. Example values are fictional. Controls shown in a drawing assume the indicated role/state; the lifecycle matrix specifies other states.

## Shared shell and viewport treatment

```text
Desktop 1440px — authenticated Lead
┌──────────────────────────────────────────────────────────────────────────────┐
│ Bicycle Race    Editions   My entries   Teams   Riders     John Doe ▾       │
├──────────────────────────────────────────────────────────────────────────────┤
│     Breadcrumb / back link                                                  │
│     Page title                              [Primary action]                 │
│     ┌─────────────────────────────────┐  ┌────────────────────────────┐      │
│     │ Main content / form / table     │  │ Status / context / actions │      │
│     │                                 │  │                            │      │
│     └─────────────────────────────────┘  └────────────────────────────┘      │
└──────────────────────────────────────────────────────────────────────────────┘

Tablet 768px                           Phone 320–639px
┌─────────────────────────────────┐    ┌───────────────────────┐
│ Bicycle Race         [Menu ▾]   │    │ Bicycle Race [Menu ▾] │
├─────────────────────────────────┤    ├───────────────────────┤
│ Back                            │    │ Back                  │
│ Title             [Action]      │    │ Title                 │
│ ┌─────────────────────────────┐ │    │ Status                │
│ │ Main: paired fields/cards   │ │    │ [Primary action]      │
│ └─────────────────────────────┘ │    │ ┌───────────────────┐ │
│ ┌─────────────────────────────┐ │    │ │ Main: one column  │ │
│ │ Status / context / actions  │ │    │ └───────────────────┘ │
│ └─────────────────────────────┘ │    │ Status / context      │
└─────────────────────────────────┘    └───────────────────────┘
```

Menu expands downward as an accessible navigation overlay. Organiser sees
Editions / My Editions / Organisers; Lead sees Editions / My entries / Teams /
Riders; visitor sees Editions / Sign in / Create account. Authenticated menu
includes user name, role and Sign out.

Light/dark both use exactly the following surface roles. The default HeroUI
theme supplies the actual colors. Status labels and focus rings appear in both.

| Region | Light | Dark |
| --- | --- | --- |
| Shell | background, foreground | background, foreground |
| Main panels | surface, border | surface, border |
| Read-only groups | surface-secondary | surface-secondary |
| Primary action | accent | accent |
| Status / validation | semantic success, warning, danger plus text | same roles, theme-resolved |
| Focus | default visible focus ring | default visible focus ring |

## A — public Edition discovery

```text
A1 Calendar — desktop
Editions                                    [Status: All ▾]
┌────────────────────┐ ┌────────────────────┐ ┌────────────────────┐
│ Tour Sky 2027      │ │ Cedar Classic 2027 │ │ Heron Tour 2027    │
│ Planned            │ │ Confirmed          │ │ Completed          │
│ 20 Jul • Paris     │ │ One-day race       │ │ One-day race       │
│ Sky Events         │ │ Registration closed│ │ Results published  │
│ Closes 6 Jul UTC   │ │ [View Edition]     │ │ [View results]     │
│ [View Edition]     │ └────────────────────┘ └────────────────────┘
└────────────────────┘

A2 Edition detail — desktop
← Editions
Tour Sky 2027                    Planned
Sky Events · One-day race
┌─────────────────────────────────────┐ ┌─────────────────────────┐
│ Schedule                            │ │ Registration open       │
│ 20 Jul 2027, 09:00–18:00            │ │ 6 Jul 2027 · 00:00 UTC  │
│ Europe/Paris (UTC+02:00)            │ │ Teams: 2–20             │
│ Route                               │ │ Riders per Team: 3–6    │
│ Sky Square to Cedar Park            │ │ [Sign in to register]   │
│ Setup documentation                 │ │                         │
│ setup.pdf · PDF · 2 KiB [Download]  │ └─────────────────────────┘
└─────────────────────────────────────┘
Results
Results will be published when the Edition is completed.

A2 Completed results variant (same setup above)
Results                              [Download results PDF]
Position     Team                         Outcome         Duration
1            Blue Heron Cycling           Finished        04:32:18
1            Cedar Wheel Club             Finished        04:32:18
—            Sky Cycling                  Did not finish         —
```

Tablet calendar two cards per row; phone one card per row with status filter
above. A2 on tablet/phone orders heading, status/registration panel, schedule,
route, setup PDF, results. Lead sees Register a Team and existing entry links.
Cancelled replaces registration with cancellation notice. Completed displays
read-only results and PDF; a 320px table scrolls within its region when needed.

## B — Accounts

```text
B1 Create account                B2 Sign in
┌───────────────────────────┐    ┌───────────────────────────┐
│ Create account            │    │ Sign in                   │
│ Name       [           ]  │    │ Email    [              ] │
│ Email      [           ]  │    │ Password [              ] │
│ Password   [           ]  │    │ [Sign in]                 │
│ Role                      │    │ Create account            │
│ ( ) Organiser             │    │ Back to Editions          │
│     Manage race Editions  │    │ Demo account help         │
│ ( ) Team Lead             │    └───────────────────────────┘
│     Manage Teams/entries  │
│ [Create account]          │
│ Already registered? Sign in│
└───────────────────────────┘
```

Desktop/tablet centre a single form, phone takes available width. After account
creation, B2 displays success notice and prefilled email. Failed sign-in shows
generic inline error; throttling leaves form present with later retry message.

## C — Organiser setup and participation

```text
C1 My Editions                                    [New draft]
Name                  Date            Status           Action
Tour Sky 2027         20 Jul          Planned          [Manage]
Heron Road 2027       —               Draft            [Manage]
Cedar Classic 2027    25 Jul          Cancelled        [Manage]

C2 New draft                     C4 Organisers
← My Editions                    Organisers             [Create identity]
Edition name [                 ] Sky Events
Setup PDF    [Choose file]       Cedar Events
PDF · up to 10 MiB               + Name-only creation dialog
[Create draft] [Cancel]

C3 Draft management
← My Editions
Tour Sky 2027    Draft
┌────────────────────────────────────────┐ ┌─────────────────────────────┐
│ Edition setup                          │ │ Publication                 │
│ Name [Tour Sky 2027] Year [2027]        │ │ ✓ Name/year                 │
│ Organiser [Sky Events ▾] [Create]      │ │ ✓ Responsible Organiser     │
│ Time zone [Europe/Paris ▾]              │ │ ! Schedule incomplete       │
│ Date [20 Jul 2027]                     │ │ ✓ Limits and route          │
│ Start [09:00]     End [      ]         │ │ ✓ Setup PDF                 │
│ Route [Sky Square to Cedar Park     ]  │ │ Registration closes: —      │
│ Teams min [2]     max [20]             │ │ [Publish Edition disabled]  │
│ Riders min [3]    max [6]              │ │ Save completed setup first   │
│ Setup PDF: setup.pdf [Download]        │ │                             │
│ [Choose replacement] [Replace PDF]     │ │ [Cancel Edition]            │
│ [Save draft] [Discard changes]         │ └─────────────────────────────┘
└────────────────────────────────────────┘

C3 Published management
Tour Sky 2027   Confirmed                 [View public Edition]
[Setup] [Participation] [Results]
Setup locked since publication            [Cancel Edition]
Name / Year / Responsible Organiser
Schedule / Limits / Route / Setup PDF [Download]

C5 Participation (management section)
Participating Teams: 1 / 20 · Minimum 2
! Below minimum — Organiser decides whether to cancel.
Team                Entry status      Riders    Details     Action
Blue Heron Cycling  Participating     3         Frozen      [View]
Cedar Wheel Club    Withdrawn         3         Frozen      [View]
Selected Riders — Blue Heron Cycling
John Doe · Alex Doe · Robin Doe
```

Tablet tables use available width and paired fields; phone C1/C5 use cards with
each row's action at the end. C2/C4 stack; C3 phone shows title/status, editor
sections in order, save controls, then publication checklist/actions. Published
management tabs wrap or scroll accessibly, content stays in reading order.
Cancelled management replaces actions with final notice and read-only
available sections. Private cancelled draft omits public link. Dialogs use
common confirmation layout below.

## D — Teams, Riders and rosters

```text
D1 Teams             [Create Team]   D3 Riders             [Create Rider]
Blue Heron Cycling   [Open]          Alex Doe              [Open]
Cedar Wheel Club     [Open]          John Doe              [Open]

D2 Blue Heron Cycling                D4 John Doe
← Teams                              ← Riders
┌─────────────────────────────┐      Rider name [John Doe]
│ Team name [Blue Heron      ]│      [Save] [Cancel]
│ [Save] [Cancel]             │      Changes update eligible entries
└─────────────────────────────┘      before registration closes.
Roster                  [Add Rider]
Full roster
John Doe                [Open Rider]
Alex Doe                [Open Rider]

Add Rider dialog
┌─────────────────────────────────┐
│ Associate an owned Rider        │
│ Select Rider [Robin Doe ▾]       │
│ John Doe — already associated   │
│ [Cancel] [Add Rider]            │
└─────────────────────────────────┘
```

Create dialogs for Teams and Riders use one required name field. Tablet can
display profile beside roster, phone stacks profile then roster with buttons
below labels. Empty roster offers Add Rider, empty owned Riders offers Create
Rider link. Existing associations stay visible without duplicate actions.

## E — Entry selection and management

```text
E1 Register a Team
← Tour Sky 2027
┌───────────────────────────────────┐ ┌──────────────────────────┐
│ Team [Blue Heron Cycling ▾]       │ │ Registration open        │
│ Select Riders from full roster    │ │ Closes 6 Jul · 00:00 UTC │
│ [x] Alex Doe                      │ │ 20 Jul · 09:00–18:00     │
│ [x] John Doe                      │ │ Europe/Paris             │
│ [x] Robin Doe                     │ │ 3–6 Riders per Team     │
│ [ ] Sam Doe                       │ │                          │
│ 3 selected · 3–6 required         │ │ Selected Team            │
│ Review selection                  │ │ Blue Heron Cycling       │
│ [Register Team] [Cancel]          │ │ 3 Riders                 │
└───────────────────────────────────┘ └──────────────────────────┘

E2 My entries                                              [Browse Editions]
Edition         Team                  Status         Details       Action
Tour Sky 2027   Blue Heron Cycling    Participating  3 Riders      [Open]
Cedar Classic   Cedar Wheel Club      Withdrawn      Frozen       [Open]

E3 Entry detail
← My entries
Blue Heron Cycling · Tour Sky 2027
Participating
┌─────────────────────────────────────┐ ┌─────────────────────────┐
│ Edition selection — 3 Riders        │ │ Registration open       │
│ Alex Doe · John Doe · Robin Doe     │ │ [Edit selection]        │
│ [View current Team profile]         │ │ [Withdraw Team]         │
│ [View Edition]                      │ │ Deadline 6 Jul UTC      │
└─────────────────────────────────────┘ └─────────────────────────┘

E3 Closed variants
Confirmed, Frozen details: [Withdraw Team] with late-withdrawal warning
Withdrawn, before deadline: [Re-enter Team] → E1 selection layout
Disqualified / final / started: read-only selection and closure reason
```

Phone E1 places Edition deadline and limits before Team and roster fields,
count and review before submit. E2 becomes entry cards, E3 displays status,
Edition-specific names, warning and actions in that order. Tablet E1/E3 stack
panels while maintaining the same sequence. Edit selection reuses checkbox
layout with existing selection prefilled and Save selection button. On 409
show server conflict cause directly above controls and retain selection.

## F — Result preparation and publication

```text
F1 Results — Organiser, after scheduled start
Tour Sky 2027     Confirmed · Results unpublished
[Setup] [Participation] [Results]
┌──────────────────────────────────────────┐ ┌───────────────────────────┐
│ Participating Teams                      │ │ Completion                │
│ Team                 Result      Action  │ │ ✓ Start passed            │
│ Blue Heron Cycling   1 / 04:32:18[Edit]  │ │ ! 1 Team missing result   │
│ Cedar Wheel Club     Missing     [Record]│ │ ! Shared results PDF     │
│                                          │ │ [Complete disabled]       │
│ Inactive entries (read only)             │ │                           │
│ Sky Cycling          Disqualified        │ │ [Cancel Edition]          │
│                                          │ └───────────────────────────┘
│ Shared Race results PDF                  │
│ [Choose PDF] [Upload]                    │
└──────────────────────────────────────────┘

F2 Record result — Blue Heron Cycling
┌────────────────────────────────────────┐
│ Outcome  (o) Finished ( ) Did not finish│
│ Position [1]                           │
│ Hours [04] Minutes [32] Seconds [18]    │
│ [Cancel] [Save result]                 │
└────────────────────────────────────────┘
DNF variant hides position and all time fields.

F1 Ready variant
✓ Start passed · ✓ All results saved · ✓ Shared results PDF
results.pdf · PDF · 2 KiB [Download] [Replace PDF]
[Complete Edition] → confirmation → Completed and public results link
```

Preparation table wraps names and displays full elapsed values (illustrated
row time is 04:32:18). Phone groups each Team with
outcome, time, and action in cards. PDF then checklist/actions below.
Tablet stacks checklist after preparation. F2 fits on phone with each time
field wrapping if needed; DNF selection changes field visibility immediately.
Before start, a waiting notice replaces mutation controls. Cancelled or
completed shows prepared or published read-only results respectively.

## Common states and confirmation

```text
Loading                Empty                      Error / validation
┌──────────────────┐   ┌──────────────────────┐   ┌───────────────────────┐
│ Loading Editions │   │ No Teams yet          │   │ Could not load Teams  │
│ ░░░░░░░░░░░░     │   │ [Create Team]         │   │ [Retry]               │
│ ░░░░░░░░░        │   └──────────────────────┘   └───────────────────────┘
└──────────────────┘                              Name [          ]
                                                  ! Enter a name
                                                  [Save]

Forbidden / unavailable: named error heading, short explanation,
[Back to Editions] or [Go to My Editions / My entries].

Confirmation (desktop/tablet centred Modal; phone viewport width)
┌─────────────────────────────────┐
│ Withdraw Blue Heron Cycling?    │
│ Its place will be released.     │
│ Re-entry depends on availability│
│ before registration closes.     │
│ [Cancel] [Withdraw Team]        │
└─────────────────────────────────┘
Pending: confirm button “Withdrawing…” + progress. Success: updated
entry status, inline notice. Error: persistent returned cause and retry
after refresh. Publish/cancel/complete/re-entry use their specified text.

File picker before / during / after
Setup PDF · up to 10 MiB
[Choose PDF] setup.pdf · 2 KiB [Replace PDF]
Uploading… ░░░░░░░░░     Existing file [Download]
✓ setup.pdf · PDF · 2 KiB [Download] [Replace PDF]
! File exceeds 10 MiB. [Choose another PDF]
```

All feedback remains legible in both themes. A visible focus ring surrounds
the currently focused control; a text error persists after focus moves.
On phone, error text wraps and dialog actions stack if needed. Navigation,
form and modal keyboard behavior is specified in DESIGN.md.
