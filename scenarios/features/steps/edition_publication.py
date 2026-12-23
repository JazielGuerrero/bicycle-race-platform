from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from behave import given, then, when

from private_draft_editions import (
    ORIGINAL, REPLACEMENT, account, client, document, download, edition_collection,
    envelope, identifier, merge_patch, owned_draft, persisted, proposed_setup,
    roster, verify_setup,
)


@given("a complete private draft for publication")
def complete_publication_draft(context):
    owned_draft(context)
    context.response = proposed_setup(context, 60)
    verify_setup(context)
    context.publication_visitor = client(context)
    private_unchanged(context)


@given("a complete draft past the publication cutoff")
def late_publication_draft(context):
    owned_draft(context)
    context.response = proposed_setup(context, 18)
    verify_setup(context)
    private_unchanged(context)


@when("the owner requests publication")
def publish(context):
    context.response = merge_patch(context.owner, context.path, {"status": "planned"})


@then("the Edition is planned with the computed deadline")
def planned(context):
    expected = {**context.saved, "status": "planned"}
    actual = envelope(context.response, 200)
    assert actual == expected
    local_start = datetime.fromisoformat(actual["scheduled_start"]).astimezone(
        ZoneInfo(actual["time_zone"])
    )
    expected_deadline = local_start.date() - timedelta(days=14)
    assert datetime.fromisoformat(actual["registration_deadline"]) == datetime.fromisoformat(
        f"{expected_deadline}T00:00:00+00:00"
    )
    context.saved = actual
    persisted(context, actual)


@then("the published setup and original PDF are public")
def public_setup(context):
    persisted(context, context.saved)
    expected = {
        key: value for key, value in context.saved.items()
        if key != "owner_user_identifier"
    }
    visitor = context.publication_visitor
    assert envelope(visitor.get(context.path), 200) == expected
    items = edition_collection(visitor.get("editions"))
    assert [item for item in items if item["identifier"] == expected["identifier"]] == [expected]
    assert all("owner_user_identifier" not in item and item["status"] != "draft" for item in items)
    document(expected["setup_document"], ORIGINAL, context.path)
    response = visitor.get(context.path + "/setup-document")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert disposition.split(";")[0].lower() == "attachment"
    assert ORIGINAL[0] in disposition
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content == ORIGINAL[1]


@then("the draft remains private and unchanged")
def private_unchanged(context):
    persisted(context, context.saved)
    download(context, ORIGINAL)
    visitor = client(context)
    items = edition_collection(visitor.get("editions"))
    assert all(item["identifier"] != context.saved["identifier"] for item in items)
    envelope(visitor.get(context.path), 404)
    envelope(visitor.get(context.path + "/setup-document"), 404)


@given('the draft is missing "{field}"')
def missing_field(context, field):
    previous = context.saved
    actual = envelope(merge_patch(context.owner, context.path, {field: None}), 200)
    expected = previous.copy()
    if field == "route_text":
        expected["race"] = {"identifier": previous["race"]["identifier"]}
    else:
        projected_field = "responsible_organiser" if field == "responsible_organiser_identifier" else field
        expected.pop(projected_field)
    if field in {"scheduled_start", "time_zone"}:
        expected.pop("registration_deadline")
    assert actual == expected
    context.saved = actual
    private_unchanged(context)


@when('the owner submits a schedule with "{problem}"')
def invalid_schedule(context, problem):
    zone = ZoneInfo(context.saved["time_zone"])
    start = datetime.fromisoformat(context.saved["scheduled_start"]).astimezone(zone)
    changes = {
        "equal end": {"scheduled_end": start.isoformat()},
        "reversed end": {"scheduled_end": (start - timedelta(hours=1)).isoformat()},
        "next local date": {"scheduled_end": (start + timedelta(hours=16)).isoformat()},
        "invalid time zone": {"time_zone": "Invalid/Zone"},
        "mismatched offset": {"scheduled_start": start.replace(tzinfo=ZoneInfo("UTC")).isoformat()},
    }
    context.response = merge_patch(context.owner, context.path, changes[problem])


