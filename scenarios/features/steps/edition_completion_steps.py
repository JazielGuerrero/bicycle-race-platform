"""HTTP completion scenarios with an externally controlled, isolated test clock."""

import shlex
import subprocess
from datetime import UTC, datetime, timedelta

from behave import given, then, when

from private_draft_editions import account, client, envelope, identifier, merge_patch, pdf


SETUP = ("tour-setup.pdf", pdf("Tour Sky route and schedule"), "application/pdf")
RESULTS = ("tour-results.pdf", pdf("Blue Heron finished 1 3600; Cedar Wheel DNF"), "application/pdf")
REVISED = ("revised.pdf", pdf("Revised document"), "application/pdf")


def clock(context, instant):
    command = context.config.userdata.get("completion_clock_command")
    assert command, (
        "Completion scenarios require -D completion_clock_command=<test clock driver>; "
        "see scenarios/README.md for the external clock contract."
    )
    if not hasattr(context, "completion_clock"):
        context.completion_clock = shlex.split(command)
        context.add_cleanup(
            subprocess.run, [*context.completion_clock, "restore"], check=True, timeout=30
        )
    subprocess.run(
        [*context.completion_clock, "freeze", instant.isoformat()], check=True, timeout=30
    )


def named(actor, path, name):
    obj = envelope(actor.post(path, json={"name": name}), 201)
    assert obj == {"identifier": identifier(obj["identifier"]), "name": name}
    return obj


def registration(context, name, rider_name, register=True):
    team = named(context.lead, "teams", name)
    rider = named(context.lead, "riders", rider_name)
    assert envelope(context.lead.put(
        f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}"
    ), 201) == rider
    body = {
        "team_identifier": team["identifier"],
        "selected_rider_identifiers": [rider["identifier"]],
    }
    if not register:
        return body
    entry = envelope(context.lead.post(context.edition_path + "/entries", json=body), 201)
    assert entry == {
        "identifier": identifier(entry["identifier"]),
        "edition_identifier": context.edition_id,
        "team_identifier": team["identifier"],
        "representative_user_identifier": context.lead_user["identifier"],
        "status": "participating",
        "team": team,
        "selected_riders": [rider],
        "details_frozen": False,
        "scheduling_conflicts": [],
    }
    return entry


def entry_path(entry):
    return "entries/" + entry["identifier"]


def result_path(context, entry):
    return context.results_path + "/" + entry["identifier"]


def metadata(value, attachment, path):
    assert value == {
        "identifier": identifier(value["identifier"]),
        "filename": attachment[0],
        "size_bytes": len(attachment[1]),
        "media_type": "application/pdf",
        "href": "/api/v1/" + path,
    }


def download(actor, path, attachment, private=False):
    response = actor.get(path)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert disposition.split(";")[0].lower() == "attachment"
    assert attachment[0] in disposition
    assert response.headers["x-content-type-options"] == "nosniff"
    if private:
        assert "no-store" in response.headers["cache-control"].lower()
    assert response.content == attachment[1]


