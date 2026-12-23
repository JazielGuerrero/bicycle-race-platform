from contextlib import contextmanager

from psycopg import sql
from psycopg_pool import ConnectionPool

FUNCTIONS = {
    "decision_clock": 0, "register_user": 4, "resolve_user": 1,
    "begin_sign_in": 2, "fail_sign_in": 2, "create_profile": 3,
    "list_profiles": 2,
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
