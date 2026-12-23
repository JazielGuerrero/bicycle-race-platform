import os
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import errors


@pytest.fixture
def db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        yield connection
        connection.rollback()


def register(db, role="organiser", email=None):
    email = email or f"{uuid4().hex}@example.test"
    return db.execute("SELECT bicycle.register_user(%s,%s,%s,%s)",
                      (" Jane ", email, "hash", role)).fetchone()[0]


def test_normalized_email_uniqueness(db):
    email = f"{uuid4().hex}@example.test"
    user = register(db, email=email)
    with pytest.raises(errors.UniqueViolation), db.transaction():
        register(db, email=f" {email.upper()} ")
    assert db.execute("SELECT bicycle.resolve_user(%s)", (UUID(user["identifier"]),)).fetchone()[0] == user


def test_single_role(db):
    with pytest.raises(errors.CheckViolation), db.transaction():
        register(db, role="other")


def test_profile_role_and_owner(db):
    first = UUID(register(db, "team_lead")["identifier"])
    second = UUID(register(db, "team_lead")["identifier"])
    profile = db.execute("SELECT bicycle.create_profile(%s,%s,%s)", (first, "teams", " Team ")).fetchone()[0]
    assert db.execute("SELECT bicycle.list_profiles(%s,%s)", (first, "teams")).fetchone()[0] == [profile]
    assert db.execute("SELECT bicycle.list_profiles(%s,%s)", (second, "teams")).fetchone()[0] == []
    with pytest.raises(errors.InsufficientPrivilege), db.transaction():
        db.execute("SELECT bicycle.create_profile(%s,%s,%s)", (first, "organisers", "Forbidden"))


def test_failed_attempt_limit(db):
    email = f"{uuid4().hex}@example.test"
    register(db, email=email)
    for _ in range(10):
        assert not db.execute("SELECT bicycle.begin_sign_in(%s,%s)", (email, "test")).fetchone()[0]["throttled"]
        db.execute("SELECT bicycle.fail_sign_in(%s,%s)", (email, "test"))
    assert db.execute("SELECT bicycle.begin_sign_in(%s,%s)", (email, "test")).fetchone()[0]["throttled"]
    assert not db.execute("SELECT bicycle.begin_sign_in(%s,%s)", (email, "other")).fetchone()[0]["throttled"]
