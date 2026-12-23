from contextlib import contextmanager

from psycopg import sql
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

FUNCTIONS = {
    "acquire_lock": 1,
    "acquire_shared_lock": 1,
    "acquire_text_lock": 1,
    "insert_user": 4,
    "resolve_user": 1,
    "user_by_email": 1,
    "delete_failures": 3,
    "count_failures": 2,
    "insert_failure": 3,
    "insert_profile": 3,
    "profile_by_id": 1,
    "profiles_by_owner": 2,
    "update_profile": 2,
    "insert_membership": 2,
    "memberships_by_team": 1,
    "insert_attachment": 4,
    "attachment_by_id": 1,
    "delete_attachment": 1,
    "insert_edition": 3,
    "edition_by_id": 1,
    "all_editions": 0,
    "update_edition": 7,
    "update_setup_document": 2,
    "insert_race": 1,
    "race_by_id": 1,
    "race_by_edition": 1,
    "update_route": 2,
    "update_results_document": 2,
    "insert_entry": 5,
    "entry_by_id": 1,
    "entries_by_edition": 1,
    "entries_by_owner": 1,
    "entries_by_team": 1,
    "entry_riders_by_rider": 1,
    "entry_riders_by_entry": 1,
    "update_entry": 3,
    "update_rider_name": 3,
    "delete_entry_riders": 1,
    "insert_entry_rider": 3,
    "result_by_entry": 1,
    "upsert_result": 4,
    "decision_clock": 0,
    "active_attachment_identifiers": 0,
}


class Gateway:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool

    @contextmanager
    def transaction(self):
        with self.pool.connection() as connection:

            def call(name, *parameters):
                if name not in FUNCTIONS or FUNCTIONS[name] != len(parameters):
                    raise ValueError("Database function is not allowlisted")
                query = sql.SQL("SELECT bicycle.{}({})").format(
                    sql.Identifier(name),
                    sql.SQL(", ").join(sql.Placeholder() for _ in parameters),
                )
                return connection.execute(
                    query,
                    tuple(Jsonb(p) if isinstance(p, dict) else p for p in parameters),
                ).fetchone()[0]

            yield call

    def call(self, name, *parameters):
        with self.transaction() as call:
            return call(name, *parameters)
