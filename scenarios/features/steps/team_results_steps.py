"""HTTP acceptance steps with an externally controlled isolated fixture clock."""
import json
import shlex
import subprocess
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
from behave import given, then, when


FINISHED = {"outcome": "finished", "position": 1, "duration_seconds": "16338"}
DNF = {"outcome": "did_not_finish"}


def envelope(response, status):
    assert response.status_code == status, (
        response.request.method, str(response.request.url), response.status_code, response.text
    )
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    key = "error" if status >= 400 else "data"
    assert set(body) == {key, "status"}
    assert type(body["status"]) is int and body["status"] == status
    if key == "error":
        assert isinstance(body[key], str) and body[key].strip()
    return body[key]


def identifier(value):
    assert isinstance(value, str) and str(UUID(value)) == value
    return value


def client(context):
    url = context.config.userdata.get("api_base_url", "http://localhost:8000")
    actor = httpx.Client(base_url=url.rstrip("/") + "/api/v1/", timeout=10)
    context.add_cleanup(actor.close)
    return actor


def account(context, role, name):
    actor = client(context)
    credentials = {"email": f"{uuid4()}@example.test", "password": "Cedar-Race-2027!"}
    user = envelope(actor.post("users", json={**credentials, "name": name, "role": role}), 201)
    assert user == {"identifier": identifier(user["identifier"]), "name": name, "role": role}
    assert envelope(actor.post("sessions", json=credentials), 201) == {"user": user}
    assert actor.cookies.get("session")
    return actor, user


def patch(actor, path, changes):
    return envelope(actor.patch(path, json=changes,
                                headers={"Content-Type": "application/merge-patch+json"}), 200)


def clock(context, instant):
    subprocess.run([*context.clock_command, instant.isoformat()], check=True, timeout=30)
    context.fixture_now = instant


def pdf():
    # Minimal valid PDF containing a single empty page.
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] >>",
    ]
    data = b"%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 4\n0000000000 65535 f \n"
    for offset in offsets:
        data += f"{offset:010d} 00000 n \n".encode()
    return data + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


def edition(context, name):
    draft = envelope(context.owner.post("editions", files={
        "name": (None, name),
        "setup_document": ("setup.pdf", pdf(), "application/pdf"),
    }), 201)
    path = "editions/" + identifier(draft["identifier"])
    assert draft["status"] == "draft"
    assert draft["owner_user_identifier"] == context.owner_user["identifier"]
    race = identifier(draft["race"]["identifier"])
    setup = patch(context.owner, path, {
        "edition_year": context.start.year,
        "responsible_organiser_identifier": context.organiser,
        "scheduled_start": context.start.isoformat(),
        "scheduled_end": context.end.isoformat(),
        "time_zone": "Etc/UTC",
        "route_text": "Cedar Park to Sky Square",
        "min_teams": 1, "max_teams": 8,
        "min_riders_per_team": 1, "max_riders_per_team": 3,
    })
    assert setup["race"]["identifier"] == race
    assert datetime.fromisoformat(setup["scheduled_start"]) == context.start
    assert datetime.fromisoformat(setup["scheduled_end"]) == context.end
    assert patch(context.owner, path, {"status": "planned"})["status"] == "planned"
    return path, "races/" + race + "/results"


def entry(context, edition_path, number):
    lead = context.lead
    team = envelope(lead.post("teams", json={"name": f"Cedar Cycling {number}"}), 201)
    rider = envelope(lead.post("riders", json={"name": f"Alex Rider {number}"}), 201)
    team_id, rider_id = identifier(team["identifier"]), identifier(rider["identifier"])
    assert envelope(lead.put(f"teams/{team_id}/roster-memberships/{rider_id}"), 201) == rider
    result = envelope(lead.post(edition_path + "/entries", json={
        "team_identifier": team_id, "selected_rider_identifiers": [rider_id],
    }), 201)
    identifier(result["identifier"])
    assert result["edition_identifier"] == edition_path.split("/")[-1]
    assert result["team"] == team and result["selected_riders"] == [rider]
    assert result["representative_user_identifier"] == context.lead_user["identifier"]
    assert result["status"] == "participating"
    return result


@given('an independent results Edition with "{entry_status}" entries')
def setup(context, entry_status):
    context.owner, context.owner_user = account(context, "organiser", "Jane Doe")
    command = context.config.userdata.get("results_clock_command")
    assert command, "An isolated backend fixture clock is required: see scenarios/README.md."
    context.clock_command = shlex.split(command)
    context.add_cleanup(subprocess.run, [*context.clock_command, "reset"], check=True, timeout=30)
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0)
    clock(context, tomorrow)
    context.start = tomorrow + timedelta(days=22)
    context.end = context.start + timedelta(hours=6)
    context.lead, context.lead_user = account(context, "team_lead", "John Doe")
    context.other, _ = account(context, "organiser", "Morgan Doe")
    context.anonymous = client(context)
    organiser = envelope(context.owner.post("organisers", json={"name": "Cedar Events"}), 201)
    context.organiser = identifier(organiser["identifier"])
    context.edition_path, context.results_path = edition(context, "Cedar Circuit")
    context.entries = [entry(context, context.edition_path, n) for n in range(1, 5)]
    other_path, context.other_results_path = edition(context, "Sky Circuit")
    context.other_entry = entry(context, other_path, 5)
    if entry_status != "participating":
        if entry_status == "disqualified":
            clock(context, context.start - timedelta(days=1))
        updated = patch(context.lead, "entries/" + context.entries[0]["identifier"], {"status": "withdraw"})
        assert updated["status"] == entry_status
        context.entries[0] = updated
    context.expected = {}
    context.document = None
    context.final = None


