"""Provision registration and scheduling fixtures in a disposable BDD database."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import httpx
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scenarios/features/steps"))
from team_registration_steps import ORIGINAL, envelope, merge_patch, named, pdf

TIMES = {
    "before_deadline": "2027-07-05T23:59:59Z",
    "at_deadline": "2027-07-06T00:00:00Z",
    "after_deadline": "2027-07-06T00:00:01Z",
    "completed": "2027-07-21T00:00:00Z",
    "disqualified_entry": "2027-07-07T00:00:00Z",
}


def clock(instant):
    subprocess.run([sys.executable, str(Path(__file__).with_name("clock.py")), instant], check=True)


def account(stack, api, role):
    client = stack.enter_context(httpx.Client(base_url=api.rstrip("/") + "/api/v1/", timeout=15))
    credentials = {"email": f"{uuid4()}@example.test", "password": "Fixture-Circuit-2027!"}
    user = envelope(client.post("users", json={**credentials, "name": "Fixture Owner", "role": role}), 201)
    envelope(client.post("sessions", json=credentials), 201)
    return client, credentials, user["identifier"]


def edition(owner, organiser, name, start, end, zone, minimum):
    result = envelope(owner.post("editions", files={"name": (None, name), "setup_document": ORIGINAL}), 201)
    path = f"editions/{result['identifier']}"
    envelope(merge_patch(owner, path, {
        "edition_year": 2027, "responsible_organiser_identifier": organiser["identifier"],
        "scheduled_start": start, "scheduled_end": end, "time_zone": zone,
        "route_text": "Fixture circuit", "min_teams": 1, "max_teams": 3,
        "min_riders_per_team": minimum, "max_riders_per_team": 3,
    }), 200)
    return envelope(merge_patch(owner, path, {"status": "planned"}), 200)["identifier"]


def associate(lead, team, rider):
    envelope(lead.put(f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}"), 201)


def disqualify_entry(lead, edition_id, team, riders, instant):
    entry = envelope(lead.post(f"editions/{edition_id}/entries", json={
        "team_identifier": team["identifier"],
        "selected_rider_identifiers": [rider["identifier"] for rider in riders],
    }), 201)
    try:
        clock(instant)
        withdrawn = envelope(merge_patch(lead, f"entries/{entry['identifier']}", {"status": "withdraw"}), 200)
        assert withdrawn["status"] == "disqualified"
    finally:
        clock("2027-06-20T00:00:00Z")
    return entry["identifier"]


def seed_entry(db, edition_id, team, owner, riders, status):
    identifier = uuid4()
    db.execute("""INSERT INTO entries(identifier,edition_identifier,team_identifier,
        representative_user_identifier,status,team_name) VALUES (%s,%s,%s,%s,%s,%s)""",
        (identifier, edition_id, team["identifier"], owner, status, team["name"]))
    for rider in riders:
        db.execute("INSERT INTO entry_riders VALUES (%s,%s,%s)",
                   (identifier, rider["identifier"], rider["name"]))
    return str(identifier)


def provision(api, directory):
    from contextlib import ExitStack

    directory.mkdir(parents=True, exist_ok=True)
    clock("2027-06-20T00:00:00Z")
    with psycopg.connect(os.environ["BDD_MIGRATION_DATABASE_URL"]) as db, ExitStack() as stack:
        db.execute("SET ROLE bicycle_owner")
        db.execute("SET search_path=bicycle,pg_catalog")
        for case, instant in TIMES.items():
            owner, owner_credentials, _ = account(stack, api, "organiser")
            lead, lead_credentials, lead_id = account(stack, api, "team_lead")
            organiser = named(owner, "organisers", "Fixture Events")
            edition_id = edition(owner, organiser, "Fixture Edition", "2027-07-20T09:00:00Z",
                                 "2027-07-20T17:00:00Z", "UTC", 2)
            team = named(lead, "teams", "Fixture Team")
            riders = [named(lead, "riders", name) for name in ("Ada", "Bert", "Cedar")]
            for rider in riders:
                associate(lead, team, rider)
            if case == "disqualified_entry":
                disqualify_entry(lead, edition_id, team, riders[1:], instant)
            if case == "completed":
                try:
                    clock(instant)
                    envelope(owner.post("sessions", json=owner_credentials), 201)
                    path = f"editions/{edition_id}"
                    completed = envelope(owner.get(path), 200)
                    race = completed["race"]["identifier"]
                    envelope(owner.put(f"races/{race}/results-document", files={
                        "file": ("fixture-results.pdf", pdf("Fixture results"), "application/pdf"),
                    }), 201)
                    envelope(merge_patch(owner, path, {"status": "completed"}), 200)
                finally:
                    clock("2027-06-20T00:00:00Z")
            fixture = dict(owner_credentials=owner_credentials, lead_credentials=lead_credentials,
                           edition_identifier=edition_id, team_identifier=team["identifier"],
                           controlled_time=instant)
            (directory / f"{case}.json").write_text(json.dumps(fixture, indent=2))
        scheduling = {}
        for case in ("disqualified", "alert_withdraw", "alert_cancel"):
            owner, organiser_credentials, _ = account(stack, api, "organiser")
            lead, lead_credentials, lead_id = account(stack, api, "team_lead")
            organiser = named(owner, "organisers", "Fixture Events")
            first = edition(owner, organiser, "First Circuit", "2027-07-20T20:00:00Z",
                            "2027-07-20T23:00:00Z", "UTC", 1)
            second = edition(owner, organiser, "Second Circuit", "2027-07-21T00:00:00+02:00",
                             "2027-07-21T03:00:00+02:00", "Europe/Paris", 1)
            teams = {alias: named(lead, "teams", f"{alias} Cycling") for alias in ("Blue", "Cedar")}
            rider = named(lead, "riders", "John Doe")
            for team in teams.values():
                associate(lead, team, rider)
            if case == "disqualified":
                entries = {"Blue": disqualify_entry(lead, first, teams["Blue"], [rider],
                                                    "2027-07-06T12:00:00Z")}
            else:
                entries = {
                    "Blue": seed_entry(db, first, teams["Blue"], lead_id, [rider], "participating"),
                    "Cedar": seed_entry(db, second, teams["Cedar"], lead_id, [rider], "participating"),
                }
            scheduling[case] = dict(lead=lead_credentials, organiser=organiser_credentials,
                                    editions={"first": first, "second": second},
                                    teams={alias: team["identifier"] for alias, team in teams.items()},
                                    rider=rider["identifier"], entries=entries)
        (directory / "scheduling.json").write_text(json.dumps(scheduling, indent=2))
    clock("reset")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api_url")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    provision(args.api_url, args.directory)
