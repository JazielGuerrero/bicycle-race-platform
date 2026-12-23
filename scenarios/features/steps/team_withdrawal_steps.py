"""REST acceptance checks for whole-Team participation transitions."""

from datetime import UTC, datetime, timedelta
import shlex
import subprocess
from uuid import UUID, uuid4

import httpx
from behave import given, then, when, use_step_matcher

use_step_matcher("parse")


def envelope(response, status):
    assert response.status_code == status, (
        response.request.method, str(response.request.url), response.status_code, response.text
    )
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    key = "data" if status < 400 else "error"
    assert set(body) == {key, "status"}, body
    assert type(body["status"]) is int and body["status"] == status
    if key == "error":
        assert isinstance(body[key], str) and body[key].strip()
    return body[key]


def identifier(value):
    assert isinstance(value, str) and str(UUID(value)) == value
    return value


def client(context):
    base = context.config.userdata.get("api_base_url", "http://localhost:8000")
    session = httpx.Client(base_url=base.rstrip("/") + "/api/v1/", timeout=10)
    context.add_cleanup(session.close)
    return session


def account(context, name, role):
    actor = client(context)
    credentials = {"email": f"{uuid4()}@example.test", "password": "Cedar-Circuit-2027!"}
    user = envelope(actor.post("users", json={**credentials, "name": name, "role": role}), 201)
    assert user == {"identifier": identifier(user["identifier"]), "name": name, "role": role}
    assert envelope(actor.post("sessions", json=credentials), 201) == {"user": user}
    assert actor.cookies.get("session")
    return actor, user


def patch(actor, path, payload):
    return actor.patch(path, json=payload, headers={"Content-Type": "application/merge-patch+json"})


def profile(actor, resource, name):
    data = envelope(actor.post(resource, json={"name": name}), 201)
    assert data == {"identifier": identifier(data["identifier"]), "name": name}
    return data


def setup_pdf():
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << >> >>",
    ]
    content = b"%PDF-1.4\n"
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(content))
        content += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(content)
    content += b"xref\n0 4\n0000000000 65535 f \n"
    content += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    return content + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


def edition(context, name, start):
    actor = context.organiser
    draft = envelope(actor.post("editions", data={"name": name}, files={
        "setup_document": ("cedar-setup.pdf", setup_pdf(), "application/pdf"),
    }), 201)
    path = "editions/" + identifier(draft["identifier"])
    setup = {
        "edition_year": start.year,
        "responsible_organiser_identifier": context.identity["identifier"],
        "scheduled_start": start.isoformat(),
        "scheduled_end": start.replace(hour=18).isoformat(),
        "time_zone": "UTC",
        "route_text": "Cedar Park to Willow Square",
        "min_teams": 1, "max_teams": 1,
        "min_riders_per_team": 1, "max_riders_per_team": 2,
    }
    saved = envelope(patch(actor, path, setup), 200)
    assert saved["identifier"] == draft["identifier"]
    planned = envelope(patch(actor, path, {"status": "planned"}), 200)
    assert planned["identifier"] == draft["identifier"] and planned["status"] == "planned"
    assert planned["registration_deadline"] and datetime.fromisoformat(
        planned["registration_deadline"]
    ) == (start - timedelta(days=14)).replace(hour=0)
    assert planned["max_teams"] == 1 and planned["min_riders_per_team"] == 1
    assert planned["max_riders_per_team"] == 2
    context.editions.append(planned["identifier"])
    return planned["identifier"]


def team_with_riders(actor, name, rider_names):
    team = profile(actor, "teams", name)
    riders = [profile(actor, "riders", name) for name in rider_names]
    for rider in riders:
        response = actor.put(f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}")
        assert envelope(response, 201) == rider
    return team, riders


def order(items):
    return sorted(items, key=lambda item: (item["name"].casefold(), item["identifier"]))


def selection(riders):
    return {"selected_rider_identifiers": [rider["identifier"] for rider in riders]}


def register(actor, edition_id, team, riders):
    return actor.post(f"editions/{edition_id}/entries", json={
        "team_identifier": team["identifier"], **selection(riders),
    })


def entry_path(entry):
    return "entries/" + entry["identifier"]


def created(context, actor, user, edition_id, team, riders):
    response = register(actor, edition_id, team, riders)
    data = envelope(response, 201)
    expected = {
        "identifier": identifier(data["identifier"]),
        "edition_identifier": edition_id,
        "team_identifier": team["identifier"],
        "representative_user_identifier": user["identifier"],
        "status": "participating",
        "team": team,
        "selected_riders": order(riders),
        "details_frozen": False,
        "scheduling_conflicts": [],
    }
    assert data == expected
    assert response.headers["location"] == "/api/v1/" + entry_path(data)
    context.saved[data["identifier"]] = (actor, expected)
    return expected