@given('the results fixture clock is "{time}"')
def result_time(context, time):
    offset = {"before start": -1, "exactly start": 0, "after start": 1}[time]
    clock(context, context.start + timedelta(seconds=offset))
    saved = envelope(context.owner.get(context.edition_path), 200)
    assert saved["status"] == "confirmed"
    assert datetime.fromisoformat(saved["scheduled_start"]) == context.start
    assert datetime.fromisoformat(saved["scheduled_end"]) > context.fixture_now
    verify_results(context)


def detail(context, entry_id):
    return context.results_path + "/" + entry_id


def item(entry_data, payload):
    return {"entry_identifier": entry_data["identifier"], "team": entry_data["team"], **payload}


def write(context, actor, number, payload):
    context.target = context.entries[number - 1]
    context.payload = payload
    context.response = actor.put(detail(context, context.target["identifier"]), json=payload)


def verify_results(context):
    expected = sorted(context.expected.values(), key=lambda row: (
        row["outcome"] == "did_not_finish", row.get("position", 0), row["entry_identifier"]
    ))
    missing = sorted(e["identifier"] for e in context.entries
                     if e["status"] == "participating" and e["identifier"] not in context.expected)
    started = context.fixture_now > context.start
    collection = {
        "race_identifier": context.results_path.split("/")[1],
        "published": context.final == "completed",
        "items": expected,
        "completion_requirements": {
            "start_has_passed": started,
            "missing_result_entry_identifiers": missing,
            "results_document_present": context.document is not None,
            "can_complete": started and not missing and context.document is not None and context.final is None,
        },
    }
    if context.document is not None:
        collection["results_document"] = context.document
    actual = envelope(context.owner.get(context.results_path), 200)
    assert actual == collection
    for row in actual["items"]:
        if row["outcome"] == "finished":
            assert type(row["position"]) is int and isinstance(row["duration_seconds"], str)
    for e in context.entries:
        entry_id = e["identifier"]
        response = context.owner.get(detail(context, entry_id))
        if entry_id in context.expected:
            assert envelope(response, 200) == context.expected[entry_id]
        else:
            envelope(response, 404)


@when("the owner writes result '{payload}' for entry {number:d}")
def owner_write(context, payload, number):
    write(context, context.owner, number, json.loads(payload))


@then("the result write returns {status:d} and the owner reads the expected results")
def check_write(context, status):
    actual = envelope(context.response, status)
    if status in (200, 201):
        expected = item(context.target, context.payload)
        assert actual == expected
        if context.payload["outcome"] == "finished":
            assert type(actual["position"]) is int
            assert isinstance(actual["duration_seconds"], str)
        if status == 201:
            assert context.response.headers["location"] == "/api/v1/" + detail(context, context.target["identifier"])
        context.expected[context.target["identifier"]] = expected
    verify_results(context)
    if hasattr(context, "rejected_entry_id"):
        envelope(context.owner.get(detail(context, context.rejected_entry_id)), 404)
        envelope(context.owner.get(context.other_results_path + "/" + context.other_entry["identifier"]), 404)


@given("the owner has a prepared finished result for entry 1")
def prepared(context):
    write(context, context.owner, 1, FINISHED)
    check_write(context, 201)


@given('the results Edition is "{state}" with prepared results')
def final_edition(context, state):
    for number in range(1, 5):
        write(context, context.owner, number, FINISHED)
        check_write(context, 201)
    if state == "completed":
        path = context.results_path + "-document"
        document = envelope(context.owner.put(path, files={"file": ("results.pdf", pdf(), "application/pdf")}), 201)
        assert document == {
            "identifier": identifier(document["identifier"]), "filename": "results.pdf",
            "size_bytes": len(pdf()), "media_type": "application/pdf", "href": "/api/v1/" + path,
        }
        context.document = document
    assert patch(context.owner, context.edition_path, {"status": state})["status"] == state
    context.final = state


@when('the owner writes a DNF result for a "{target}" entry')
def wrong_entry(context, target):
    entry_id = str(uuid4()) if target == "unknown" else context.other_entry["identifier"]
    context.response = context.owner.put(detail(context, entry_id), json=DNF)
    context.rejected_entry_id = entry_id


@when('the "{actor}" writes a DNF result for entry {number:d}')
def unauthorized(context, actor, number):
    actors = {"anonymous": context.anonymous, "other organiser": context.other, "team lead": context.lead}
    write(context, actors[actor], number, DNF)


@when("anonymous, other Organiser and Team Lead visitors request the individual result and collection")
def visitor_requests(context):
    context.visitor_responses = [
        actor.get(path)
        for actor in (context.anonymous, context.other, context.lead)
        for path in (detail(context, context.entries[0]["identifier"]), context.results_path)
    ]


@then("all private results reads return 404")
def private_results(context):
    for response in context.visitor_responses:
        envelope(response, 404)
    verify_results(context)