@when("the independent client requests publication")
def independent_publish(context):
    context.response = merge_patch(context.visitor, context.path, {"status": "planned"})


@when("the owner requests publication together with a name change")
def mixed_publish(context):
    context.response = merge_patch(
        context.owner, context.path, {"status": "planned", "name": "Cedar Circuit"}
    )


@given("the owner has published a complete Edition")
def published(context):
    complete_publication_draft(context)
    publish(context)
    planned(context)
    public_setup(context)


@when('the owner attempts to change published "{field}"')
def change_published(context, field):
    if field == "setup_document":
        context.response = context.owner.put(context.path + "/setup-document", files={"file": REPLACEMENT})
        return
    if field == "responsible_organiser_identifier":
        organiser = envelope(context.owner.post("organisers", json={"name": "Cedar Events"}), 201)
        value = identifier(organiser["identifier"])
        assert organiser == {"identifier": value, "name": "Cedar Events"}
    else:
        zone = ZoneInfo(context.saved["time_zone"])
        start = datetime.fromisoformat(context.saved["scheduled_start"]).astimezone(zone)
        end = datetime.fromisoformat(context.saved["scheduled_end"]).astimezone(zone)
        value = {
            "name": "Cedar Circuit",
            "edition_year": context.saved["edition_year"] + 1,
            "scheduled_start": (start + timedelta(hours=1)).isoformat(),
            "scheduled_end": (end - timedelta(hours=1)).isoformat(),
            "time_zone": "Europe/Brussels",
            "route_text": "Finish at Cedar Park.",
            "min_teams": 3,
            "max_teams": 21,
            "min_riders_per_team": 3,
            "max_riders_per_team": 6,
            "status": "draft",
        }[field]
    context.response = merge_patch(context.owner, context.path, {field: value})


@given("an eligible Team for publication registration")
def eligible_team(context):
    context.visitor, context.lead = account(context, "team_lead", "Alex Doe")
    roster(context)


@when("the eligible Team registers for the published Edition")
def register_published(context):
    context.response = context.visitor.post(context.path + "/entries", json={
        "team_identifier": context.team_id,
        "selected_rider_identifiers": context.rider_ids,
    })


@then("registration creates a participating entry")
def registered(context):
    actual = envelope(context.response, 201)
    entry_id = identifier(actual["identifier"])
    assert actual == {
        "identifier": entry_id,
        "edition_identifier": context.saved["identifier"],
        "team_identifier": context.team_id,
        "representative_user_identifier": context.lead["identifier"],
        "status": "participating",
        "team": {"identifier": context.team_id, "name": "Blue Heron Cycling"},
        "selected_riders": [
            {"identifier": rider_id, "name": name}
            for rider_id, name in zip(context.rider_ids, ("John Doe", "Sam Doe"), strict=True)
        ],
        "details_frozen": False,
        "scheduling_conflicts": [],
    }
    assert context.response.headers["location"] == f"/api/v1/entries/{entry_id}"
    assert envelope(context.visitor.get(f"entries/{entry_id}"), 200) == actual
    assert envelope(context.visitor.get("me/entries"), 200) == [actual]
    assert envelope(context.owner.get(context.path + "/entries"), 200) == [actual]


@when('the owner attempts to clear "{field}" through draft PATCH')
def clear_mandatory(context, field):
    context.response = merge_patch(context.owner, context.path, {field: None})


@given("the owner cancels the published Edition")
def cancel_published(context):
    response = merge_patch(context.owner, context.path, {"status": "cancelled"})
    expected = {**context.saved, "status": "cancelled"}
    assert envelope(response, 200) == expected
    context.saved = expected
    public_setup(context)


@then("no registration entry exists for the eligible Team")
def no_entry(context):
    assert envelope(context.visitor.get("me/entries"), 200) == []
    assert envelope(context.owner.get(context.path + "/entries"), 200) == []
