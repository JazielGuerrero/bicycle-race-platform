"""Cancellation acceptance tests through the documented HTTP interface."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from behave import given, then, when, use_step_matcher

use_step_matcher("parse")
UTC = timezone.utc
# A valid single-page PDF, with offsets calculated from its bytes.
def pdf(label):
    stream = f"BT /F1 12 Tf 20 100 Td ({label}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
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


SETUP = ("cedar-setup.pdf", pdf("Cedar Circuit setup"), "application/pdf")
REVISED = ("cedar-revised.pdf", pdf("Revised Cedar Circuit setup"), "application/pdf")
RESULTS = ("cedar-results.pdf", pdf("Blue Heron Cycling - first place"), "application/pdf")


def envelope(response, expected):
    assert response.status_code == expected, (
        response.request.method, str(response.request.url), response.status_code, response.text
    )
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    key = "error" if expected >= 400 else "data"
    assert set(body) == {key, "status"}
    assert type(body["status"]) is int and body["status"] == expected
    if key == "error":
        assert isinstance(body[key], str) and body[key].strip()
    return body[key]


def uuid(value):
    assert isinstance(value, str) and str(UUID(value)) == value
    return value


def client(context):
    base = context.config.userdata.get("api_base_url", "http://localhost:8000")
    actor = httpx.Client(base_url=base.rstrip("/") + "/api/v1/", timeout=10)
    context.add_cleanup(actor.close)
    return actor


def login(actor, credentials, role):
    data = envelope(actor.post("sessions", json=credentials), 201)
    user = data["user"]
    assert set(data) == {"user"}
    assert set(user) == {"identifier", "name", "role"} and user["role"] == role
    uuid(user["identifier"])
    assert actor.cookies.get("session")
    return user


def account(context, role, name):
    actor = client(context)
    credentials = {"email": f"{uuid4()}@example.test", "password": "CedarCircuit2027!"}
    user = envelope(actor.post("users", json={**credentials, "role": role, "name": name}), 201)
    assert user == {"identifier": uuid(user["identifier"]), "role": role, "name": name}
    assert login(actor, credentials, role) == user
    return actor, user


def patch(actor, path, changes):
    return actor.patch(path, json=changes, headers={"Content-Type": "application/merge-patch+json"})


def metadata(document, path, upload):
    assert document == {
        "identifier": uuid(document["identifier"]), "filename": upload[0],
        "size_bytes": len(upload[1]), "media_type": "application/pdf", "href": "/api/v1/" + path,
    }


def download(actor, path, document, private=False):
    response = actor.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert disposition.split(";")[0].lower() == "attachment" and document["filename"] in disposition
    assert response.headers["x-content-type-options"] == "nosniff"
    if private:
        assert "no-store" in response.headers["cache-control"].lower()
    assert response.content.startswith(b"%PDF-") and len(response.content) == document["size_bytes"]
    return response.content


def create_draft(context, name, upload):
    response = context.owner.post("editions", files={"name": (None, name), "setup_document": upload})
    data = envelope(response, 201)
    path = "editions/" + uuid(data["identifier"])
    assert response.headers["location"] == "/api/v1/" + path
    metadata(data["setup_document"], path + "/setup-document", upload)
    assert data == {
        "identifier": data["identifier"], "name": name, "type": "one_day", "status": "draft",
        "owner_user_identifier": context.user["identifier"],
        "race": {"identifier": uuid(data["race"]["identifier"])},
        "setup_document": data["setup_document"],
    }
    return path, data


def setup(context, path, draft, revised=False):
    name = "Cedar Circuit Events"
    organiser = envelope(context.owner.post("organisers", json={"name": name}), 201)
    assert organiser == {"identifier": uuid(organiser["identifier"]), "name": name}
    day = datetime.now(UTC).date() + timedelta(days=60)
    proposed = {
        "edition_year": day.year, "responsible_organiser_identifier": organiser["identifier"],
        "scheduled_start": f"{day}T09:00:00+00:00", "scheduled_end": f"{day}T18:00:00+00:00",
        "time_zone": "UTC", "route_text": "Cedar Park to Riverside" if revised else "Cedar Park loop",
        "min_teams": 4, "max_teams": 10, "min_riders_per_team": 1, "max_riders_per_team": 3,
    }
    data = envelope(patch(context.owner, path, proposed), 200)
    expected = {**draft, **{k: v for k, v in proposed.items()
                          if k not in {"responsible_organiser_identifier", "route_text"}},
                "responsible_organiser": organiser, "race": {**draft["race"], "route_text": proposed["route_text"]}}
    expected["registration_deadline"] = f"{day - timedelta(days=14)}T00:00:00+00:00"
    for key in ("scheduled_start", "scheduled_end", "registration_deadline"):
        assert datetime.fromisoformat(data[key]) == datetime.fromisoformat(expected[key])
        assert datetime.fromisoformat(data[key]).utcoffset() == timedelta(0)
        expected[key] = data[key]
    assert data == expected
    return data


def edition_list(actor, path):
    items = envelope(actor.get(path), 200)
    assert isinstance(items, list)
    for item in items:
        uuid(item["identifier"])
        uuid(item["race"]["identifier"])
        assert item["type"] == "one_day"
        assert item["status"] in {"draft", "planned", "confirmed", "completed", "cancelled"}
    assert items == sorted(items, key=lambda item: (
        "scheduled_start" not in item,
        datetime.fromisoformat(item["scheduled_start"]) if "scheduled_start" in item else datetime.max.replace(tzinfo=UTC),
        item["identifier"],
    ))
    return items


def same_edition(context, expected):
    assert envelope(context.owner.get(context.path), 200) == expected
    assert [item for item in edition_list(context.owner, "me/editions")
            if item["identifier"] == expected["identifier"]] == [expected]
    assert download(context.owner, context.path + "/setup-document", expected["setup_document"],
                    private=not context.published) == context.setup_bytes


def public_visibility(context, path, expected, published, pdf_bytes):
    items = edition_list(context.visitor, "editions")
    assert all("owner_user_identifier" not in item and item["status"] != "draft" for item in items)
    matches = [item for item in items if item["identifier"] == expected["identifier"]]
    if published:
        public = {k: v for k, v in expected.items() if k != "owner_user_identifier"}
        assert matches == [public]
        assert envelope(context.visitor.get(path), 200) == public
        assert download(context.visitor, path + "/setup-document", public["setup_document"]) == pdf_bytes
    else:
        assert matches == []
        envelope(context.visitor.get(path), 404)
        envelope(context.visitor.get(path + "/setup-document"), 404)


def fixture(context, phase):
    # The fixture runner provisions independent records and controls the server/database clock
    # outside the HTTP interface (see cancellation-fixtures.md).
    filename = context.config.userdata.get("cancellation_fixtures")
    assert filename, "Time-controlled cancellation fixtures not supplied; see cancellation-fixtures.md"
    spec = json.loads(Path(filename).read_text())[phase]
    context.owner = client(context)
    context.user = login(context.owner, spec["owner"], "organiser")
    context.path = "editions/" + uuid(spec["edition_identifier"])
    data = envelope(context.owner.get(context.path), 200)
    now = datetime.fromisoformat(spec["scenario_time"])
    deadline = datetime.fromisoformat(data["registration_deadline"])
    start = datetime.fromisoformat(data["scheduled_start"])
    assert data["owner_user_identifier"] == context.user["identifier"]
    assert data["status"] == "confirmed" and data["type"] == "one_day"
    uuid(data["race"]["identifier"])
    if phase == "at registration deadline":
        assert now == deadline < start
    elif phase in ("confirmed before start", "confirmed before start without cancellation"):
        assert deadline < now < start
    else:
        assert deadline < start < now
    if phase == "prepared results":
        context.lead = client(context)
        context.lead_user = login(context.lead, spec["lead"], "team_lead")
    return data


@given('an isolated cancellation Edition in "{phase}"')
def cancellation_edition(context, phase):
    context.visitor = client(context)
    context.published = phase != "draft"
    if phase in ("draft", "planned"):
        context.owner, context.user = account(context, "organiser", "Jane Doe")
        context.path, data = create_draft(context, "Cedar Circuit", SETUP)
        # Complete draft setup so even a valid publish would otherwise succeed.
        data = setup(context, context.path, data)
        if phase == "planned":
            planned = envelope(patch(context.owner, context.path, {"status": "planned"}), 200)
            assert planned == {**data, "status": "planned"}
            data = planned
    else:
        data = fixture(context, phase)
    context.before = data
    if phase == "planned":
        assert entries(context.owner, context.path + "/entries") == []
        assert data["min_teams"] > 0
    context.race = "races/" + uuid(data["race"]["identifier"])
    context.setup_bytes = download(context.owner, context.path + "/setup-document", data["setup_document"],
                                   private=not context.published)
    if phase in ("draft", "planned"):
        assert context.setup_bytes == SETUP[1]
    same_edition(context, data)
    public_visibility(context, context.path, data, context.published, context.setup_bytes)


@when("its owner requests cancellation")
def cancel(context):
    context.response = patch(context.owner, context.path, {"status": "cancelled"})


@then("the Edition is cancelled without changing its setup")
def cancelled(context):
    context.cancelled = {**context.before, "status": "cancelled"}
    assert envelope(context.response, 200) == context.cancelled
    same_edition(context, context.cancelled)


@then("its previous public visibility is preserved")
def visibility(context):
    public_visibility(context, context.path, context.cancelled, context.published, context.setup_bytes)


@given("its owner has cancelled it")
def cancelled_precondition(context):
    cancel(context)
    cancelled(context)
    visibility(context)


def entries(actor, path):
    data = envelope(actor.get(path), 200)
    assert isinstance(data, list)
    for item in data:
        assert set(item) == {"identifier", "edition_identifier", "team_identifier", "representative_user_identifier",
                             "status", "team", "selected_riders", "details_frozen", "scheduling_conflicts"}
        for key in ("identifier", "edition_identifier", "team_identifier", "representative_user_identifier"):
            uuid(item[key])
        assert item["team"]["identifier"] == item["team_identifier"]
        assert item["status"] in {"participating", "withdraw", "disqualified"}
        assert type(item["details_frozen"]) is bool
        assert item["selected_riders"] == sorted(item["selected_riders"], key=profile_order)
        assert item["scheduling_conflicts"] == sorted(item["scheduling_conflicts"])
        for rider in item["selected_riders"]:
            uuid(rider["identifier"])
            assert isinstance(rider["name"], str) and rider["name"]
    assert data == sorted(data, key=lambda item: (item["team"]["name"].casefold(), item["identifier"]))
    return data


def profile_order(item):
    return item["name"].casefold(), item["identifier"]


@given("fewer participating Teams than the desired minimum")
def insufficient(context):
    data = entries(context.owner, context.path + "/entries")
    assert sum(item["status"] == "participating" for item in data) < context.before["min_teams"]
    context.initial_entries = data


@when("the owner reads the Edition without requesting cancellation")
def read_only(context):
    context.response = context.owner.get(context.path)


@then('its status remains "{status}" despite insufficient participation')
def remains(context, status):
    assert envelope(context.response, 200) == context.before
    assert context.before["status"] == status
    same_edition(context, context.before)
    assert entries(context.owner, context.path + "/entries") == context.initial_entries


def profile(actor, resource, name):
    result = envelope(actor.post(resource, json={"name": name}), 201)
    assert result == {"identifier": uuid(result["identifier"]), "name": name}
    return result


@given("the Team Lead has a participating entry, a withdrawn entry and an unregistered Team")
def participation(context):
    context.lead, context.lead_user = account(context, "team_lead", "Alex Doe")
    context.teams = []
    context.riders = []
    for team_name, rider_name in (("Blue Heron Cycling", "John Doe"), ("Cedar Wheel Club", "Sam Doe"),
                                  ("Riverside Cycling", "Morgan Doe")):
        team = profile(context.lead, "teams", team_name)
        rider = profile(context.lead, "riders", rider_name)
        envelope(context.lead.put(f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}"), 201)
        context.teams.append(team)
        context.riders.append(rider)
    extra = profile(context.lead, "riders", "Kim Doe")
    envelope(context.lead.put(f"teams/{context.teams[0]['identifier']}/roster-memberships/{extra['identifier']}"), 201)
    context.extra = extra
    created = []
    for team, rider in zip(context.teams[:2], context.riders[:2]):
        data = envelope(context.lead.post(context.path + "/entries", json={
            "team_identifier": team["identifier"], "selected_rider_identifiers": [rider["identifier"]],
        }), 201)
        assert data == {
            "identifier": uuid(data["identifier"]), "edition_identifier": context.before["identifier"],
            "team_identifier": team["identifier"], "representative_user_identifier": context.lead_user["identifier"],
            "status": "participating", "team": team, "selected_riders": [rider],
            "details_frozen": False, "scheduling_conflicts": [],
        }
        created.append(data)
    withdrawn = envelope(patch(context.lead, "entries/" + created[1]["identifier"], {"status": "withdraw"}), 200)
    assert withdrawn == {**created[1], "status": "withdraw"}
    context.active, context.withdrawn = created[0], withdrawn
    assert entries(context.owner, context.path + "/entries") == [context.active, context.withdrawn]
    assert entries(context.lead, "me/entries") == [context.active, context.withdrawn]


@then("all entries remain unchanged")
def frozen_entries(context):
    expected = [{**item, "details_frozen": True, "scheduling_conflicts": []}
                for item in (context.active, context.withdrawn)]
    assert entries(context.owner, context.path + "/entries") == expected
    assert entries(context.lead, "me/entries") == expected
    for item in expected:
        assert envelope(context.lead.get("entries/" + item["identifier"]), 200) == item


@when('the owner attempts "{mutation}" on the cancelled Edition')
def owner_mutation(context, mutation):
    patches = {"setup name": {"name": "Revised Cedar Circuit"},
               "route": {"route_text": "Cedar Park to Riverside"},
               "limits": {"min_teams": 3},
               "schedule": {"scheduled_start": context.before["scheduled_start"],
                            "scheduled_end": (datetime.fromisoformat(context.before["scheduled_end"]) -
                                              timedelta(hours=1)).isoformat()},
               "publish": {"status": "planned"}, "return to draft": {"status": "draft"},
               "cancel again": {"status": "cancelled"}, "complete": {"status": "completed"}}
    if mutation in patches:
        context.response = patch(context.owner, context.path, patches[mutation])
    elif mutation == "setup PDF":
        context.response = context.owner.put(context.path + "/setup-document", files={"file": REVISED})
    elif mutation == "results PDF":
        context.response = context.owner.put(context.race + "/results-document", files={"file": REVISED})
    else:
        assert mutation == "result"
        context.response = context.owner.put(context.result_path, json={"outcome": "did_not_finish"})


@when('the Team Lead attempts "{mutation}" on the cancelled Edition')
def lead_mutation(context, mutation):
    active = "entries/" + context.active["identifier"]
    withdrawn = "entries/" + context.withdrawn["identifier"]
    if mutation == "registration":
        context.response = context.lead.post(context.path + "/entries", json={
            "team_identifier": context.teams[2]["identifier"],
            "selected_rider_identifiers": [context.riders[2]["identifier"]],
        })
    elif mutation == "selection":
        context.response = context.lead.put(active + "/selection", json={
            "selected_rider_identifiers": [context.extra["identifier"]],
        })
    elif mutation == "withdrawal":
        context.response = patch(context.lead, active, {"status": "withdraw"})
    else:
        assert mutation == "re-entry"
        context.response = patch(context.lead, withdrawn, {"status": "participating",
            "selected_rider_identifiers": [context.riders[1]["identifier"]] })


@then("the mutation is rejected with 409 and the cancelled state is unchanged")
def mutation_rejected(context):
    envelope(context.response, 409)
    same_edition(context, context.cancelled)


@given("the owner has prepared a result and shared results PDF")
def prepare_results(context):
    data = entries(context.owner, context.path + "/entries")
    assert len(data) == 1 and data[0]["status"] == "participating"
    entry = data[0]
    assert entry["representative_user_identifier"] == context.lead_user["identifier"]
    assert entry["details_frozen"] is True
    assert entries(context.lead, "me/entries") == data
    context.result_path = context.race + "/results/" + entry["identifier"]
    result = {"outcome": "finished", "position": 1, "duration_seconds": "16338"}
    context.saved_result = {"entry_identifier": entry["identifier"], "team": entry["team"], **result}
    assert envelope(context.owner.put(context.result_path, json=result), 201) == context.saved_result
    context.results_doc = envelope(context.owner.put(context.race + "/results-document", files={"file": RESULTS}), 201)
    metadata(context.results_doc, context.race + "/results-document", RESULTS)
    context.saved_entries = data
    assert_results(context, can_complete=True)


def assert_results(context, can_complete):
    assert envelope(context.owner.get(context.result_path), 200) == context.saved_result
    assert envelope(context.owner.get(context.race + "/results"), 200) == {
        "race_identifier": context.before["race"]["identifier"], "published": False,
        "items": [context.saved_result], "results_document": context.results_doc,
        "completion_requirements": {"start_has_passed": True, "missing_result_entry_identifiers": [],
                                    "results_document_present": True, "can_complete": can_complete},
    }
    assert download(context.owner, context.race + "/results-document", context.results_doc, private=True) == RESULTS[1]
    for path in (context.race + "/results", context.result_path, context.race + "/results-document"):
        envelope(context.visitor.get(path), 404)
        envelope(context.lead.get(path), 404)
    assert entries(context.owner, context.path + "/entries") == context.saved_entries


@then("the prepared result and PDF remain private and unchanged")
def private_results(context):
    assert_results(context, can_complete=False)


@given('an independent cancellation actor "{actor}"')
def other_actor(context, actor):
    if actor == "public visitor":
        context.other = context.visitor
    else:
        role = "organiser" if actor == "other organiser" else "team_lead"
        context.other, _ = account(context, role, "Morgan Doe")


@when("that actor requests cancellation")
def unauthorized(context):
    context.response = patch(context.other, context.path, {"status": "cancelled"})


@then("cancellation is denied with {status:d} and the Edition is unchanged")
def denied(context, status):
    envelope(context.response, status)
    same_edition(context, context.before)
    public_visibility(context, context.path, context.before, context.published, context.setup_bytes)


@when("the owner attempts to change its published setup")
def published_edit(context):
    context.response = patch(context.owner, context.path, {"route_text": "Cedar Park to Riverside"})


@then("the published setup change is rejected and the Edition is unchanged")
def edit_denied(context):
    denied(context, 409)


@when("the owner creates a replacement Edition with revised setup")
def replacement(context):
    context.new_path, context.replacement = create_draft(context, "Revised Cedar Circuit", REVISED)


@then("a distinct private draft with a new Race is created")
def new_draft(context):
    assert context.replacement["identifier"] != context.cancelled["identifier"]
    assert context.replacement["race"]["identifier"] != context.cancelled["race"]["identifier"]
    assert envelope(context.owner.get(context.new_path), 200) == context.replacement
    assert download(context.owner, context.new_path + "/setup-document",
                    context.replacement["setup_document"], private=True) == REVISED[1]
    public_visibility(context, context.new_path, context.replacement, False, REVISED[1])
    same_edition(context, context.cancelled)


@when("the owner attempts to publish the incomplete replacement")
def incomplete_publish(context):
    context.response = patch(context.owner, context.new_path, {"status": "planned"})


@then("publication is rejected with 422 and the replacement is unchanged")
def incomplete_denied(context):
    envelope(context.response, 422)
    new_draft(context)


@when("the owner saves complete revised setup and publishes the replacement")
def publish_replacement(context):
    context.replacement = setup(context, context.new_path, context.replacement, revised=True)
    context.response = patch(context.owner, context.new_path, {"status": "planned"})


@then("the replacement is planned and public while the cancelled Edition is unchanged")
def replacement_planned(context):
    expected = {**context.replacement, "status": "planned"}
    assert envelope(context.response, 200) == expected
    assert envelope(context.owner.get(context.new_path), 200) == expected
    assert [item for item in edition_list(context.owner, "me/editions")
            if item["identifier"] == expected["identifier"]] == [expected]
    public_visibility(context, context.new_path, expected, True, REVISED[1])
    same_edition(context, context.cancelled)
    visibility(context)