def assert_saved(context):
    for actor, item in context.saved.values():
        assert envelope(actor.get(entry_path(item)), 200) == item
        assert envelope(context.organiser.get(entry_path(item)), 200) == item
    for actor in {actor for actor, _ in context.saved.values()}:
        items = [item for owner, item in context.saved.values() if owner is actor]
        assert envelope(actor.get("me/entries"), 200) == ordered_entries(items)
    for edition_id in context.editions:
        items = [item for _, item in context.saved.values() if item["edition_identifier"] == edition_id]
        assert envelope(context.organiser.get(f"editions/{edition_id}/entries"), 200) == ordered_entries(items)
    assert envelope(context.lead.get(f"teams/{context.team['identifier']}"), 200) == context.team


def ordered_entries(items):
    return sorted(items, key=lambda item: (item["team"]["name"].casefold(), item["identifier"]))


@given("an isolated open Edition with one place and a participating Team")
def open_edition(context):
    context.saved = {}
    context.editions = []
    context.organiser, _ = account(context, "Jane Doe", "organiser")
    context.identity = profile(context.organiser, "organisers", "Cedar Events")
    context.lead, context.user = account(context, "John Doe", "team_lead")
    context.team, context.riders = team_with_riders(
        context.lead, "Blue Heron Cycling", ["Alex Doe", "Morgan Doe", "Sam Doe"]
    )
    context.start = (datetime.now(UTC) + timedelta(days=24)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )
    context.edition = edition(context, "Cedar Circuit", context.start)
    context.entry = created(context, context.lead, context.user, context.edition,
                            context.team, context.riders[:1])
    assert_saved(context)


def change(context, actor, action, riders=None):
    context.proposed_riders = riders if riders is not None else context.riders[:1]
    path = entry_path(context.entry)
    if action == "whole-Team withdrawal":
        context.response = patch(actor, path, {"status": "withdraw"})
    elif action == "duplicate registration":
        context.response = register(actor, context.edition, context.team, context.proposed_riders)
    elif action == "selection replacement":
        context.response = actor.put(path + "/selection", json=selection(context.riders[1:2]))
    else:
        assert action == "re-entry"
        context.response = patch(actor, path, {
            "status": "participating", **selection(context.proposed_riders),
        })


@when("the owning lead requests {action}")
def owner_request(context, action):
    change(context, context.lead, action)


@when("the owning lead attempts re-entry selecting {choice}")
def reentry_selection(context, choice):
    riders = {
        "an alternate valid selection": context.riders[1:2],
        "the original selection": context.riders[:1],
        "too few Riders": [],
        "too many Riders": context.riders,
    }[choice]
    change(context, context.lead, "re-entry", riders)


@then("the entry becomes {status} and is visible in the entry collections")
def changed(context, status):
    expected = {**context.entry, "status": status}
    if status == "participating":
        expected["selected_riders"] = order(context.proposed_riders)
    assert envelope(context.response, 200) == expected
    context.entry = expected
    context.saved[expected["identifier"]] = (context.lead, expected)
    assert_saved(context)


@given("the original entry has been withdrawn")
def withdrawn(context):
    change(context, context.lead, "whole-Team withdrawal")
    changed(context, "withdraw")


@given("the original entry is {state}")
def original_state(context, state):
    if state == "withdraw":
        withdrawn(context)
    else:
        assert state == "participating"
        assert context.entry["status"] == state


@then("the participation mutation fails with {status:d} and all saved entries remain unchanged")
def rejected(context, status):
    envelope(context.response, status)
    assert_saved(context)


@when("a second lead registers a Team for the released place")
def second_registration(context):
    context.second_lead, context.second_user = account(context, "Alex Smith", "team_lead")
    context.second_team, context.second_riders = team_with_riders(
        context.second_lead, "Cedar Wheel Club", ["Taylor Smith"]
    )
    context.response = register(context.second_lead, context.edition,
                                context.second_team, context.second_riders)