@given('an independently prepared completion Edition with "{entries}" entries and "{preparation}"')
def prepare(context, entries, preparation):
    context.owner, owner_user = account(context, "organiser", "Jane Doe")
    anchor = datetime.now(UTC).replace(microsecond=0) + timedelta(minutes=5)
    clock(context, anchor)
    context.lead, context.lead_user = account(context, "team_lead", "Alex Doe")
    context.other, _ = account(context, "organiser", "Morgan Doe")
    context.visitor = client(context)
    organiser = named(context.owner, "organisers", "Sky Events")
    context.alternate_organiser = named(context.owner, "organisers", "Cedar Events")
    context.start = (anchor + timedelta(days=22)).replace(hour=9, minute=0, second=0)
    context.end = context.start + timedelta(hours=9)
    context.name = f"Tour Sky {context.start.year}"
    edition = envelope(context.owner.post("editions", files={
        "name": (None, context.name), "setup_document": SETUP,
    }), 201)
    context.edition_id = identifier(edition["identifier"])
    context.edition_path = "editions/" + context.edition_id
    race_id = identifier(edition["race"]["identifier"])
    context.race_id = race_id
    context.results_path = f"races/{race_id}/results"
    context.pdf_path = f"races/{race_id}/results-document"
    setup_metadata = edition["setup_document"]
    metadata(setup_metadata, SETUP, context.edition_path + "/setup-document")
    assert edition == {
        "identifier": context.edition_id, "name": context.name, "type": "one_day",
        "status": "draft", "owner_user_identifier": owner_user["identifier"],
        "race": {"identifier": race_id}, "setup_document": setup_metadata,
    }
    setup = {
        "edition_year": context.start.year,
        "responsible_organiser_identifier": organiser["identifier"],
        "scheduled_start": context.start.isoformat(),
        "scheduled_end": context.end.isoformat(),
        "time_zone": "UTC",
        "route_text": "Sky Square to Cedar Park",
        "min_teams": 2, "max_teams": 8,
        "min_riders_per_team": 1, "max_riders_per_team": 2,
    }
    scheduled = envelope(merge_patch(context.owner, context.edition_path, setup), 200)
    for key, expected in (("scheduled_start", context.start), ("scheduled_end", context.end),
                          ("registration_deadline", context.start.replace(hour=0) - timedelta(days=14))):
        assert datetime.fromisoformat(scheduled[key]) == expected
    assert scheduled["responsible_organiser"] == organiser
    assert scheduled["race"] == {"identifier": race_id, "route_text": setup["route_text"]}
    for key in ("edition_year", "time_zone", "min_teams", "max_teams",
                "min_riders_per_team", "max_riders_per_team"):
        assert scheduled[key] == setup[key]
    published = envelope(merge_patch(context.owner, context.edition_path, {"status": "planned"}), 200)
    assert published == {**scheduled, "status": "planned"}
    context.edition = {**published, "status": "confirmed"}
    context.participants = [
        registration(context, "Blue Heron Cycling", "John Doe"),
        registration(context, "Cedar Wheel Club", "Sam Doe"),
    ]
    added_rider = named(context.lead, "riders", "Taylor Doe")
    first_team_id = context.participants[0]["team_identifier"]
    assert envelope(context.lead.put(
        f"teams/{first_team_id}/roster-memberships/{added_rider['identifier']}"
    ), 201) == added_rider
    context.replacement_selection = [added_rider["identifier"]]
    context.new_registration = registration(context, "Maple Cycling", "Robin Doe", register=False)
    context.excluded = []
    if entries == "including exclusions":
        withdrawn = registration(context, "Oak Cycling", "Lee Doe")
        disqualified = registration(context, "Pine Cycling", "Kim Doe")
        withdrawn = envelope(merge_patch(context.lead, entry_path(withdrawn), {"status": "withdraw"}), 200)
        assert withdrawn["status"] == "withdraw"
        clock(context, context.start - timedelta(days=1))
        disqualified = envelope(merge_patch(context.lead, entry_path(disqualified), {"status": "withdraw"}), 200)
        assert disqualified["status"] == "disqualified"
        context.excluded = [withdrawn, disqualified]
    else:
        assert entries == "participating"
    clock(context, context.start + timedelta(hours=2))
    context.items = []
    outcomes = [
        {"outcome": "finished", "position": 1, "duration_seconds": "3600"},
        {"outcome": "did_not_finish"},
    ]
    if preparation == "missing result":
        outcomes.pop()
    for entry, outcome in zip(context.participants, outcomes):
        result = envelope(context.owner.put(result_path(context, entry), json=outcome), 201)
        expected = {"entry_identifier": entry["identifier"], "team": entry["team"], **outcome}
        assert result == expected
        context.items.append(expected)
    context.results_metadata = None
    if preparation != "missing PDF":
        context.results_metadata = envelope(
            context.owner.put(context.pdf_path, files={"file": RESULTS}), 201
        )
        metadata(context.results_metadata, RESULTS, context.pdf_path)
    context.missing = sorted(entry["identifier"] for entry in context.participants[len(outcomes):])
    context.status = "confirmed"


def public_edition(context, status):
    return {key: value for key, value in {**context.edition, "status": status}.items()
            if key != "owner_user_identifier"}


def check_preparation(context, published=False):
    expected = {"race_identifier": context.race_id, "published": published, "items": context.items}
    if context.results_metadata is not None:
        expected["results_document"] = context.results_metadata
    requirements = {
        "start_has_passed": context.start_passed,
        "missing_result_entry_identifiers": context.missing,
        "results_document_present": context.results_metadata is not None,
        "can_complete": (
            context.status == "confirmed" and context.start_passed
            and not context.missing and context.results_metadata is not None
        ),
    }
    owner_results = envelope(context.owner.get(context.results_path), 200)
    assert owner_results == {**expected, "completion_requirements": requirements}
    assert envelope(context.owner.get(context.edition_path), 200) == {
        **context.edition, "status": context.status,
    }
    assert envelope(context.visitor.get(context.edition_path), 200) == public_edition(context, context.status)
    for entry in context.participants + context.excluded:
        path = result_path(context, entry)
        item = next((item for item in context.items if item["entry_identifier"] == entry["identifier"]), None)
        if item is None:
            envelope(context.owner.get(path), 404)
        else:
            assert envelope(context.owner.get(path), 200) == item
        if published and item is not None:
            assert envelope(context.visitor.get(path), 200) == item
        else:
            envelope(context.visitor.get(path), 404)
    if context.results_metadata:
        download(context.owner, context.pdf_path, RESULTS, private=not published)
    else:
        envelope(context.owner.get(context.pdf_path), 404)
    if published:
        assert envelope(context.visitor.get(context.results_path), 200) == expected
        download(context.visitor, context.pdf_path, RESULTS)
    else:
        envelope(context.visitor.get(context.results_path), 404)
        envelope(context.visitor.get(context.pdf_path), 404)


