import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from threading import Barrier

from behave import given, then, when

def envelope(response, status):
    assert response.status_code == status, (response.status_code, response.text)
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


def pdf(label):
    # Produce a small valid one-page PDF with a cross-reference table.
    stream = f"BT /F1 12 Tf 20 100 Td ({label}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    content = b"%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(content))
        content += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(content)
    content += b"xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets:
        content += f"{offset:010d} 00000 n \n".encode()
    return content + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


ORIGINAL = ("sky-setup.pdf", pdf("Sky Circuit setup"), "application/pdf")


def client(context):
    base = context.config.userdata.get("api_base_url", "http://localhost:8000")
    instance = httpx.Client(base_url=base.rstrip("/") + "/api/v1/", timeout=10)
    context.add_cleanup(instance.close)
    return instance


def account(context, role, name):
    actor = client(context)
    credentials = {
        "email": f"{uuid4()}@example.test",
        "password": "Sky-Circuit-2027!",
    }
    response = actor.post("users", json={**credentials, "name": name, "role": role})
    user = envelope(response, 201)
    assert user == {"identifier": identifier(user["identifier"]), "name": name, "role": role}
    session = actor.post("sessions", json=credentials)
    assert envelope(session, 201) == {"user": user}
    assert actor.cookies.get("session")
    return actor, user


def merge_patch(actor, path, changes):
    return actor.patch(path, json=changes, headers={"Content-Type": "application/merge-patch+json"})




def named(actor, resource, name):
    obj = envelope(actor.post(resource, json={"name": name}), 201)
    assert obj == {"identifier": identifier(obj["identifier"]), "name": name}
    return obj


def order(items):
    return sorted(items, key=lambda item: (item["name"].casefold(), item["identifier"]))


def edition_path(edition):
    return f"editions/{edition['identifier']}"


def create_edition(context, limits, publish, days):
    owner = context.registration_owner
    date = datetime.now(UTC).date() + timedelta(days=days)
    name = f"Willow Circuit {date.year}"
    edition = envelope(owner.post("editions", files={
        "name": (None, name), "setup_document": ORIGINAL,
    }), 201)
    identifier(edition["identifier"])
    path = edition_path(edition)
    assert edition["status"] == "draft"
    assert edition["owner_user_identifier"] == context.registration_owner_user["identifier"]
    changes = {
        "edition_year": date.year,
        "responsible_organiser_identifier": context.registration_organiser["identifier"],
        "scheduled_start": f"{date}T09:00:00+00:00",
        "scheduled_end": f"{date}T17:00:00+00:00",
        "time_zone": "UTC",
        "route_text": "Willow Square to Cedar Park along the river road.",
        **dict(zip(("min_teams", "max_teams", "min_riders_per_team", "max_riders_per_team"), limits)),
    }
    saved = envelope(merge_patch(owner, path, changes), 200)
    for key in ("min_teams", "max_teams", "min_riders_per_team", "max_riders_per_team"):
        assert saved[key] == changes[key]
    assert datetime.fromisoformat(saved["registration_deadline"]) == datetime.fromisoformat(
        f"{date - timedelta(days=14)}T00:00:00+00:00")
    if publish:
        saved = envelope(merge_patch(owner, path, {"status": "planned"}), 200)
        assert saved["status"] == "planned"
    assert envelope(owner.get(path), 200) == saved
    return saved


def setup_owner(context):
    context.registration_owner, context.registration_owner_user = account(
        context, "organiser", "Jane Willow")
    context.registration_organiser = named(context.registration_owner, "organisers", "Willow Events")
    context.registration_visitor = client(context)
    context.registration_teams = []


