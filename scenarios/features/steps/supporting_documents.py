from datetime import UTC, datetime, timedelta
from email.message import Message
from subprocess import run
from uuid import UUID, uuid4

import httpx
from behave import given, then, when


LIMIT = 10_485_760


def response_data(response, status):
    assert response.status_code == status, (response.status_code, response.text[:500])
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    field = "data" if status < 400 else "error"
    assert set(body) == {field, "status"}
    assert type(body["status"]) is int and body["status"] == status
    if field == "error":
        assert isinstance(body[field], str) and body[field].strip()
    return body[field]


def uuid(value):
    assert isinstance(value, str) and str(UUID(value)) == value
    return value


def pdf(label, size=None):
    # Pad the content stream with PDF whitespace, maintaining valid offsets.
    def build(padding):
        stream = f"BT /F1 12 Tf 20 100 Td ({label}) Tj ET\n".encode() + b" " * padding
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        ]
        result = b"%PDF-1.4\n"
        offsets = []
        for number, obj in enumerate(objects, 1):
            offsets.append(len(result))
            result += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
        xref = len(result)
        result += b"xref\n0 6\n0000000000 65535 f \n"
        result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
        return result + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()

    content = build(0)
    if size is not None:
        padding = size - len(content)
        content = build(padding)
        content = build(padding + size - len(content))
        assert len(content) == size
    return content


def attachment(kind):
    if kind == "missing":
        return None
    if kind == "non-PDF":
        # Deliberately claim PDF in filename and MIME type.
        return ("imposter.pdf", b"This is a plain text file.", "application/pdf")
    label = {
        "original": "Cedar Valley race supporting document",
        "maximum": "Revised Cedar Valley race document",
        "excess": "Oversized Cedar Valley race document",
        "mismatch": "Blue Heron Cycling finished second; Cedar Wheel Club won",
    }[kind]
    size = {"maximum": LIMIT, "excess": LIMIT + 1}.get(kind)
    return (f"{kind}.pdf", pdf(label, size), "application/pdf")


def client(context):
    base = context.config.userdata.get("api_base_url", "http://localhost:8000")
    actor = httpx.Client(base_url=base.rstrip("/") + "/api/v1/", timeout=20)
    context.add_cleanup(actor.close)
    return actor


def account(context, role, name):
    actor = client(context)
    credentials = {"email": f"{uuid4()}@example.test", "password": "Cedar-Valley-2027!"}
    user = response_data(actor.post("users", json={**credentials, "name": name, "role": role}), 201)
    assert user == {"identifier": uuid(user["identifier"]), "name": name, "role": role}
    assert response_data(actor.post("sessions", json=credentials), 201) == {"user": user}
    assert actor.cookies.get("session")
    return actor, user


def document_metadata(metadata, file, path):
    assert metadata == {
        "identifier": uuid(metadata["identifier"]),
        "filename": file[0], "size_bytes": len(file[1]), "media_type": "application/pdf",
        "href": "/api/v1/" + path,
    }
    assert type(metadata["size_bytes"]) is int


def assert_download(response, file, private):
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    disposition = Message()
    disposition["Content-Disposition"] = response.headers["content-disposition"]
    assert disposition.get_content_disposition() == "attachment"
    assert disposition.get_filename() == file[0]
    assert response.headers["x-content-type-options"].lower() == "nosniff"
    if private:
        assert "no-store" in [part.strip().lower() for part in response.headers["cache-control"].split(",")]
    assert response.content == file[1]


def multipart(part, file):
    # Force a multipart request even when the required file is absent.
    return {part: file} if file else {"unrelated": (None, "")}


def create(context, file):
    parts = {"name": (None, context.name)}
    if file:
        parts["setup_document"] = file
    return context.actors["owner"].post("editions", files=parts)


def edition(context):
    return response_data(context.actors["owner"].get(context.edition_path), 200)


def results(context):
    data = response_data(context.actors["owner"].get(context.race_path + "/results"), 200)
    assert data["race_identifier"] == context.race_id
    assert type(data["published"]) is bool and isinstance(data["items"], list)
    return data


def save_draft(context, response, file):
    data = response_data(response, 201)
    context.edition_path = "editions/" + uuid(data["identifier"])
    context.race_id = uuid(data["race"]["identifier"])
    context.race_path = "races/" + context.race_id
    context.paths = {"setup": context.edition_path + "/setup-document",
                     "results": context.race_path + "/results-document"}
    assert response.headers["location"] == "/api/v1/" + context.edition_path
    assert data == {"identifier": data["identifier"], "name": context.name, "type": "one_day",
                    "status": "draft", "owner_user_identifier": context.user["identifier"],
                    "race": {"identifier": context.race_id}, "setup_document": data["setup_document"]}
    document_metadata(data["setup_document"], file, context.paths["setup"])
    context.current = {"setup": file, "results": None}
    context.setup_public = False
    assert edition(context) == data
    assert_download(context.actors["owner"].get(context.paths["setup"]), file, True)


