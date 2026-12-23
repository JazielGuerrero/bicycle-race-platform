from datetime import datetime, timedelta
from pathlib import Path

from behave import given, then, when

from private_draft_editions import (
    ORIGINAL, account, client, document, envelope, identifier, merge_patch,
)


def set_clock(context, instant):
    # The isolated API and its database must both use this test-only clock file.
    filename = context.config.userdata.get("deadline_clock_file")
    assert filename, "Provide -D deadline_clock_file=<isolated backend clock file>"
    clock = Path(filename)
    assert clock.is_file(), "Start the isolated backend with the configured clock file first"
    datetime.strptime(instant, "%Y-%m-%d %H:%M:%S")
    clock.write_text(instant + "\n", encoding="ascii")


@given('the deadline test clock is set to "{instant}"')
def clock_given(context, instant):
    set_clock(context, instant)


def make_edition(context, start, end, zone, status):
    if not hasattr(context, "deadline_owner"):
        context.deadline_owner, context.deadline_user = account(context, "organiser", "Jane Doe")
        context.deadline_visitor = client(context)
        context.responsible = envelope(
            context.deadline_owner.post("organisers", json={"name": "Sky Events"}), 201
        )
        assert context.responsible == {
            "identifier": identifier(context.responsible["identifier"]), "name": "Sky Events"
        }
    owner = context.deadline_owner
    name = "Tour Sky " + start[:10]
    response = owner.post("editions", files={"name": (None, name), "setup_document": ORIGINAL})
    draft = envelope(response, 201)
    path = "editions/" + identifier(draft["identifier"])
    assert response.headers["location"] == "/api/v1/" + path
    document(draft["setup_document"], ORIGINAL, path)
    assert draft["status"] == "draft" and draft["type"] == "one_day"
    assert draft["owner_user_identifier"] == context.deadline_user["identifier"]
    assert draft["name"] == name
    race_id = identifier(draft["race"]["identifier"])
    setup = {
        "edition_year": int(start[:4]),
        "responsible_organiser_identifier": context.responsible["identifier"],
        "scheduled_start": start, "scheduled_end": end, "time_zone": zone,
        "route_text": "Sky Square to Cedar Park",
        "min_teams": 2, "max_teams": 10,
        "min_riders_per_team": 1, "max_riders_per_team": 3,
    }
    saved = envelope(merge_patch(owner, path, setup), 200)
    expected = {
        **draft, **{key: value for key, value in setup.items()
                    if key not in ("responsible_organiser_identifier", "route_text")},
        "responsible_organiser": context.responsible,
        "race": {"identifier": race_id, "route_text": setup["route_text"]},
    }
    for field in ("scheduled_start", "scheduled_end"):
        assert datetime.fromisoformat(saved[field]) == datetime.fromisoformat(setup[field])
        assert datetime.fromisoformat(saved[field]).utcoffset() == timedelta(0)
        expected[field] = saved[field]
    expected["registration_deadline"] = saved["registration_deadline"]
    assert saved == expected
    if status != "draft":
        saved = envelope(merge_patch(owner, path, {"status": "planned"}), 200)
        assert saved == {**expected, "status": "planned"}
        if status == "cancelled":
            saved = envelope(merge_patch(owner, path, {"status": "cancelled"}), 200)
            assert saved == {**expected, "status": "cancelled"}
    return path, saved


@given('an independently published Edition starts at "{start}" and ends at "{end}" in "{zone}"')
def published_edition(context, start, end, zone):
    context.deadline_path, context.deadline_edition = make_edition(context, start, end, zone, "planned")


@given('the deadline Edition is independently prepared as "{status}"')
def standard_edition(context, status):
    context.deadline_path, context.deadline_edition = make_edition(
        context, "2027-07-20T09:00:00+02:00", "2027-07-20T18:00:00+02:00", "Europe/Paris", status
    )


@when("the anonymous visitor reads the deadline Edition")
def visitor_reads(context):
    context.deadline_response = context.deadline_visitor.get(context.deadline_path)
    context.deadline_public_read = True


@when('the deadline test clock is set to "{instant}" and the owner reads the Edition')
def owner_reads(context, instant):
    set_clock(context, instant)
    context.deadline_response = context.deadline_owner.get(context.deadline_path)
    context.deadline_public_read = False