@then("the second Team participates alongside the withdrawn record")
def second_participates(context):
    data = envelope(context.response, 201)
    expected = {
        "identifier": identifier(data["identifier"]),
        "edition_identifier": context.edition,
        "team_identifier": context.second_team["identifier"],
        "representative_user_identifier": context.second_user["identifier"],
        "status": "participating", "team": context.second_team,
        "selected_riders": context.second_riders,
        "details_frozen": False, "scheduling_conflicts": [],
    }
    assert data == expected
    assert data["identifier"] != context.entry["identifier"]
    assert context.response.headers["location"] == "/api/v1/" + entry_path(data)
    context.saved[data["identifier"]] = (context.second_lead, expected)
    assert_saved(context)


@given("its selected Rider participates in another overlapping Edition")
def conflict(context):
    other = edition(context, "Willow Circuit", context.start)
    created(context, context.lead, context.user, other, context.team, context.riders[:1])
    assert_saved(context)


@given("the same Team participates in a different non-overlapping Edition")
def unrelated(context):
    other = edition(context, "Willow Circuit", context.start + timedelta(days=2))
    context.other_entry = created(context, context.lead, context.user, other,
                                  context.team, context.riders[:1])
    assert_saved(context)


@then("the same Team and its other Edition entry are unchanged")
def other_unchanged(context):
    assert envelope(context.lead.get(entry_path(context.other_entry)), 200) == context.other_entry
    assert_saved(context)


@when("a visitor identified as {actor} requests {action}")
def unauthorized(context, actor, action):
    if actor == "other lead":
        visitor, _ = account(context, "Morgan Smith", "team_lead")
        read_status = 403
    else:
        assert actor == "anonymous user"
        visitor = client(context)
        read_status = 401
    envelope(visitor.get(entry_path(context.entry)), read_status)
    change(context, visitor, action)


@given("the organiser has cancelled the Edition")
def cancelled(context):
    data = envelope(patch(context.organiser, f"editions/{context.edition}",
                          {"status": "cancelled"}), 200)
    assert data["identifier"] == context.edition and data["status"] == "cancelled"
    context.entry = {**context.entry, "details_frozen": True}
    context.saved[context.entry["identifier"]] = (context.lead, context.entry)
    assert_saved(context)


@given("the isolated server clock is frozen at {instant}")
def freeze_clock(context, instant):
    # The server (including its persistence clock) must be isolated from other
    # scenarios and frozen for the whole request, including transaction locks.
    command = context.config.userdata.get("isolated_clock_command")
    assert command, (
        "Exact-time scenarios require -D isolated_clock_command=<fixture executable>. "
        "See team_withdrawal_fixture.md for the test-only clock contract."
    )
    args = shlex.split(command)
    deadline = (context.start - timedelta(days=14)).replace(hour=0)
    moments = {
        "registration deadline": deadline,
        "just after deadline": deadline + timedelta(seconds=1),
        "just before start": context.start - timedelta(seconds=1),
        "scheduled start": context.start,
        "just after start": context.start + timedelta(seconds=1),
    }
    context.add_cleanup(subprocess.run, [*args, "restore"], check=True, timeout=60)
    subprocess.run([*args, "freeze", moments[instant].isoformat()], check=True, timeout=60)
    for entry_id, (owner, expected) in list(context.saved.items()):
        # Compute freeze state independently from each Edition's deadline.
        edition_data = envelope(
            context.organiser.get(f"editions/{expected['edition_identifier']}"), 200
        )
        registration_deadline = datetime.fromisoformat(edition_data["registration_deadline"])
        expected = {**expected, "details_frozen": moments[instant] >= registration_deadline}
        context.saved[entry_id] = (owner, expected)
    context.entry = context.saved[context.entry["identifier"]][1]
    if hasattr(context, "other_entry"):
        context.other_entry = context.saved[context.other_entry["identifier"]][1]
    assert_saved(context)


@then("the organiser sees no participating Team in the Edition")
def released(context):
    entries = envelope(context.organiser.get(f"editions/{context.edition}/entries"), 200)
    assert entries == [context.entry]
    assert not any(item["status"] == "participating" for item in entries)


@when("a new Team attempts registration after the deadline")
def late_registration(context):
    # This actor is independent of the withdrawing lead.
    context.new_lead, _ = account(context, "Sam Smith", "team_lead")
    team, riders = team_with_riders(context.new_lead, "Willow Wheel Club", ["Casey Smith"])
    context.response = register(context.new_lead, context.edition, team, riders)


@then("the new lead has no entries")
def no_new_entry(context):
    assert envelope(context.new_lead.get("me/entries"), 200) == []


@then("the error identifies the conflicting Rider and Edition")
def conflict_error(context):
    error = envelope(context.response, 409)
    assert context.riders[0]["name"] in error
    assert "Willow Circuit" in error