@given('the completion clock is "{time}"')
def set_time(context, time):
    instants = {
        "during race": context.start + timedelta(hours=2),
        "before start": context.start - timedelta(seconds=1),
        "exactly start": context.start,
        "after end": context.end + timedelta(hours=1),
    }
    instant = instants[time]
    clock(context, instant)
    context.start_passed = instant > context.start
    expected_entries = context.participants + context.excluded
    context.entries = envelope(context.owner.get(context.edition_path + "/entries"), 200)
    assert [entry["identifier"] for entry in context.entries] == [
        entry["identifier"] for entry in sorted(expected_entries, key=lambda entry: (entry["team"]["name"].lower(), entry["identifier"]))
    ]
    for entry in expected_entries:
        actual = next(item for item in context.entries if item["identifier"] == entry["identifier"])
        assert actual == {**entry, "details_frozen": True}
    check_preparation(context)


@when("the {actor} requests Edition completion")
def complete(context, actor):
    actors = {"owner": context.owner, "other organiser": context.other,
              "team lead": context.lead, "visitor": context.visitor}
    context.response = merge_patch(actors[actor], context.edition_path, {"status": "completed"})


@then("completion publishes the Edition, eligible results and shared PDF")
def completed(context):
    context.status = "completed"
    assert envelope(context.response, 200) == {**context.edition, "status": "completed"}
    check_preparation(context, published=True)


@then("completion is rejected with {status:d} and preparation remains private and unchanged")
def rejected(context, status):
    envelope(context.response, status)
    check_preparation(context)
    assert envelope(context.owner.get(context.edition_path + "/entries"), 200) == context.entries


@when("a visitor reads the Edition without requesting completion")
def read_edition(context):
    context.response = context.visitor.get(context.edition_path)


@then("the Edition remains confirmed and preparation remains private and unchanged")
def remains_confirmed(context):
    assert envelope(context.response, 200) == public_edition(context, "confirmed")
    check_preparation(context)


@given("the owner has cancelled the completion Edition")
def cancel(context):
    assert envelope(merge_patch(context.owner, context.edition_path, {"status": "cancelled"}), 200) == {
        **context.edition, "status": "cancelled",
    }
    context.status = "cancelled"
    check_preparation(context)


@given("the owner has completed the completion Edition")
def complete_fixture(context):
    complete(context, "owner")
    completed(context)


@when("a {mutation} mutation is attempted on the completed Edition")
def mutate(context, mutation):
    setup = {
        "name": {"name": "Tour Cedar"},
        "schedule": {"scheduled_end": (context.end + timedelta(hours=1)).isoformat()},
        "limits": {"max_teams": 9},
        "route": {"route_text": "Cedar Park to Sky Square"},
        "responsible organiser": {"responsible_organiser_identifier": context.alternate_organiser["identifier"]},
    }
    first = context.participants[0]
    if mutation in setup:
        response = merge_patch(context.owner, context.edition_path, setup[mutation])
    elif mutation in ("cancel", "draft", "planned", "confirmed", "completed"):
        status = "cancelled" if mutation == "cancel" else mutation
        response = merge_patch(context.owner, context.edition_path, {"status": status})
    elif mutation in ("setup PDF", "results PDF"):
        path = context.edition_path + "/setup-document" if mutation == "setup PDF" else context.pdf_path
        response = context.owner.put(path, files={"file": REVISED})
    elif mutation == "result correction":
        response = context.owner.put(result_path(context, first), json={"outcome": "did_not_finish"})
    elif mutation == "register":
        response = context.lead.post(context.edition_path + "/entries", json=context.new_registration)
    elif mutation == "selection":
        response = context.lead.put(entry_path(first) + "/selection", json={
            "selected_rider_identifiers": context.replacement_selection,
        })
    elif mutation == "withdraw":
        response = merge_patch(context.lead, entry_path(first), {"status": "withdraw"})
    else:
        assert mutation == "re-enter"
        withdrawn = context.excluded[0]
        response = merge_patch(context.lead, entry_path(withdrawn), {
            "status": "participating",
            "selected_rider_identifiers": [withdrawn["selected_riders"][0]["identifier"]],
        })
    context.response = response


@then("the mutation returns 409 and the completed Edition is unchanged")
def immutable(context):
    envelope(context.response, 409)
    check_preparation(context, published=True)
    download(context.visitor, context.edition_path + "/setup-document", SETUP)
    assert envelope(context.owner.get(context.edition_path + "/entries"), 200) == context.entries
    for entry in context.entries:
        assert envelope(context.lead.get(entry_path(entry)), 200) == entry
