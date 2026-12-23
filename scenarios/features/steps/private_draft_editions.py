from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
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
REPLACEMENT = ("sky-revised.pdf", pdf("Sky Circuit revised setup"), "application/pdf")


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


def create(context, missing=None):
    parts = {}
    if missing != "name":
        parts["name"] = (None, context.name)
    if missing != "setup_document":
        parts["setup_document"] = ORIGINAL
    return context.owner.post("editions", files=parts)


def document(metadata, attachment, path):
    filename, content, media_type = attachment
    assert metadata == {
        "identifier": identifier(metadata["identifier"]),
        "filename": filename,
        "size_bytes": len(content),
        "media_type": media_type,
        "href": "/api/v1/" + path + "/setup-document",
    }


def download(context, attachment):
    response = context.owner.get(context.path + "/setup-document")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert disposition.split(";")[0].lower() == "attachment"
    assert attachment[0] in disposition
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in response.headers["cache-control"].lower()
    assert response.content == attachment[1]


def edition_collection(response):
    items = envelope(response, 200)
    assert isinstance(items, list)
    for item in items:
        identifier(item["identifier"])
        identifier(item["race"]["identifier"])
        assert item["type"] == "one_day"
        assert item["status"] in {"draft", "planned", "confirmed", "completed", "cancelled"}

    def order(item):
        start = item.get("scheduled_start")
        return (start is None, datetime.fromisoformat(start) if start else datetime.max.replace(tzinfo=UTC),
                item["identifier"])

    assert items == sorted(items, key=order)
    return items


def persisted(context, expected):
    assert envelope(context.owner.get(context.path), 200) == expected
    items = edition_collection(context.owner.get("me/editions"))
    assert [item for item in items if item["identifier"] == expected["identifier"]] == [expected]


def initial(context, response):
    edition = envelope(response, 201)
    edition_id = identifier(edition["identifier"])
    context.path = "editions/" + edition_id
    assert response.headers["location"] == "/api/v1/" + context.path
    document(edition["setup_document"], ORIGINAL, context.path)
    assert edition == {
        "identifier": edition_id,
        "name": context.name,
        "type": "one_day",
        "status": "draft",
        "owner_user_identifier": context.user["identifier"],
        "race": {"identifier": identifier(edition["race"]["identifier"])},
        "setup_document": edition["setup_document"],
    }
    context.saved = edition
    persisted(context, edition)


def merge_patch(actor, path, changes):
    return actor.patch(path, json=changes, headers={"Content-Type": "application/merge-patch+json"})


def proposed_setup(context, days):
    organiser_name = "Sky Circuit Events"
    organiser = envelope(context.owner.post("organisers", json={"name": organiser_name}), 201)
    assert organiser == {"identifier": identifier(organiser["identifier"]), "name": organiser_name}
    identities = envelope(context.owner.get("me/organisers"), 200)
    assert identities == [organiser]
    # Anchor each scenario once, choosing dates safely on either side of each deadline.
    race_date = context.today + timedelta(days=days)
    zone = ZoneInfo("Europe/Paris")
    start = datetime(race_date.year, race_date.month, race_date.day, 9, tzinfo=zone).isoformat()
    end = datetime(race_date.year, race_date.month, race_date.day, 18, tzinfo=zone).isoformat()
    changes = {
        "name": f"Sky Circuit {race_date.year}",
        "edition_year": race_date.year,
        "responsible_organiser_identifier": organiser["identifier"],
        "scheduled_start": start,
        "scheduled_end": end,
        "time_zone": zone.key,
        "route_text": "Route to be announced — follow the marshals' directions.",
        "min_teams": 2,
        "max_teams": 20,
        "min_riders_per_team": 2,
        "max_riders_per_team": 5,
    }
    context.expected = {
        **context.saved,
        **{key: value for key, value in changes.items()
           if key not in {"responsible_organiser_identifier", "route_text"}},
        "responsible_organiser": organiser,
        "registration_deadline": f"{race_date - timedelta(days=14)}T00:00:00+00:00",
        "race": {**context.saved["race"], "route_text": changes["route_text"]},
    }
    return merge_patch(context.owner, context.path, changes)


def verify_setup(context):
    actual = envelope(context.response, 200)
    expected = context.expected.copy()
    for key in ("scheduled_start", "scheduled_end", "registration_deadline"):
        timestamp = datetime.fromisoformat(actual[key])
        assert timestamp.utcoffset() == timedelta(0)
        assert timestamp == datetime.fromisoformat(expected[key])
        expected[key] = actual[key]
    assert actual == expected
    persisted(context, actual)
    context.saved = actual


@given("a signed-in draft owner")
def owner(context):
    context.owner, context.user = account(context, "organiser", "Jane Doe")
    context.today = datetime.now(UTC).date()
    context.name = "Sky Circuit"


@when("the owner creates an Edition with a name and setup PDF")
def create_draft(context):
    context.response = create(context)


@then("the saved Edition is an owned one_day draft with exactly one Race and no optional setup")
def minimal(context):
    initial(context, context.response)


@then("the owner can download the original setup PDF")
def original_pdf(context):
    download(context, ORIGINAL)


