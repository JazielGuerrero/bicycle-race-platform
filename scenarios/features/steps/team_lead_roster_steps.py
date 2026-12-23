"""HTTP acceptance steps for Team Lead profile and roster ownership."""
import json
import re
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import httpx
from behave import given, when, then, use_step_matcher

use_step_matcher("re")


def client(context, actor):
    if not hasattr(context, "roster_clients"):
        context.roster_clients = {}
        context.ids = {}
        context.profiles = {}
        context.users = {}
        context.entries = {}
        context.add_cleanup(close_clients, context.roster_clients)
    if actor not in context.roster_clients:
        base = context.config.userdata.get("api_base_url", "http://localhost:8000")
        context.roster_clients[actor] = httpx.Client(
            base_url=base.rstrip("/") + "/api/v1/", timeout=10
        )
    return context.roster_clients[actor]


def close_clients(clients):
    for session in clients.values():
        session.close()


def request(context, actor, method, path, **kwargs):
    if method == "PATCH":
        kwargs["headers"] = {"Content-Type": "application/merge-patch+json"}
    return client(context, actor).request(method, path.lstrip("/"), **kwargs)


def envelope(response, status):
    assert response.status_code == status, (
        f"{response.request.method} {response.request.url}: "
        f"expected {status}, got {response.status_code}: {response.text}"
    )
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    assert type(body["status"]) is int and body["status"] == status, body
    if status >= 400:
        assert set(body) == {"error", "status"}, body
        assert isinstance(body["error"], str) and body["error"].strip(), body
        return
    assert set(body) == {"data", "status"}, body
    return body["data"]


def identifier(value):
    assert isinstance(value, str) and str(UUID(value)) == value, value
    return value


def profile(data):
    assert isinstance(data, dict) and set(data) == {"identifier", "name"}, data
    identifier(data["identifier"])
    assert isinstance(data["name"], str) and data["name"].strip(), data
    return data


def ordered_profiles(context, aliases):
    names = [] if aliases == "empty" else aliases.split(", ")
    return sorted(
        [context.profiles[name][1] for name in names],
        key=lambda item: (item["name"].casefold(), item["identifier"]),
    )


def assert_profiles(context, data, aliases):
    assert isinstance(data, list), data
    for item in data:
        profile(item)
    assert data == ordered_profiles(context, aliases), data


@given(r"(Team Lead|Organiser) (.+) has signed in as (\w+)")
def sign_in(context, role, name, actor):
    client(context, actor)
    role = "team_lead" if role == "Team Lead" else "organiser"
    email = f"{actor}.{uuid4().hex}@example.test"
    credentials = {"email": email, "password": "fictional-test-password"}
    user = envelope(request(context, actor, "POST", "/users", json={
        **credentials, "name": name, "role": role,
    }), 201)
    assert user == {"identifier": identifier(user["identifier"]), "name": name, "role": role}
    response = request(context, actor, "POST", "/sessions", json=credentials)
    assert envelope(response, 201) == {"user": user}
    assert "session" in client(context, actor).cookies
    context.users[actor] = user


def create_profile(context, actor, kind, name, alias):
    response = request(context, actor, "POST", f"/{kind}s", json={"name": name})
    context.response = response
    context.pending_profile = (kind, name, alias)


def save_created_profile(context, alias):
    kind, name, expected_alias = context.pending_profile
    assert alias == expected_alias
    data = profile(envelope(context.response, 201))
    assert data["name"] == name
    assert context.response.headers["location"].endswith(f"/{kind}s/{data['identifier']}")
    context.ids[alias] = data["identifier"]
    context.profiles[alias] = (kind, data)


@given(r'(\w+) owns a (team|rider) named "([^"]+)" as (\w+)')
def owned_profile(context, actor, kind, name, alias):
    create_profile(context, actor, kind, name, alias)
    save_created_profile(context, alias)


@when(r'(\w+) creates a (team|rider) named "([^"]+)" as (\w+)')
def new_profile(context, actor, kind, name, alias):
    create_profile(context, actor, kind, name, alias)


@then(r"the created profile is (\w+)")
def created_profile(context, alias):
    save_created_profile(context, alias)


@given(r"a fresh unused identifier as (\w+)")
def missing_identifier(context, alias):
    context.ids[alias] = str(uuid4())


@when(r"(\w+) (GET|POST|PATCH|PUT)(?:es|s) (\S+)(?: with (.+))?")
def send_request(context, actor, method, path, payload):
    path = path.format_map(context.ids)
    kwargs = {} if payload is None else {"json": json.loads(payload)}
    context.response = request(context, actor, method, path, **kwargs)


@then(r"the API rejects the request with (\d+)")
def rejected(context, status):
    envelope(context.response, int(status))


@then(r'the profile (\w+) has been renamed to "([^"]+)"')
def renamed(context, alias, name):
    kind, old = context.profiles[alias]
    expected = {**old, "name": name}
    assert profile(envelope(context.response, 200)) == expected
    context.profiles[alias] = (kind, expected)


@then(r"(\w+) can read (\w+)")
def read_profile(context, actor, alias):
    kind, expected = context.profiles[alias]
    data = envelope(request(context, actor, "GET", f"/{kind}s/{context.ids[alias]}"), 200)
    assert profile(data) == expected


@then(r"(\w+)'s (teams|riders) are (.+)")
def read_profiles(context, actor, collection, aliases):
    data = envelope(request(context, actor, "GET", f"/me/{collection}"), 200)
    assert_profiles(context, data, aliases)