def patch(context, changes):
    return context.actors["owner"].patch(context.edition_path, json=changes,
                                         headers={"Content-Type": "application/merge-patch+json"})


def prepare_setup(context, start):
    owner = context.actors["owner"]
    organiser = response_data(owner.post("organisers", json={"name": "Cedar Valley Events"}), 201)
    assert organiser == {"identifier": uuid(organiser["identifier"]), "name": "Cedar Valley Events"}
    changes = {"edition_year": start.year, "responsible_organiser_identifier": organiser["identifier"],
               "scheduled_start": start.isoformat(), "scheduled_end": (start + timedelta(hours=4)).isoformat(),
               "time_zone": "UTC", "route_text": "Cedar Square to Heron Park",
               "min_teams": 2, "max_teams": 8, "min_riders_per_team": 1, "max_riders_per_team": 4}
    saved = response_data(patch(context, changes), 200)
    assert saved["status"] == "draft" and saved["responsible_organiser"] == organiser
    assert datetime.fromisoformat(saved["scheduled_start"]) == start
    assert saved["setup_document"] == edition(context)["setup_document"]
    return patch(context, {"status": "planned"})


@given("independent document owner, other organiser and visitor clients")
def actors(context):
    owner, context.user = account(context, "organiser", "Jane Doe")
    other, _ = account(context, "organiser", "Alex Doe")
    context.actors = {"owner": owner, "other organiser": other, "visitor": client(context)}
    context.name = "Cedar Valley Circuit " + uuid4().hex
    context.before_collection = response_data(owner.get("me/editions"), 200)
    assert context.before_collection == []


@when('the document owner creates a draft with a "{kind}" setup PDF')
def create_request(context, kind):
    context.attempted = attachment(kind)
    context.response = create(context, context.attempted)


@then("draft creation returns {status:d} and persists only a valid document")
def creation_result(context, status):
    if status == 201:
        save_draft(context, context.response, context.attempted)
        expected = [edition(context)]
    else:
        response_data(context.response, status)
        expected = context.before_collection
    assert response_data(context.actors["owner"].get("me/editions"), 200) == expected


@given("the document owner has a draft with a setup PDF")
def draft(context):
    file = attachment("original")
    save_draft(context, create(context, file), file)


@when('the {actor} uploads a "{kind}" {purpose} document')
def upload(context, actor, kind, purpose):
    context.before = edition(context) if purpose == "setup" else results(context)
    context.attempted = attachment(kind)
    context.response = context.actors[actor].put(context.paths[purpose], files=multipart("file", context.attempted))


@then("the {purpose} upload returns {status:d} and the current document is correct")
def upload_result(context, purpose, status):
    field = purpose + "_document"
    expected = context.before.copy()
    data = response_data(context.response, status)
    if status < 400:
        document_metadata(data, context.attempted, context.paths[purpose])
        if field in expected:
            assert data["identifier"] != expected[field]["identifier"]
        expected[field] = data
        context.current[purpose] = context.attempted
        if purpose == "results":
            expected["completion_requirements"] = {
                **expected["completion_requirements"], "results_document_present": True,
                "can_complete": not expected["completion_requirements"]["missing_result_entry_identifiers"],
            }
    actual = edition(context) if purpose == "setup" else results(context)
    assert actual == expected
    response = context.actors["owner"].get(context.paths[purpose])
    if context.current[purpose] is None:
        assert field not in actual
        response_data(response, 404)
    else:
        private = not context.setup_public if purpose == "setup" else not actual["published"]
        assert_download(response, context.current[purpose], private)


@when("the {actor} requests the {purpose} PDF")
def download_request(context, actor, purpose):
    context.response = context.actors[actor].get(context.paths[purpose])


@then("the document response is a {status:d} error")
def error(context, status):
    response_data(context.response, status)


@then("the current {purpose} PDF is downloaded {visibility}")
def download_result(context, purpose, visibility):
    assert_download(context.response, context.current[purpose], visibility == "privately")


@when("the document owner publishes the complete draft")
def publish(context):
    start = (datetime.now(UTC) + timedelta(days=60)).replace(hour=9, minute=0, second=0, microsecond=0)
    context.response = prepare_setup(context, start)


@when('the document owner requests Edition status "{status}"')
def transition(context, status):
    context.before_edition = edition(context)
    if status == "completed":
        context.before_results = results(context)
    context.response = patch(context, {"status": status})


@then("the Edition is {status}")
def state(context, status):
    data = response_data(context.response, 200)
    assert data["status"] == status
    if status == "planned":
        context.setup_public = True
    assert data == edition(context)
    document_metadata(data["setup_document"], context.current["setup"], context.paths["setup"])