def make_team(context, name):
    actor, user = account(context, "team_lead", f"{name} Captain")
    team = named(actor, "teams", name)
    riders = []
    for rider_name in ("Zoe Hill", "Ada Brook", "Maya Reed", "Ben Hill"):
        rider = named(actor, "riders", rider_name)
        assert envelope(actor.put(
            f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}"), 201) == rider
        riders.append(rider)
    assert envelope(actor.get(f"teams/{team['identifier']}/roster-memberships"), 200) == order(riders)
    return actor, user, team, riders


def entries(response):
    items = envelope(response, 200)
    assert isinstance(items, list)
    for item in items:
        for key in ("identifier", "edition_identifier", "team_identifier", "representative_user_identifier"):
            identifier(item[key])
        assert item["status"] in ("participating", "withdraw", "disqualified")
        assert item["team"]["identifier"] == item["team_identifier"]
        assert isinstance(item["team"]["name"], str)
        assert isinstance(item["selected_riders"], list)
        for rider in item["selected_riders"]:
            identifier(rider["identifier"])
            assert isinstance(rider["name"], str)
        assert item["selected_riders"] == order(item["selected_riders"])
        assert type(item["details_frozen"]) is bool
        assert isinstance(item["scheduling_conflicts"], list)
        assert all(isinstance(value, str) for value in item["scheduling_conflicts"])
        assert item["scheduling_conflicts"] == sorted(item["scheduling_conflicts"])
    assert items == sorted(items, key=lambda item: (item["team"]["name"].casefold(), item["identifier"]))
    assert len({(item["edition_identifier"], item["team_identifier"]) for item in items}) == len(items)
    return items


def snapshot(context):
    owner = context.registration_owner
    owner_lists = [entries(owner.get(edition_path(edition) + "/entries"))
                   for edition in context.registration_editions]
    lead_lists = [entries(team[0].get("me/entries")) for team in context.registration_teams]
    for team, items in zip(context.registration_teams, lead_lists):
        for item in items:
            path = f"entries/{item['identifier']}"
            assert envelope(team[0].get(path), 200) == item
            assert envelope(owner.get(path), 200) == item
    return owner_lists, lead_lists


def post_registration(edition, team, selected, actor=None):
    return (actor or team[0]).post(edition_path(edition) + "/entries", json={
        "team_identifier": team[2]["identifier"],
        "selected_rider_identifiers": [rider["identifier"] for rider in selected],
    })


def verify_entry(context, response, edition, team, selected, status=201):
    entry = envelope(response, status)
    entry_id = identifier(entry["identifier"])
    assert entry == {
        "identifier": entry_id,
        "edition_identifier": edition["identifier"],
        "team_identifier": team[2]["identifier"],
        "representative_user_identifier": team[1]["identifier"],
        "status": "participating",
        "team": team[2],
        "selected_riders": order(selected),
        "details_frozen": False,
        "scheduling_conflicts": [],
    }
    path = f"entries/{entry_id}"
    if status == 201:
        assert response.headers["location"] == f"/api/v1/{path}"
    assert envelope(team[0].get(path), 200) == entry
    assert envelope(context.registration_owner.get(path), 200) == entry
    assert entry in entries(team[0].get("me/entries"))
    assert entry in entries(context.registration_owner.get(edition_path(edition) + "/entries"))
    return entry


@given("a registration Edition with {min_teams:d} to {max_teams:d} Teams and {min_riders:d} to {max_riders:d} Riders")
def registration_edition(context, min_teams, max_teams, min_riders, max_riders):
    setup_owner(context)
    context.registration_editions = [create_edition(
        context, (min_teams, max_teams, min_riders, max_riders), True, 45)]


@given("another registration Edition with {min_teams:d} to {max_teams:d} Teams and {min_riders:d} to {max_riders:d} Riders")
def another_edition(context, min_teams, max_teams, min_riders, max_riders):
    context.registration_editions.append(create_edition(
        context, (min_teams, max_teams, min_riders, max_riders), True, 60))


@given("a private registration draft")
def draft(context):
    setup_owner(context)
    context.registration_editions = [create_edition(context, (1, 3, 2, 3), False, 45)]


@given("two independent registration Teams with four roster Riders each")
def registration_teams(context):
    context.registration_teams = [
        make_team(context, "Blue Heron Cycling"), make_team(context, "Cedar Wheel Club")]
    assert snapshot(context) == ([[] for _ in context.registration_editions], [[], []])


def existing(context, index):
    team = context.registration_teams[index]
    edition = context.registration_editions[0]
    selected = team[3][:2]
    return verify_entry(context, post_registration(edition, team, selected), edition, team, selected)


@given("the second registration Team already participates")
def second_participates(context):
    existing(context, 1)


@given("the first registration Team has an entry in {state} status")
def existing_status(context, state):
    entry = existing(context, 0)
    if state == "withdraw":
        actual = envelope(merge_patch(context.registration_teams[0][0],
                                      f"entries/{entry['identifier']}", {"status": "withdraw"}), 200)
        assert actual == {**entry, "status": "withdraw"}
        entry = actual
    assert entry["status"] == state
    context.original_registration_entry = entry


@given("the registration Edition is cancelled")
def cancelled(context):
    edition = context.registration_editions[0]
    updated = envelope(merge_patch(context.registration_owner, edition_path(edition),
                                   {"status": "cancelled"}), 200)
    assert updated["status"] == "cancelled"
    context.registration_editions[0] = updated


def attempt(context, team, edition, selected, actor=None):
    context.registration_before = snapshot(context)
    context.registration_target = edition
    context.registration_team = team
    context.registration_selection = selected
    context.registration_response = post_registration(edition, team, selected, actor)


@when("the first registration Team selects {count:d} Riders")
def first_selects(context, count):
    team = context.registration_teams[0]
    attempt(context, team, context.registration_editions[0], team[3][:count])


@when("the {which} registration Team selects {count:d} Riders in the other Edition")
def other_selects(context, which, count):
    team = context.registration_teams[{"first": 0, "second": 1}[which]]
    attempt(context, team, context.registration_editions[1], team[3][:count])


@when("the first registration Team submits a {selection} selection")
def invalid_selection(context, selection):
    team, other = context.registration_teams
    riders = team[3]
    selections = {
        "below minimum": riders[:1],
        "above maximum": riders,
        "duplicate Rider": [riders[0], riders[0]],
        "foreign Rider": [riders[0], other[3][2]],
    }
    if selection == "owned nonmember":
        selections[selection] = [riders[0], named(team[0], "riders", "Eli Stone")]
    attempt(context, team, context.registration_editions[0], selections[selection])


@when("the {actor} attempts registration of the first Team")
def forbidden(context, actor):
    team = context.registration_teams[0]
    clients = {"other Team Lead": context.registration_teams[1][0],
               "Edition Organiser": context.registration_owner,
               "anonymous visitor": context.registration_visitor}
    attempt(context, team, context.registration_editions[0], team[3][:2], clients[actor])


@then("registration fails with {status:d} and all entries are unchanged")
def failed(context, status):
    envelope(context.registration_response, status)
    assert snapshot(context) == context.registration_before


@then("draft registration is rejected and all entries are unchanged")
def draft_rejected(context):
    # The private resource can be concealed or rejected as closed.
    status = context.registration_response.status_code
    assert status in (404, 409)
    failed(context, status)


@then("the registration draft remains private")
def draft_private(context):
    edition = context.registration_editions[0]
    path = edition_path(edition)
    assert envelope(context.registration_owner.get(path), 200) == edition
    for actor in (context.registration_visitor, context.registration_teams[0][0]):
        envelope(actor.get(path), 404)
        envelope(actor.get(path + "/setup-document"), 404)
        public = envelope(actor.get("editions"), 200)
        assert isinstance(public, list)
        assert edition["identifier"] not in [item["identifier"] for item in public]


@then("registration succeeds with {count:d} selected Riders in the {which} Edition")
def succeeded(context, count, which):
    assert len(context.registration_selection) == count
    assert context.registration_target == context.registration_editions[{"first": 0, "other": 1}[which]]
    entry = verify_entry(context, context.registration_response, context.registration_target,
                         context.registration_team, context.registration_selection)
    before_owner, before_leads = context.registration_before
    after_owner, after_leads = snapshot(context)
    edition_index = context.registration_editions.index(context.registration_target)
    team_index = context.registration_teams.index(context.registration_team)
    assert entry in after_owner[edition_index]
    assert entry in after_leads[team_index]
    assert [[item for item in items if item != entry] for items in after_owner] == before_owner
    assert [[item for item in items if item != entry] for items in after_leads] == before_leads


@then("the Edition has exactly {count:d} participating entry")
@then("the Edition has exactly {count:d} participating entries")
def participant_count(context, count):
    items = entries(context.registration_owner.get(edition_path(context.registration_target) + "/entries"))
    assert sum(item["status"] == "participating" for item in items) == count


@when("the first registration Team re-enters with three Riders")
def reenter(context):
    team = context.registration_teams[0]
    context.registration_target = context.registration_editions[0]
    context.registration_response = merge_patch(team[0], f"entries/{context.original_registration_entry['identifier']}",
        {"status": "participating", "selected_rider_identifiers": [r["identifier"] for r in team[3][:3]]})


@then("the same entry participates with three selected Riders")
def same_entry(context):
    team = context.registration_teams[0]
    entry = verify_entry(context, context.registration_response, context.registration_target, team, team[3][:3], 200)
    assert entry["identifier"] == context.original_registration_entry["identifier"]
    assert snapshot(context) == ([[entry]], [[entry], []])


@given("an independent third registration Team occupies one place")
def third_place(context):
    context.registration_teams.append(make_team(context, "Dawn Valley Cycling"))
    existing(context, 2)


@when("both registration Teams concurrently select two Riders")
def concurrent(context):
    context.registration_target = context.registration_editions[0]
    context.registration_before = snapshot(context)
    barrier = Barrier(2)

    def register(team):
        barrier.wait(timeout=10)
        return post_registration(context.registration_target, team, team[3][:2])

    with ThreadPoolExecutor(max_workers=2) as pool:
        context.registration_responses = list(pool.map(register, context.registration_teams[:2]))


@then("exactly one registration succeeds and the other fails with 409")
def concurrent_result(context):
    assert sorted(r.status_code for r in context.registration_responses) == [201, 409]
    for team, response in zip(context.registration_teams, context.registration_responses):
        if response.status_code == 201:
            winner = verify_entry(context, response, context.registration_target, team, team[3][:2])
        else:
            envelope(response, 409)
            assert entries(team[0].get("me/entries")) == []
    owner_lists, lead_lists = snapshot(context)
    previous_owner, previous_leads = context.registration_before
    assert [item for item in owner_lists[0] if item != winner] == previous_owner[0]
    assert lead_lists[2] == previous_leads[2]
    assert len(owner_lists[0]) == 2


def fixture_login(context, credentials, role):
    actor = client(context)
    user = envelope(actor.post("sessions", json=credentials), 201)["user"]
    identifier(user["identifier"])
    assert user["role"] == role
    assert actor.cookies.get("session")
    assert envelope(actor.get("sessions/current"), 200) == {"user": user}
    return actor, user


@given("an isolated registration time fixture for {case}")
def controlled_fixture(context, case):
    directory = context.config.userdata.get("registration_time_fixtures")
    assert directory, (
        "Set -D registration_time_fixtures to an isolated fixture directory and "
        "start the backend/database with the fixture's controlled clock; see scenarios/README.md."
    )
    fixture = json.loads((Path(directory) / f"{case}.json").read_text())
    owner, owner_user = fixture_login(context, fixture["owner_credentials"], "organiser")
    lead, lead_user = fixture_login(context, fixture["lead_credentials"], "team_lead")
    context.registration_owner = owner
    context.registration_owner_user = owner_user
    edition = envelope(owner.get(f"editions/{identifier(fixture['edition_identifier'])}"), 200)
    assert edition["owner_user_identifier"] == owner_user["identifier"]
    assert edition["min_riders_per_team"] == 2
    assert edition["max_riders_per_team"] >= 2
    assert edition["max_teams"] >= 1
    controlled_time = datetime.fromisoformat(fixture["controlled_time"])
    deadline = datetime.fromisoformat(edition["registration_deadline"])
    start = datetime.fromisoformat(edition["scheduled_start"])
    if case == "before_deadline":
        assert controlled_time == deadline - timedelta(seconds=1)
        assert edition["status"] == "planned"
    elif case == "at_deadline":
        assert controlled_time == deadline
        assert edition["status"] == "confirmed"
    elif case == "after_deadline":
        assert controlled_time == deadline + timedelta(seconds=1)
        assert edition["status"] == "confirmed"
    elif case == "disqualified_entry":
        assert deadline < controlled_time < start
        assert edition["status"] == "confirmed"
    else:
        assert case == "completed"
        assert controlled_time > start
        assert edition["status"] == "completed"
    team = envelope(lead.get(f"teams/{identifier(fixture['team_identifier'])}"), 200)
    riders = envelope(lead.get(f"teams/{team['identifier']}/roster-memberships"), 200)
    assert isinstance(riders, list) and len(riders) >= 3
    assert riders == order(riders)
    context.registration_editions = [edition]
    context.registration_teams = [(lead, lead_user, team, riders)]
    prior = snapshot(context)
    if case == "disqualified_entry":
        assert len(prior[0][0]) == 1
        item = prior[0][0][0]
        assert item["status"] == "disqualified"
        assert item["team_identifier"] == team["identifier"]
        assert item["details_frozen"] is True
        assert item["selected_riders"] != order(riders[:2])
        assert prior[1] == [[item]]
    else:
        assert prior == ([[]], [[]])
