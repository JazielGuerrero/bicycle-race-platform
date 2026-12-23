import os
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest
from psycopg import errors


@pytest.fixture
def db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        yield connection
        connection.rollback()


def query(db, name, *parameters):
    from psycopg import sql

    statement = sql.SQL("SELECT bicycle.{}({})").format(
        sql.Identifier(name), sql.SQL(", ").join(sql.Placeholder() for _ in parameters)
    )
    return db.execute(statement, parameters).fetchone()[0]


def register(db, email=None):
    return query(
        db,
        "insert_user",
        " Jane ",
        email or f"{uuid4().hex}@example.test",
        "hash",
        "organiser",
    )


def test_user_persistence_and_uniqueness(db):
    user = register(db)
    assert user["name"] == " Jane "
    assert query(db, "user_by_email", user["email"]) == user
    with pytest.raises(errors.UniqueViolation), db.transaction():
        register(db, user["email"])


def test_profiles_and_foreign_keys(db):
    user = register(db)
    profile = query(db, "insert_profile", user["identifier"], "teams", " Team ")
    assert query(db, "profile_by_id", profile["identifier"]) == profile
    assert query(db, "profiles_by_owner", user["identifier"], "teams") == [profile]
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        query(db, "insert_profile", uuid4(), "teams", "name")


def test_failure_persistence(db):
    email = f"{uuid4().hex}@example.test"
    now = query(db, "decision_clock")
    for _ in range(11):
        query(db, "insert_failure", email, "test", now)
    assert query(db, "count_failures", email, "test") == 11
    assert query(db, "count_failures", email, "other") == 0
    query(db, "delete_failures", email, "test", now)
    assert query(db, "count_failures", email, "test") == 0


def test_runtime_cannot_access_tables(db):
    with pytest.raises(errors.InsufficientPrivilege), db.transaction():
        db.execute("SELECT * FROM bicycle.users")


def test_entry_and_document_persistence(db):
    user = register(db)
    owner = user["identifier"]
    team = query(db, "insert_profile", owner, "teams", "Team")
    rider = query(db, "insert_profile", owner, "riders", "Rider")
    team_id, rider_id = team["identifier"], rider["identifier"]
    assert query(db, "insert_membership", team_id, rider_id)
    assert query(db, "insert_membership", team_id, rider_id) is None
    assert query(db, "memberships_by_team", team_id)[0]["rider_identifier"] == rider_id
    document = str(uuid4())
    query(db, "insert_attachment", document, owner, "setup.pdf", 100)
    edition = query(db, "insert_edition", owner, "Edition", document)
    edition_id = edition["identifier"]
    race = query(db, "insert_race", edition_id)
    assert query(db, "race_by_edition", edition_id) == race
    entry = query(
        db, "insert_entry", edition_id, team_id, owner, "Snapshot", "participating"
    )
    entry_id = entry["identifier"]
    with pytest.raises(errors.UniqueViolation), db.transaction():
        query(
            db, "insert_entry", edition_id, team_id, owner, "Snapshot", "participating"
        )
    query(db, "insert_entry_rider", entry_id, rider_id, "Rider snapshot")
    assert query(db, "entry_riders_by_entry", entry_id) == query(
        db, "entry_riders_by_rider", rider_id
    )
    query(db, "update_rider_name", entry_id, rider_id, "Changed snapshot")
    assert (
        query(db, "entry_riders_by_entry", entry_id)[0]["rider_name"]
        == "Changed snapshot"
    )
    query(db, "update_entry", entry_id, "withdraw", "Updated team")
    assert query(db, "entries_by_owner", owner) == query(
        db, "entries_by_edition", edition_id
    )
    assert query(db, "entry_by_id", entry_id)["status"] == "withdraw"
    # Persistence accepts caller-selected values without evaluating eligibility.
    result = query(db, "upsert_result", entry_id, "finished", 1, 7200)
    assert query(db, "result_by_entry", entry_id) == result
    # Numeric facts are lossless even beyond Python's JSON integer digit limit.

    large_duration = "9" * 5000
    large = query(db, "upsert_result", entry_id, "finished", 1, Decimal(large_duration))
    assert large["duration_seconds"] == large_duration
    assert query(db, "result_by_entry", entry_id) == large
    replaced = query(db, "upsert_result", entry_id, "did_not_finish", None, None)
    assert replaced["identifier"] == result["identifier"]
    assert replaced["position"] is None
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        query(db, "delete_attachment", document)
    new_document = str(uuid4())
    query(db, "insert_attachment", new_document, owner, "replacement.pdf", 200)
    query(db, "update_setup_document", edition_id, new_document)
    query(db, "delete_attachment", document)
    assert query(db, "attachment_by_id", document) is None
    assert (
        query(db, "edition_by_id", edition_id)["setup_document_identifier"]
        == new_document
    )


def test_runtime_cannot_initialize_seed(db):
    with pytest.raises(errors.InsufficientPrivilege), db.transaction():
        query(db, "insert_seed_marker")