@then("the draft is absent from the public Edition collection")
def public_exclusion(context):
    context.response = client(context).get("editions")
    excluded(context)


@given("the owner's current Edition collection")
def before_creation(context):
    context.before = edition_collection(context.owner.get("me/editions"))


@when("the owner requests draft creation without the {part}")
def missing_part(context, part):
    context.response = create(context, missing=part)


@then("the response is a {status:d} error")
def rejected(context, status):
    envelope(context.response, status)


@then("the owner's Edition collection is unchanged")
def unchanged_collection(context):
    assert edition_collection(context.owner.get("me/editions")) == context.before


@given("the owner has a private draft")
def owned_draft(context):
    initial(context, create(context))


@when("the owner saves setup with the {deadline} deadline already passed")
def past_deadline(context, deadline):
    days = {"publication": 18, "registration": 7}[deadline]
    context.response = proposed_setup(context, days)
    registration = datetime.fromisoformat(context.expected["registration_deadline"])
    now = datetime.now(UTC)
    assert registration - timedelta(days=7) < now
    assert (registration < now) == (deadline == "registration")


@when("the owner saves complete proposed setup for a future Edition")
def future_setup(context):
    context.response = proposed_setup(context, 60)


@then("the draft reflects the proposed setup and unchanged Race")
def updated(context):
    verify_setup(context)


@when("the owner edits the draft name again")
def edit_again(context):
    context.expected = {**context.saved, "name": "Sky Circuit Revised"}
    context.response = merge_patch(context.owner, context.path, {"name": context.expected["name"]})


@when("the owner replaces the setup PDF")
def replace_pdf(context):
    context.response = context.owner.put(context.path + "/setup-document", files={"file": REPLACEMENT})


@then("the replacement metadata and bytes are saved and the other setup is unchanged")
def replaced(context):
    metadata = envelope(context.response, 200)
    document(metadata, REPLACEMENT, context.path)
    persisted(context, {**context.saved, "setup_document": metadata})
    download(context, REPLACEMENT)


@given("a complete private draft and an independent {actor} client")
def private_draft(context, actor):
    owned_draft(context)
    future_setup(context)
    verify_setup(context)
    if actor == "anonymous visitor":
        context.visitor = client(context)
    elif actor == "team lead":
        context.visitor, _ = account(context, "team_lead", "Alex Doe")
    else:
        assert actor == "other organiser"
        context.visitor, _ = account(context, "organiser", "Morgan Doe")


@when("the {actor} lists public Editions")
def list_public(context, actor):
    context.response = context.visitor.get("editions")


@then("the draft is absent from the returned collection")
def excluded(context):
    items = edition_collection(context.response)
    assert all(item["identifier"] != context.saved["identifier"] for item in items)
    assert all(item["status"] != "draft" and "owner_user_identifier" not in item for item in items)


@when("the {actor} requests the private draft")
def read_private(context, actor):
    context.response = context.visitor.get(context.path)


@when("the {actor} downloads the private setup PDF")
def read_private_pdf(context, actor):
    context.response = context.visitor.get(context.path + "/setup-document")


@when("the {actor} attempts to edit the draft")
def edit_private(context, actor):
    context.response = merge_patch(context.visitor, context.path, {"name": "Cedar Circuit"})


@when("the {actor} attempts to replace the setup PDF")
def replace_private(context, actor):
    context.response = context.visitor.put(context.path + "/setup-document", files={"file": REPLACEMENT})


@then("the draft and original PDF are unchanged")
def unchanged(context):
    persisted(context, context.saved)
    download(context, ORIGINAL)


@given("the team lead owns a Team with eligible Riders on its roster")
def roster(context):
    lead = context.visitor
    team = envelope(lead.post("teams", json={"name": "Blue Heron Cycling"}), 201)
    context.team_id = identifier(team["identifier"])
    assert team == {"identifier": context.team_id, "name": "Blue Heron Cycling"}
    context.rider_ids = []
    for name in ("John Doe", "Sam Doe"):
        rider = envelope(lead.post("riders", json={"name": name}), 201)
        rider_id = identifier(rider["identifier"])
        assert rider == {"identifier": rider_id, "name": name}
        membership = lead.put(f"teams/{context.team_id}/roster-memberships/{rider_id}")
        assert envelope(membership, 201) == rider
        context.rider_ids.append(rider_id)
    assert envelope(lead.get("me/entries"), 200) == []
    assert envelope(context.owner.get(context.path + "/entries"), 200) == []


@when("the team lead requests registration for the private draft")
def register(context):
    context.response = context.visitor.post(context.path + "/entries", json={
        "team_identifier": context.team_id,
        "selected_rider_identifiers": context.rider_ids,
    })


@then("registration is rejected and no entry is saved")
def no_registration(context):
    # Private target may be inaccessible (404) or its registration closed (409).
    assert context.response.status_code in (404, 409)
    envelope(context.response, context.response.status_code)
    assert envelope(context.visitor.get("me/entries"), 200) == []
    assert envelope(context.owner.get(context.path + "/entries"), 200) == []