@given(r"(\w+) has associated (\w+) with (\w+)")
def associated(context, actor, rider, team):
    context.response = request(
        context, actor, "PUT",
        f"/teams/{context.ids[team]}/roster-memberships/{context.ids[rider]}",
    )
    association_response(context, rider, "201")


@then(r"the association returns (\w+) with (\d+)")
def association_response(context, rider, status):
    assert profile(envelope(context.response, int(status))) == context.profiles[rider][1]


@then(r"(\w+)'s roster for (\w+) is (.+)")
def read_roster(context, actor, team, aliases):
    data = envelope(request(
        context, actor, "GET", f"/teams/{context.ids[team]}/roster-memberships"
    ), 200)
    assert_profiles(context, data, aliases)


@then(r"(\w+) and (\w+) have distinct identifiers")
def distinct(context, first, second):
    assert context.ids[first] != context.ids[second]


def setup_pdf():
    """A minimal valid one-page PDF for fictional race setup."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << >> >>",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(pdf)
    pdf += b"xref\n0 4\n0000000000 65535 f \n"
    pdf += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    return pdf + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


@given(r"a planned edition with open registration as (\w+)")
def planned_edition(context, alias):
    actor = "edition_organiser"
    sign_in(context, "Organiser", "John Doe", actor)
    organiser = profile(envelope(request(
        context, actor, "POST", "/organisers", json={"name": "Sky Events"}
    ), 201))
    # A schedule well inside the publication window, relative to the test run.
    start = (datetime.now(timezone.utc) + timedelta(days=60)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )
    end = start.replace(hour=18)
    pdf = setup_pdf()
    name = f"Tour Sky {start.year}"
    draft = envelope(request(context, actor, "POST", "/editions",
        data={"name": name}, files={"setup_document": ("setup.pdf", pdf, "application/pdf")}
    ), 201)
    edition_id = identifier(draft["identifier"])
    assert draft["name"] == name and draft["status"] == "draft"
    assert draft["type"] == "one_day"
    assert draft["owner_user_identifier"] == context.users[actor]["identifier"]
    identifier(draft["race"]["identifier"])
    document = draft["setup_document"]
    identifier(document["identifier"])
    assert document["filename"] == "setup.pdf"
    assert document["size_bytes"] == len(pdf)
    assert document["media_type"] == "application/pdf"
    path = f"/editions/{edition_id}"
    setup = {
        "edition_year": start.year,
        "responsible_organiser_identifier": organiser["identifier"],
        "scheduled_start": start.isoformat(),
        "scheduled_end": end.isoformat(),
        "time_zone": "UTC",
        "route_text": "Sky Square to Cedar Park",
        "min_teams": 1, "max_teams": 10,
        "min_riders_per_team": 1, "max_riders_per_team": 3,
    }
    updated = envelope(request(context, actor, "PATCH", path, json=setup), 200)
    assert updated["identifier"] == edition_id and updated["status"] == "draft"
    planned = envelope(request(context, actor, "PATCH", path, json={"status": "planned"}), 200)
    assert planned["identifier"] == edition_id and planned["status"] == "planned"
    assert planned["responsible_organiser"] == organiser
    deadline = datetime.fromisoformat(planned["registration_deadline"])
    assert deadline == (start - timedelta(days=14)).replace(hour=0)
    assert deadline > datetime.now(timezone.utc)
    context.ids[alias] = edition_id


def selection_payload(context, aliases):
    return {"selected_rider_identifiers": [context.ids[name] for name in aliases.split(", ")]}


@when(r"(\w+) registers (\w+) in (\w+) selecting (.+)")
def register(context, actor, team, edition, aliases):
    path = f"/editions/{context.ids[edition]}/entries"
    context.pending_entry = (actor, team, edition)
    context.response = request(context, actor, "POST", path, json={
        "team_identifier": context.ids[team], **selection_payload(context, aliases)
    })


def assert_entry(context, data, alias, selection):
    actor, team, edition = context.entries[alias]
    assert data["identifier"] == context.ids[alias]
    assert data["edition_identifier"] == context.ids[edition]
    assert data["team_identifier"] == context.ids[team]
    assert data["representative_user_identifier"] == context.users[actor]["identifier"]
    assert data["status"] == "participating"
    assert data["team"] == context.profiles[team][1]
    assert data["details_frozen"] is False
    assert data["scheduling_conflicts"] == []
    assert_profiles(context, data["selected_riders"], selection)


@then(r"the entry is created as (\w+) with selection (.+)")
def entry_created(context, alias, selection):
    data = envelope(context.response, 201)
    context.ids[alias] = identifier(data["identifier"])
    context.entries[alias] = context.pending_entry
    assert_entry(context, data, alias, selection)
    assert context.response.headers["location"].endswith(f"/entries/{context.ids[alias]}")


@when(r"(\w+) replaces (\w+)'s selection with (.+)")
def replace_selection(context, actor, entry, aliases):
    context.response = request(context, actor, "PUT", f"/entries/{context.ids[entry]}/selection",
                               json=selection_payload(context, aliases))


@then(r"the entry (\w+) is returned with selection (.+)")
def entry_updated(context, alias, selection):
    assert_entry(context, envelope(context.response, 200), alias, selection)


@then(r"(\w+) can read (\w+) with selection (.+)")
def read_entry(context, actor, alias, selection):
    data = envelope(request(context, actor, "GET", f"/entries/{context.ids[alias]}"), 200)
    assert_entry(context, data, alias, selection)


@then(r"(\w+)'s entries are empty")
def no_entries(context, actor):
    assert envelope(request(context, actor, "GET", "/me/entries"), 200) == []