def controlled_clock(context, instant):
    executable = context.config.userdata.get("document_clock_fixture")
    assert executable, (
        "Provide -D document_clock_fixture=/path/to/test-clock-executable "
        "for an isolated backend and database with a controllable server clock."
    )
    run([executable, instant.isoformat()], check=True, timeout=30)


@given("a published document Edition with two participating Teams {boundary}")
def published_edition(context, boundary):
    # Publication and registration happen 22 days before start. The same
    # authenticated sessions remain within their documented 30-day lifetime.
    start = (datetime.now(UTC) + timedelta(days=23)).replace(hour=9, minute=0, second=0, microsecond=0)
    controlled_clock(context, start - timedelta(days=22))
    context.add_cleanup(run, [context.config.userdata["document_clock_fixture"], "reset"],
                        check=True, timeout=30)
    draft(context)
    context.response = prepare_setup(context, start)
    state(context, "planned")
    lead, lead_user = account(context, "team_lead", "Morgan Doe")
    context.entries = []
    for team_name, rider_name in (
        ("Blue Heron Cycling", "Sam Doe"), ("Cedar Wheel Club", "Taylor Doe")
    ):
        team = response_data(lead.post("teams", json={"name": team_name}), 201)
        rider = response_data(lead.post("riders", json={"name": rider_name}), 201)
        assert team == {"identifier": uuid(team["identifier"]), "name": team_name}
        assert rider == {"identifier": uuid(rider["identifier"]), "name": rider_name}
        membership = lead.put(f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}")
        assert response_data(membership, 201) == rider
        entry = response_data(lead.post(context.edition_path + "/entries", json={
            "team_identifier": team["identifier"], "selected_rider_identifiers": [rider["identifier"]]
        }), 201)
        assert entry == {
            "identifier": uuid(entry["identifier"]), "edition_identifier": edition(context)["identifier"],
            "team_identifier": team["identifier"], "representative_user_identifier": lead_user["identifier"],
            "status": "participating", "team": team, "selected_riders": [rider],
            "details_frozen": False, "scheduling_conflicts": [],
        }
        context.entries.append(entry)
    offset = {"before start": -1, "at start": 0, "after start": 1}[boundary]
    controlled_clock(context, start + timedelta(seconds=offset))
    assert edition(context)["status"] == "confirmed"
    saved_entries = response_data(context.actors["owner"].get(context.edition_path + "/entries"), 200)
    assert saved_entries == [{**entry, "details_frozen": True} for entry in context.entries]
    assert results(context) == {
        "race_identifier": context.race_id, "published": False, "items": [],
        "completion_requirements": {
            "start_has_passed": offset > 0,
            "missing_result_entry_identifiers": sorted(item["identifier"] for item in context.entries),
            "results_document_present": False, "can_complete": False,
        },
    }


@given("a shared results PDF is prepared")
def prepared_pdf(context):
    upload(context, "owner", "original", "results")
    upload_result(context, "results", 201)


@given("both Team Results are prepared")
def prepared_results(context):
    context.result_items = []
    owner = context.actors["owner"]
    # Blue Heron wins and Cedar Wheel does not finish, contrary to the PDF.
    for entry, result in zip(context.entries, (
        {"outcome": "finished", "position": 1, "duration_seconds": "3600"},
        {"outcome": "did_not_finish"},
    )):
        path = context.race_path + "/results/" + entry["identifier"]
        item = response_data(owner.put(path, json=result), 201)
        assert item == {"entry_identifier": entry["identifier"], "team": entry["team"], **result}
        assert response_data(owner.get(path), 200) == item
        context.result_items.append(item)
    assert results(context) == {
        "race_identifier": context.race_id, "published": False, "items": context.result_items,
        "completion_requirements": {
            "start_has_passed": True, "missing_result_entry_identifiers": [],
            "results_document_present": False, "can_complete": False,
        },
    }


@then("completion is denied and the prepared results are unchanged")
def incomplete(context):
    response_data(context.response, 409)
    assert edition(context) == context.before_edition
    assert results(context) == context.before_results
    response_data(context.actors["visitor"].get(context.paths["results"]), 404)


@then("the visitor reads all Team Results with the one shared document")
def public_results(context):
    visitor = context.actors["visitor"]
    data = response_data(visitor.get(context.race_path + "/results"), 200)
    metadata = results(context)["results_document"]
    document_metadata(metadata, context.current["results"], context.paths["results"])
    assert data == {"race_identifier": context.race_id, "published": True,
                    "items": context.result_items, "results_document": metadata}
    for item in data["items"]:
        path = context.race_path + "/results/" + item["entry_identifier"]
        assert response_data(visitor.get(path), 200) == item
    assert_download(visitor.get(metadata["href"].removeprefix("/api/v1/")),
                    context.current["results"], False)
