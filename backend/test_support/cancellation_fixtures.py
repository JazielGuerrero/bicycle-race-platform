"""Provision independent cancellation fixtures through HTTP."""
import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

import httpx

# Reuse the valid PDF supplied by the existing cancellation scenarios.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scenarios/features/steps"))
from edition_cancellation_steps import SETUP
from registration_fixtures import clock


PHASES = {
    "confirmed before start": "2027-07-07T00:00:00Z",
    "confirmed after start": "2027-07-21T00:00:00Z",
    "at registration deadline": "2027-07-06T00:00:00Z",
    "confirmed before start without cancellation": "2027-07-07T00:00:00Z",
    "prepared results": "2027-07-21T00:00:00Z",
}


def data(response, status):
    if response.status_code != status:
        raise RuntimeError(f"Expected {status}, received {response.status_code}: {response.text}")
    return response.json()["data"]


def provision(api_url, clock_file):
    # Exactly seven days before the deadline, with both processes using this clock.
    if clock_file is None:
        clock("2027-06-29T00:00:00Z")
    else:
        temporary_clock = clock_file.with_name(clock_file.name + ".next")
        temporary_clock.write_text("2027-06-29 00:00:00\n", encoding="ascii")
        temporary_clock.replace(clock_file)
    fixtures = {}
    for phase, instant in PHASES.items():
        credentials = {"email": f"{uuid4()}@example.test", "password": "CedarCircuit2027!"}
        with httpx.Client(base_url=api_url.rstrip("/") + "/api/v1/", timeout=10) as owner:
            data(owner.post("users", json={**credentials, "role": "organiser", "name": "Jane Doe"}), 201)
            data(owner.post("sessions", json=credentials), 201)
            organiser = data(owner.post("organisers", json={"name": "Cedar Circuit Events"}), 201)
            edition = data(owner.post("editions", files={
                "name": (None, "Cedar Circuit"), "setup_document": SETUP,
            }), 201)
            path = f"editions/{edition['identifier']}"
            headers = {"Content-Type": "application/merge-patch+json"}
            data(owner.patch(path, headers=headers, json={
                "edition_year": 2027,
                "responsible_organiser_identifier": organiser["identifier"],
                "scheduled_start": "2027-07-20T09:00:00Z",
                "scheduled_end": "2027-07-20T18:00:00Z",
                "time_zone": "UTC",
                "route_text": "Cedar Park loop",
                "min_teams": 4, "max_teams": 10,
                "min_riders_per_team": 1, "max_riders_per_team": 3,
            }), 200)
            published = data(owner.patch(path, headers=headers, json={"status": "planned"}), 200)
            if published["status"] != "planned":
                raise RuntimeError("Fixture publication did not produce a planned Edition")
            fixtures[phase] = {
                "owner": credentials,
                "edition_identifier": edition["identifier"],
                "scenario_time": instant,
            }
            if phase == "prepared results":
                lead_credentials = {"email": f"{uuid4()}@example.test", "password": "CedarCircuit2027!"}
                with httpx.Client(base_url=owner.base_url, timeout=10) as lead:
                    data(lead.post("users", json={**lead_credentials, "role": "team_lead", "name": "Alex Doe"}), 201)
                    data(lead.post("sessions", json=lead_credentials), 201)
                    team = data(lead.post("teams", json={"name": "Blue Heron Cycling"}), 201)
                    rider = data(lead.post("riders", json={"name": "John Doe"}), 201)
                    data(lead.put(f"teams/{team['identifier']}/roster-memberships/{rider['identifier']}"), 201)
                    data(lead.post(path + "/entries", json={
                        "team_identifier": team["identifier"],
                        "selected_rider_identifiers": [rider["identifier"]],
                    }), 201)
                fixtures[phase]["lead"] = lead_credentials
    return fixtures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api_url")
    parser.add_argument("clock_file", type=Path, nargs="?", help="Omit to use the database test clock")
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    args.manifest.write_text(json.dumps(provision(args.api_url, args.clock_file), indent=2) + "\n")
