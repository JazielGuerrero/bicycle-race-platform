"""Run the existing HTTP acceptance suites serially against a disposable backend."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from behave.parser import parse_file

from cancellation_fixtures import PHASES, provision as cancellation_fixtures
from registration_fixtures import TIMES, clock, provision as registration_fixtures

ROOT = Path(__file__).resolve().parents[2]
DRIVER = Path(__file__).with_name("clock.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Disposable fixture directory")
    parser.add_argument("--server-clock-file", required=True,
                        help="Path to the deadline clock file on the PostgreSQL server")
    parser.add_argument("--fixtures-only", action="store_true", help="Rerun the four suites with externally provisioned fixtures")
    args = parser.parse_args()
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    api = os.environ["BDD_API_URL"]
    command = str(DRIVER)
    failures = []

    def run(*selectors, **settings):
        options = {"api_base_url": api, **settings}
        arguments = [f"{key}={value}" for key, value in options.items()]
        invocation = [sys.executable, "-m", "behave", "--format", "progress", *selectors]
        for argument in arguments:
            invocation.extend(["-D", argument])
        print("Running", *selectors, flush=True)
        if subprocess.run(invocation, cwd=ROOT / "scenarios").returncode:
            failures.extend(selectors)

    def controlled(feature, mapping, settings):
        ordinary = []
        controlled_cases = []
        path = f"features/{feature}.feature"
        for item in parse_file(str(ROOT / "scenarios" / path)).scenarios:
            for scenario in getattr(item, "scenarios", [item]):
                selector = f"{path}:{scenario.line}"
                instant = mapping.get(scenario.steps[0].name)
                if instant:
                    controlled_cases.append((selector, instant))
                else:
                    ordinary.append(selector)
        clock("reset")
        run(*ordinary, **settings)
        for selector, instant in controlled_cases:
            clock(instant)
            run(selector, **settings)
        clock("reset")

    try:
        clock("reset")
        if not args.fixtures_only:
            expired = subprocess.check_output([sys.executable, str(DRIVER.with_name("expired_session.py"))], text=True).strip()
            run("features/account_access.feature", expired_session_cookie=expired)
            run("features/private_draft_editions.feature", "features/edition_publication.feature",
                "features/team_lead_rosters.feature")
            run("features/team_withdrawal.feature", isolated_clock_command=command)
            run("features/supporting_documents.feature", document_clock_fixture=command)
            run("features/team_results.feature", results_clock_command=command)
            run("features/edition_completion.feature", completion_clock_command=command)

        registration_fixtures(api, directory)
        cancellation_manifest = directory / "cancellation.json"
        cancellation_manifest.write_text(json.dumps(cancellation_fixtures(api, None), indent=2))
        controlled("team_registration", {
            f"an isolated registration time fixture for {case}": instant
            for case, instant in TIMES.items()
        }, {"registration_time_fixtures": directory})
        controlled("rider_scheduling", {
            'an isolated scheduling fixture "disqualified" with a disqualified first entry and open second Edition': "2027-07-06T12:00:00Z",
            **{f'an isolated scheduling fixture "{case}" with two overlapping participating entries selecting John': "2027-07-05T00:00:00Z"
               for case in ("alert_withdraw", "alert_cancel")},
        }, {"scheduling_fixture_file": directory / "scheduling.json",})
        controlled("edition_cancellation", {
            f'an isolated cancellation Edition in "{phase}"': instant
            for phase, instant in PHASES.items()
        }, {"cancellation_fixtures": cancellation_manifest})
        deadline_file = directory / "deadline-clock"
        deadline_file.write_text("2027-06-28 00:00:00\n", encoding="ascii")
        subprocess.run([sys.executable, str(DRIVER), "file", args.server_clock_file], check=True)
        run("features/registration_deadline.feature", deadline_clock_file=deadline_file)
    finally:
        clock("reset")
    if failures:
        raise SystemExit("Failed acceptance invocations: " + ", ".join(failures))


if __name__ == "__main__":
    main()
