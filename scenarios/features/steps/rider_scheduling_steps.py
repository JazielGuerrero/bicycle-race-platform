"""Real HTTP acceptance checks for selected Rider scheduling."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import httpx
from behave import given, when, then, use_step_matcher

use_step_matcher("parse")


def send(context, actor, method, path, **kwargs):
    if method == "PATCH":
        kwargs["headers"] = {"Content-Type": "application/merge-patch+json"}
    return context.scheduling_clients[actor].request(method, path, **kwargs)


def check(response, status):
    assert response.status_code == status, (
        f"{response.request.method} {response.request.url}: "
        f"expected {status}, got {response.status_code}: {response.text}"
    )
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    assert type(body["status"]) is int and body["status"] == status
    if status >= 400:
        assert set(body) == {"error", "status"}
        assert isinstance(body["error"], str) and body["error"].strip()
        return body["error"]
    assert set(body) == {"data", "status"}
    return body["data"]


def uuid(value):
    assert isinstance(value, str) and str(UUID(value)) == value
    return value


def named(data, name):
    assert data == {"identifier": uuid(data["identifier"]), "name": name}
    return data


def new_client(context, actor):
    base = context.config.userdata.get("api_base_url", "http://localhost:8000")
    client = httpx.Client(base_url=base.rstrip("/") + "/api/v1", timeout=15)
    context.scheduling_clients[actor] = client
    context.add_cleanup(client.close)
    return client


def initialise(context):
    context.scheduling_clients = {}
    context.scheduling_users = {}
    context.scheduling_credentials = {}
    context.scheduling_editions = {}
    context.scheduling_teams = {}
    context.scheduling_riders = {}
    context.scheduling_entries = {}
    new_client(context, "visitor")


def login(context, actor, credentials, expected_role):
    client = new_client(context, actor)
    response = send(context, actor, "POST", "/sessions", json=credentials)
    user = check(response, 201)["user"]
    assert set(user) == {"identifier", "name", "role"}
    uuid(user["identifier"])
    assert user["role"] == expected_role
    assert "session" in client.cookies
    context.scheduling_users[actor] = user
    context.scheduling_credentials[actor] = credentials
    return user


def account(context, actor, name, role):
    credentials = {"email": f"{actor}.{uuid4().hex}@example.test",
                   "password": "fictional-scheduling-password"}
    response = send(context, "visitor", "POST", "/users",
                    json={**credentials, "name": name, "role": role})
    user = check(response, 201)
    assert user == {"identifier": uuid(user["identifier"]), "name": name, "role": role}
    assert login(context, actor, credentials, role) == user


def create_named(context, actor, collection, name):
    response = send(context, actor, "POST", f"/{collection}", json={"name": name})
    data = named(check(response, 201), name)
    assert response.headers["location"].endswith(f"/{collection}/{data['identifier']}")
    return data


def associate(context, actor, team, rider):
    response = send(context, actor, "PUT",
                    f"/teams/{team['identifier']}/roster-memberships/{rider['identifier']}")
    assert check(response, 201) == rider


def edition_path(context, edition):
    return f"/editions/{context.scheduling_editions[edition]['identifier']}"


def entry_path(entry):
    return f"/entries/{entry['identifier']}"


def pdf():
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << >> >>",
    ]
    result = b"%PDF-1.4\n"
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(result)
    result += b"xref\n0 4\n0000000000 65535 f \n"
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    return result + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


def make_edition(context, alias, name, organiser, day, start, end):
    data = check(send(context, "organiser", "POST", "/editions", data={"name": name},
                      files={"setup_document": ("setup.pdf", pdf(), "application/pdf")}), 201)
    assert data["name"] == name and data["status"] == "draft" and data["type"] == "one_day"
    assert data["owner_user_identifier"] == context.scheduling_users["organiser"]["identifier"]
    uuid(data["identifier"])
    uuid(data["race"]["identifier"])
    document = data["setup_document"]
    uuid(document["identifier"])
    assert document["filename"] == "setup.pdf"
    assert document["media_type"] == "application/pdf" and document["size_bytes"] == len(pdf())
    context.scheduling_editions[alias] = data
    path = edition_path(context, alias)
    setup = {
        "edition_year": day.year, "responsible_organiser_identifier": organiser["identifier"],
        "scheduled_start": f"{day.isoformat()}T{start}:00+00:00",
        "scheduled_end": f"{day.isoformat()}T{end}:00+00:00", "time_zone": "UTC",
        "route_text": "Cedar Park to Sky Square", "min_teams": 1, "max_teams": 10,
        "min_riders_per_team": 1, "max_riders_per_team": 3,
    }
    updated = check(send(context, "organiser", "PATCH", path, json=setup), 200)
    assert updated["identifier"] == data["identifier"] and updated["status"] == "draft"
    planned = check(send(context, "organiser", "PATCH", path, json={"status": "planned"}), 200)
    assert planned["identifier"] == data["identifier"] and planned["status"] == "planned"
    assert planned["responsible_organiser"] == organiser
    for field in ("scheduled_start", "scheduled_end"):
        assert datetime.fromisoformat(planned[field]) == datetime.fromisoformat(setup[field])
    assert datetime.fromisoformat(planned["registration_deadline"]) == datetime.fromisoformat(
        f"{(day - timedelta(days=14)).isoformat()}T00:00:00+00:00")
    context.scheduling_editions[alias] = planned


@given("scheduling editions run from 09:00 to {end} and 12:00 to 16:00 on the same day")
def scheduling_setup(context, end):
    initialise(context)
    account(context, "organiser", "Jane Doe", "organiser")
    account(context, "lead", "Taylor Smith", "team_lead")
    organiser = create_named(context, "organiser", "organisers", "Sky Events")
    day = (datetime.now(timezone.utc) + timedelta(days=60)).date()
    make_edition(context, "first", f"Tour Sky {day.year}", organiser, day, "09:00", end)
    make_edition(context, "second", f"Cedar Classic {day.year}", organiser, day, "12:00", "16:00")
    for alias in ("Blue", "Cedar"):
        context.scheduling_teams[alias] = create_named(context, "lead", "teams", f"{alias} Cycling")
    for alias, name in (("John", "John Doe"), ("Alex", "Alex Doe"), ("Jamie", "Jamie Doe")):
        context.scheduling_riders[alias] = create_named(context, "lead", "riders", name)
        for team in context.scheduling_teams.values():
            associate(context, "lead", team, context.scheduling_riders[alias])
    expected_roster = sorted(context.scheduling_riders.values(),
                             key=lambda rider: (rider["name"].casefold(), rider["identifier"]))
    for team in context.scheduling_teams.values():
        roster = check(send(context, "lead", "GET",
                            f"/teams/{team['identifier']}/roster-memberships"), 200)
        assert roster == expected_roster


def registration(context, actor, team, edition, rider):
    return send(context, actor, "POST", edition_path(context, edition) + "/entries", json={
        "team_identifier": context.scheduling_teams[team]["identifier"],
        "selected_rider_identifiers": [context.scheduling_riders[rider]["identifier"]],
    })


def validate_entry(data):
    assert set(data) == {"identifier", "edition_identifier", "team_identifier",
                         "representative_user_identifier", "status", "team",
                         "selected_riders", "details_frozen", "scheduling_conflicts"}
    for field in ("identifier", "edition_identifier", "team_identifier", "representative_user_identifier"):
        uuid(data[field])
    named(data["team"], data["team"]["name"])
    assert data["team"]["identifier"] == data["team_identifier"]
    assert data["status"] in ("participating", "withdraw", "disqualified")
    assert type(data["details_frozen"]) is bool
    assert isinstance(data["selected_riders"], list)
    for rider in data["selected_riders"]:
        named(rider, rider["name"])
    assert data["selected_riders"] == sorted(data["selected_riders"],
                                            key=lambda r: (r["name"].casefold(), r["identifier"]))
    alerts = data["scheduling_conflicts"]
    assert isinstance(alerts, list)
    assert all(isinstance(alert, str) and alert.strip() for alert in alerts)
    assert alerts == sorted(alerts)
    return data


def created(context, response, actor, team, edition, rider):
    entry = validate_entry(check(response, 201))
    assert response.headers["location"].endswith(entry_path(entry))
    expected = {
        "identifier": entry["identifier"], "edition_identifier": context.scheduling_editions[edition]["identifier"],
        "team_identifier": context.scheduling_teams[team]["identifier"],
        "representative_user_identifier": context.scheduling_users[actor]["identifier"],
        "team": context.scheduling_teams[team], "selected_riders": [context.scheduling_riders[rider]],
        "status": "participating", "details_frozen": False, "scheduling_conflicts": [],
    }
    assert entry == expected
    context.scheduling_entries[team] = entry


def ordered(entries):
    return sorted(entries, key=lambda item: (item["team"]["name"].casefold(), item["identifier"]))


def verify_entries(context):
    entries = list(context.scheduling_entries.values())
    for actor in ("lead", "other"):
        if actor not in context.scheduling_users:
            continue
        expected = [e for e in entries if e["representative_user_identifier"] ==
                    context.scheduling_users[actor]["identifier"]]
        assert check(send(context, actor, "GET", "/me/entries"), 200) == ordered(expected)
        for entry in expected:
            assert validate_entry(check(send(context, actor, "GET", entry_path(entry)), 200)) == entry
    for edition in context.scheduling_editions.values():
        expected = [e for e in entries if e["edition_identifier"] == edition["identifier"]]
        assert check(send(context, "organiser", "GET",
                          f"/editions/{edition['identifier']}/entries"), 200) == ordered(expected)
        for entry in expected:
            assert validate_entry(check(send(context, "organiser", "GET", entry_path(entry)), 200)) == entry


@given("scheduling Team Blue has registered shared Rider John in the first Edition")
def first_registration(context):
    created(context, registration(context, "lead", "Blue", "first", "John"),
            "lead", "Blue", "first", "John")
    verify_entries(context)


@when("scheduling Team {team} registers {description} in the {edition} Edition")
def second_registration(context, team, description, edition):
    actor = "other" if team == "Birch" else "lead"
    rider = {"shared Rider John": "John", "Rider Alex": "Alex", "its own Rider John": "Other John"}[description]
    context.scheduling_attempt = (actor, team, edition, rider)
    context.scheduling_response = registration(context, actor, team, edition, rider)


def conflict_error(context, response, edition="first"):
    error = check(response, 409)
    assert context.scheduling_riders["John"]["name"].casefold() in error.casefold()
    assert context.scheduling_editions[edition]["name"].casefold() in error.casefold()
    for credentials in context.scheduling_credentials.values():
        assert credentials["email"] not in error and credentials["password"] not in error
    for user in context.scheduling_users.values():
        assert user["identifier"] not in error


@then("scheduling registration returns {status:d} with the expected entries")
def registration_result(context, status):
    if status == 201:
        created(context, context.scheduling_response, *context.scheduling_attempt)
    else:
        conflict_error(context, context.scheduling_response)
    verify_entries(context)


def deactivate(context, state):
    entry = context.scheduling_entries["Blue"]
    if state == "withdrawn":
        actual = validate_entry(check(send(context, "lead", "PATCH", entry_path(entry),
                                           json={"status": "withdraw"}), 200))
        assert actual == {**entry, "status": "withdraw", "scheduling_conflicts": []}
    else:
        path = edition_path(context, "first")
        cancelled = check(send(context, "organiser", "PATCH", path, json={"status": "cancelled"}), 200)
        assert cancelled["identifier"] == entry["edition_identifier"] and cancelled["status"] == "cancelled"
        assert check(send(context, "organiser", "GET", path), 200) == cancelled
        actual = validate_entry(check(send(context, "lead", "GET", entry_path(entry)), 200))
        assert actual == {**entry, "details_frozen": True, "scheduling_conflicts": []}
    context.scheduling_entries["Blue"] = actual


@given("the scheduling first participation is {state}")
def inactive(context, state):
    deactivate(context, state)
    verify_entries(context)


@given("another scheduling lead owns Team Birch and a distinct Rider named John Doe")
def distinct_lead(context):
    account(context, "other", "Morgan Smith", "team_lead")
    team = create_named(context, "other", "teams", "Birch Cycling")
    rider = create_named(context, "other", "riders", "John Doe")
    assert rider["identifier"] != context.scheduling_riders["John"]["identifier"]
    context.scheduling_teams["Birch"] = team
    context.scheduling_riders["Other John"] = rider
    associate(context, "other", team, rider)


@then("scheduling entry reads preserve ownership and privacy")
def privacy(context):
    for actor, team in (("other", "Blue"), ("lead", "Birch")):
        response = send(context, actor, "GET", entry_path(context.scheduling_entries[team]))
        check(response, 403)
    check(send(context, "visitor", "GET", entry_path(context.scheduling_entries["Blue"])), 401)


@given("scheduling Team Cedar has an existing {state} entry selecting Alex in the second Edition")
def cedar_entry(context, state):
    created(context, registration(context, "lead", "Cedar", "second", "Alex"),
            "lead", "Cedar", "second", "Alex")
    if state == "withdraw":
        entry = context.scheduling_entries["Cedar"]
        response = send(context, "lead", "PATCH", entry_path(entry), json={"status": "withdraw"})
        actual = validate_entry(check(response, 200))
        assert actual == {**entry, "status": "withdraw"}
        context.scheduling_entries["Cedar"] = actual
    verify_entries(context)


@when("scheduling Cedar submits {operation} selecting {description}")
def mutate(context, operation, description):
    rider = {"shared Rider John": "John", "Jamie": "Jamie"}[description]
    path = entry_path(context.scheduling_entries["Cedar"])
    payload = {"selected_rider_identifiers": [context.scheduling_riders[rider]["identifier"]]}
    if operation == "re-entry":
        context.scheduling_response = send(context, "lead", "PATCH", path,
                                           json={**payload, "status": "participating"})
    else:
        context.scheduling_response = send(context, "lead", "PUT", path + "/selection", json=payload)


@then("scheduling mutation is rejected and entries remain unchanged")
def mutation_rejected(context):
    conflict_error(context, context.scheduling_response)
    verify_entries(context)


@then("scheduling mutation succeeds with Jamie selected")
def mutation_success(context):
    entry = context.scheduling_entries["Cedar"]
    actual = validate_entry(check(context.scheduling_response, 200))
    assert actual == {**entry, "status": "participating", "scheduling_conflicts": [],
                      "selected_riders": [context.scheduling_riders["Jamie"]]}
    context.scheduling_entries["Cedar"] = actual
    verify_entries(context)


@when("scheduling Blue and Cedar concurrently register shared Rider John in overlapping Editions")
def concurrent_registration(context):
    assert login(context, "parallel", context.scheduling_credentials["lead"], "team_lead") == context.scheduling_users["lead"]
    barrier = Barrier(2)

    def attempt(actor, team, edition):
        barrier.wait(timeout=10)
        return registration(context, actor, team, edition, "John")

    with ThreadPoolExecutor(max_workers=2) as executor:
        blue = executor.submit(attempt, "lead", "Blue", "first")
        cedar = executor.submit(attempt, "parallel", "Cedar", "second")
        context.scheduling_concurrent = [(blue.result(), "lead", "Blue", "first"),
                                         (cedar.result(), "parallel", "Cedar", "second")]


@then("precisely one scheduling registration succeeds and only its entry exists")
def concurrent_result(context):
    responses = context.scheduling_concurrent
    assert sorted(response.status_code for response, *_ in responses) == [201, 409]
    winner = next(item for item in responses if item[0].status_code == 201)
    loser = next(item for item in responses if item[0].status_code == 409)
    created(context, *winner, "John")
    conflict_error(context, loser[0], winner[3])
    verify_entries(context)


def load_fixture(context, name, has_alert):
    """Read independently provisioned records via HTTP using fixture coordinates."""
    initialise(context)
    fixture_path = context.config.userdata.get("scheduling_fixture_file")
    assert fixture_path, "Provide -D scheduling_fixture_file=<path> for isolated seeded scheduling cases"
    fixture = json.loads(Path(fixture_path).read_text())[name]
    login(context, "lead", fixture["lead"], "team_lead")
    login(context, "organiser", fixture["organiser"], "organiser")
    for alias in ("first", "second"):
        identifier = uuid(fixture["editions"][alias])
        edition = check(send(context, "organiser", "GET", f"/editions/{identifier}"), 200)
        assert edition["identifier"] == identifier
        assert edition["owner_user_identifier"] == context.scheduling_users["organiser"]["identifier"]
        assert edition["status"] in ("planned", "confirmed")
        context.scheduling_editions[alias] = edition
    first, second = (context.scheduling_editions[key] for key in ("first", "second"))
    assert first["identifier"] != second["identifier"]
    assert datetime.fromisoformat(first["scheduled_start"]) <= datetime.fromisoformat(second["scheduled_end"])
    assert datetime.fromisoformat(second["scheduled_start"]) <= datetime.fromisoformat(first["scheduled_end"])
    for alias in ("Blue", "Cedar"):
        identifier = uuid(fixture["teams"][alias])
        context.scheduling_teams[alias] = named(
            check(send(context, "lead", "GET", f"/teams/{identifier}"), 200), f"{alias} Cycling")
        assert context.scheduling_teams[alias]["identifier"] == identifier
    identifier = uuid(fixture["rider"])
    rider = named(check(send(context, "lead", "GET", f"/riders/{identifier}"), 200), "John Doe")
    assert rider["identifier"] == identifier
    context.scheduling_riders["John"] = rider
    for team in context.scheduling_teams.values():
        roster = check(send(context, "lead", "GET", f"/teams/{team['identifier']}/roster-memberships"), 200)
        assert rider in roster
    for alias, edition in (("Blue", "first"), ("Cedar", "second")):
        if alias == "Cedar" and not has_alert:
            continue
        entry_id = uuid(fixture["entries"][alias])
        entry = validate_entry(check(send(context, "lead", "GET", f"/entries/{entry_id}"), 200))
        assert entry["identifier"] == entry_id
        assert entry["edition_identifier"] == context.scheduling_editions[edition]["identifier"]
        assert entry["team"] == context.scheduling_teams[alias]
        assert entry["representative_user_identifier"] == context.scheduling_users["lead"]["identifier"]
        assert entry["selected_riders"] == [rider]
        assert entry["status"] == ("participating" if has_alert else "disqualified")
        if has_alert:
            other = second if alias == "Blue" else first
            assert entry["scheduling_conflicts"]
            assert any(rider["name"] in alert and other["name"] in alert
                       for alert in entry["scheduling_conflicts"])
        else:
            assert entry["scheduling_conflicts"] == [] and entry["details_frozen"] is True
        context.scheduling_entries[alias] = entry
    if not has_alert:
        assert second["status"] == "planned"
    verify_entries(context)


@given('an isolated scheduling fixture "{name}" with a disqualified first entry and open second Edition')
def disqualified_fixture(context, name):
    load_fixture(context, name, False)


@given('an isolated scheduling fixture "{name}" with two overlapping participating entries selecting John')
def alert_fixture(context, name):
    load_fixture(context, name, True)


@when("scheduling the first conflicting participation is {resolution}")
def resolve_alert(context, resolution):
    deactivate(context, resolution)


@then("scheduling both entries have no conflict alerts on subsequent reads")
def cleared_alerts(context):
    cedar = context.scheduling_entries["Cedar"]
    context.scheduling_entries["Cedar"] = {**cedar, "scheduling_conflicts": []}
    verify_entries(context)
