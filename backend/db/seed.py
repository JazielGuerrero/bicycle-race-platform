"""Seed the fictional demonstration once, using migration credentials."""

import os
from datetime import timedelta, timezone

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from pwdlib import PasswordHash

from bicycle_backend.shared.documents import PrivateFiles


def pdf(lines):
    stream = (
        b"BT /F1 12 Tf 20 160 Td "
        + b" Tj 0 -20 Td ".join(f"({line})".encode("ascii") for line in lines)
        + b" Tj ET"
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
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
    return (
        content
        + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )


def seed():
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as db:
        db.execute("SET ROLE bicycle_owner")

        def query(name, *parameters):
            statement = sql.SQL("SELECT bicycle.{}({})").format(
                sql.Identifier(name),
                sql.SQL(", ").join(sql.Placeholder() for _ in parameters),
            )
            return db.execute(
                statement,
                tuple(Jsonb(p) if isinstance(p, dict) else p for p in parameters),
            ).fetchone()[0]

        query("acquire_lock", 195731)
        if query("seed_marker"):
            return
        files = PrivateFiles(
            os.environ.get("ATTACHMENT_DIRECTORY", "private-attachments")
        )
        password_hash = PasswordHash.recommended().hash("BicycleDemo2027!")
        jane, john, alex = [
            query("insert_user", name, email, password_hash, role)["identifier"]
            for name, email, role in [
                ("Jane Doe", "jane@example.test", "organiser"),
                ("John Doe", "john@example.test", "team_lead"),
                ("Alex Doe", "alex@example.test", "team_lead"),
            ]
        ]
        organiser = query("insert_profile", jane, "organisers", "Sky Events")[
            "identifier"
        ]
        teams = []
        for lead, name, names in [
            (john, "Blue Heron Cycling", ["Morgan Doe", "Zoe Doe"]),
            (alex, "Cedar Wheel Club", ["Aaron Doe", "Casey Doe"]),
        ]:
            team = query("insert_profile", lead, "teams", name)
            riders = [query("insert_profile", lead, "riders", rider) for rider in names]
            for rider in riders:
                query("insert_membership", team["identifier"], rider["identifier"])
            teams.append((team, riders))
        anchor = (
            query("decision_clock")
            .astimezone(timezone.utc)
            .replace(hour=0, minute=0, second=0, microsecond=0)
        )
        for name, days, state in [
            ("Sky Circuit draft", 30, "draft"),
            ("Sky Circuit future", 45, "planned"),
            ("Sky Circuit preparation", -1, "confirmed"),
            ("Sky Circuit results", -5, "completed"),
            ("Sky Circuit public cancellation", 60, "public_cancelled"),
            ("Sky Circuit private cancellation", 75, "private_cancelled"),
        ]:
            content = pdf(["Sky Circuit", "Sky Square to Cedar Park"])
            document = files.save(content)
            query("insert_attachment", document, jane, "sky-setup.pdf", len(content))
            edition = query("insert_edition", jane, name, document)
            start = anchor + timedelta(days=days, hours=9)
            end = start + timedelta(hours=8)
            published = (
                None
                if state in ("draft", "private_cancelled")
                else min(anchor, start - timedelta(days=22))
            )
            final = (
                "completed"
                if state == "completed"
                else "cancelled" if state.endswith("cancelled") else None
            )
            setup = {
                "edition_year": start.year,
                "responsible_organiser_identifier": organiser,
                "time_zone": "UTC",
                "scheduled_start": start.isoformat(),
                "scheduled_end": end.isoformat(),
                "min_teams": 1,
                "max_teams": 8,
                "min_riders_per_team": 1,
                "max_riders_per_team": 3,
            }
            if published:
                setup["published_organiser"] = {
                    "identifier": organiser,
                    "name": "Sky Events",
                }
            query(
                "update_edition",
                edition["identifier"],
                name,
                setup,
                start,
                end,
                published,
                final,
            )
            race = query("insert_race", edition["identifier"])
            query("update_route", race["identifier"], "Sky Square to Cedar Park")
            if state in ("confirmed", "completed"):
                for index, (team, riders) in enumerate(teams):
                    entry = query(
                        "insert_entry",
                        edition["identifier"],
                        team["identifier"],
                        team["owner_identifier"],
                        team["name"],
                        "participating",
                    )
                    for rider in riders:
                        query(
                            "insert_entry_rider",
                            entry["identifier"],
                            rider["identifier"],
                            rider["name"],
                        )
                    if state == "completed":
                        query(
                            "upsert_result",
                            entry["identifier"],
                            "finished" if index == 0 else "did_not_finish",
                            1 if index == 0 else None,
                            7200 if index == 0 else None,
                        )
            if state == "completed":
                content = pdf(
                    [
                        "Sky Circuit Results",
                        "1. Blue Heron Cycling - 7200 seconds",
                        "Cedar Wheel Club - Did not finish",
                    ]
                )
                document = files.save(content)
                query(
                    "insert_attachment", document, jane, "sky-results.pdf", len(content)
                )
                query("update_results_document", race["identifier"], document)
        query("insert_seed_marker")


if __name__ == "__main__":
    seed()
