from contextlib import contextmanager

from psycopg import sql
from psycopg_pool import ConnectionPool

FUNCTIONS = {
    "completion_document_identifier": 2,
    "replace_results_document": 5, "read_results_document": 2,
    "save_result": 4, "read_result": 3, "read_results": 2,
    "decision_clock": 0, "register_user": 4, "resolve_user": 1,
    "begin_sign_in": 2, "fail_sign_in": 2, "create_profile": 3,
    "list_profiles": 2, "read_profile": 3, "rename_profile": 4,
    "create_edition": 5, "list_editions": 2, "read_edition": 2, "patch_edition": 3,
    "active_attachment_identifiers": 0, "replace_setup_document": 5, "read_setup_document": 2, "read_draft_entries": 2,
    "save_entry": 5, "patch_entry": 4, "read_entry": 2, "list_owned_entries": 1,
    "associate_roster_member": 3, "list_roster_members": 2,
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
                    sql.Identifier(name), sql.SQL(", ").join(
                        sql.Placeholder() for _ in parameters
                    )
                )
                return connection.execute(query, parameters).fetchone()[0]
            yield call

    def call(self, name, *parameters):
        with self.transaction() as call:
            return call(name, *parameters)