@then('the Edition is "{status}" with registration deadline "{deadline}"')
def verify_edition(context, status, deadline):
    actual = envelope(context.deadline_response, 200)
    expected = {**context.deadline_edition, "status": status}
    if context.deadline_public_read:
        expected.pop("owner_user_identifier")
    computed = datetime.fromisoformat(actual["registration_deadline"])
    assert computed.utcoffset() == timedelta(0)
    assert computed == datetime.fromisoformat(deadline)
    expected["registration_deadline"] = actual["registration_deadline"]
    assert actual == expected


@given("the Edition has no entries and requires at least two Teams")
@then("the Edition has no entries and requires at least two Teams")
def no_entries(context):
    assert envelope(context.deadline_owner.get(context.deadline_path + "/entries"), 200) == []
    edition = envelope(context.deadline_owner.get(context.deadline_path), 200)
    assert edition["min_teams"] == 2


@then('its deadline visibility is "{visibility}"')
def visibility(context, visibility):
    response = context.deadline_visitor.get(context.deadline_path)
    if visibility == "private":
        envelope(response, 404)
    else:
        data = envelope(response, 200)
        assert "owner_user_identifier" not in data
        owner_data = envelope(context.deadline_owner.get(context.deadline_path), 200)
        assert data == {key: value for key, value in owner_data.items() if key != "owner_user_identifier"}


def named_resource(actor, path, name):
    data = envelope(actor.post(path, json={"name": name}), 201)
    assert data == {"identifier": identifier(data["identifier"]), "name": name}
    return data


def entry_expected(context, edition, selected, status="participating", frozen=False):
    return {
        "edition_identifier": edition["identifier"],
        "team_identifier": context.deadline_team["identifier"],
        "representative_user_identifier": context.deadline_lead_user["identifier"],
        "status": status,
        "team": context.deadline_team,
        "selected_riders": sorted(selected, key=lambda rider: (rider["name"].casefold(), rider["identifier"])),
        "details_frozen": frozen,
        "scheduling_conflicts": [],
    }


def register_entry(context, path, edition):
    response = context.deadline_lead.post(path + "/entries", json={
        "team_identifier": context.deadline_team["identifier"],
        "selected_rider_identifiers": [rider["identifier"] for rider in context.initial_riders],
    })
    entry = envelope(response, 201)
    assert entry == {
        "identifier": identifier(entry["identifier"]),
        **entry_expected(context, edition, context.initial_riders),
    }
    assert response.headers["location"] == "/api/v1/entries/" + entry["identifier"]
    return entry


@given('an independent Team Lead has an eligible roster prepared for "{operation}"')
def roster(context, operation):
    context.deadline_lead, context.deadline_lead_user = account(context, "team_lead", "Alex Doe")
    lead = context.deadline_lead
    context.deadline_team = named_resource(lead, "teams", "Blue Heron Cycling")
    riders = [named_resource(lead, "riders", name) for name in ("John Doe", "Jane Doe", "Sam Doe")]
    for rider in riders:
        path = f'teams/{context.deadline_team["identifier"]}/roster-memberships/{rider["identifier"]}'
        assert envelope(lead.put(path), 201) == rider
    context.initial_riders = riders[:2]
    context.replacement_riders = riders[1:]
    context.old_entry = None
    if operation != "registration":
        context.old_entry = register_entry(context, context.deadline_path, context.deadline_edition)
        if operation == "re-entry":
            path = "entries/" + context.old_entry["identifier"]
            withdrawn = envelope(merge_patch(lead, path, {"status": "withdraw"}), 200)
            assert withdrawn == {**context.old_entry, "status": "withdraw"}
            context.old_entry = withdrawn
    assert_entries(context, context.deadline_path, [context.old_entry] if context.old_entry else [])
    verify_status(context, "planned")


def assert_entries(context, edition_path, expected, lead_expected=None):
    lead = context.deadline_lead
    owner = context.deadline_owner
    for actor, path, entries in (
        (owner, edition_path + "/entries", expected),
        (lead, "me/entries", expected if lead_expected is None else lead_expected),
    ):
        data = envelope(actor.get(path), 200)
        assert isinstance(data, list)
        assert data == sorted(entries, key=lambda item: (item["team"]["name"].casefold(), item["identifier"]))
    for entry in expected:
        path = "entries/" + entry["identifier"]
        assert envelope(lead.get(path), 200) == entry
        assert envelope(owner.get(path), 200) == entry


@when('the deadline test clock is set to "{instant}" and the lead requests "{operation}"')
def boundary_mutation(context, instant, operation):
    set_clock(context, instant)
    lead = context.deadline_lead
    selected = {"selected_rider_identifiers": [rider["identifier"] for rider in context.replacement_riders]}
    if operation == "registration":
        context.deadline_response = lead.post(context.deadline_path + "/entries", json={
            **selected, "team_identifier": context.deadline_team["identifier"],
        })
    elif operation == "selection":
        context.deadline_response = lead.put("entries/" + context.old_entry["identifier"] + "/selection", json=selected)
    else:
        assert operation == "re-entry"
        context.deadline_response = merge_patch(lead, "entries/" + context.old_entry["identifier"], {
            **selected, "status": "participating",
        })


@then("the deadline mutation returns {status:d} and the expected entry is persisted")
def verify_mutation(context, status):
    data = envelope(context.deadline_response, status)
    if status == 409:
        expected = [{**context.old_entry, "details_frozen": True}] if context.old_entry else []
    else:
        entry_id = identifier(data["identifier"])
        if context.old_entry:
            assert entry_id == context.old_entry["identifier"]
        else:
            assert context.deadline_response.headers["location"] == "/api/v1/entries/" + entry_id
        expected = [{
            "identifier": entry_id,
            **entry_expected(context, context.deadline_edition, context.replacement_riders),
        }]
        assert data == expected[0]
    assert_entries(context, context.deadline_path, expected)


@then('the deadline Edition has status "{status}"')
def verify_status(context, status):
    visitor_reads(context)
    verify_edition(context, status, "2027-07-06T00:00:00Z")


@given("the same Team has an entry in a later planned Edition")
def later_edition(context):
    context.later_path, edition = make_edition(
        context, "2027-08-20T09:00:00+02:00", "2027-08-20T18:00:00+02:00", "Europe/Paris", "planned"
    )
    context.later_entry = register_entry(context, context.later_path, edition)
    context.profile_rider = context.initial_riders[0]


@when('the deadline test clock is set to "{instant}" and the lead renames profiles to "{team}" and "{rider}"')
def rename_profiles(context, instant, team, rider):
    set_clock(context, instant)
    lead = context.deadline_lead
    context.latest_team = {**context.deadline_team, "name": team}
    context.latest_rider = {**context.profile_rider, "name": rider}
    for path, profile in (("teams", context.latest_team), ("riders", context.latest_rider)):
        resource_path = path + "/" + profile["identifier"]
        assert envelope(merge_patch(lead, resource_path, {"name": profile["name"]}), 200) == profile
        assert envelope(lead.get(resource_path), 200) == profile


def updated_entry(context, entry):
    riders = [
        context.latest_rider if rider["identifier"] == context.latest_rider["identifier"] else rider
        for rider in entry["selected_riders"]
    ]
    return {
        **entry, "team": context.latest_team,
        "selected_riders": sorted(riders, key=lambda rider: (rider["name"].casefold(), rider["identifier"])),
    }


@then("both entries show those profile names and remain unfrozen")
def predeadline_names(context):
    context.predeadline_entry = updated_entry(context, context.old_entry)
    context.expected_later = updated_entry(context, context.later_entry)
    entries = [context.predeadline_entry, context.expected_later]
    assert_entries(context, context.deadline_path, [context.predeadline_entry], entries)
    assert_entries(context, context.later_path, [context.expected_later], entries)


@when('the deadline test clock is set to "{instant}" and the lead reads the first entry')
def read_frozen(context, instant):
    set_clock(context, instant)
    context.frozen_response = context.deadline_lead.get("entries/" + context.old_entry["identifier"])


@then("the first entry is frozen with the predeadline names and selected Rider UUIDs")
def frozen_names(context):
    frozen = {**context.predeadline_entry, "details_frozen": True}
    if hasattr(context, "frozen_response"):
        assert envelope(context.frozen_response, 200) == frozen
        del context.frozen_response
    later = updated_entry(context, context.later_entry)
    assert_entries(context, context.deadline_path, [frozen], [frozen, later])
    verify_status(context, "confirmed")


@then("the later entry shows the latest profile names and remains unfrozen")
def later_names(context):
    frozen = {**context.predeadline_entry, "details_frozen": True}
    later = updated_entry(context, context.later_entry)
    assert later["details_frozen"] is False
    assert_entries(context, context.later_path, [later], [frozen, later])
    edition = envelope(context.deadline_visitor.get(context.later_path), 200)
    assert edition["status"] == "planned"
    assert datetime.fromisoformat(edition["registration_deadline"]) == datetime.fromisoformat("2027-08-06T00:00:00Z")
