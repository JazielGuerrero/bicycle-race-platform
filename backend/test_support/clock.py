#!/usr/bin/env python3
"""Privileged clock driver for a dedicated BDD database only."""
import os
import sys
from datetime import datetime

import psycopg
from psycopg import sql


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "freeze":
        args = args[1:]
    file_clock = len(args) == 2 and args[0] == "file"
    if not file_clock and len(args) != 1:
        raise SystemExit("Usage: clock.py [freeze] <UTC timestamp> | file <server path> | reset | restore")
    argument = args[0]
    with psycopg.connect(os.environ["BDD_MIGRATION_DATABASE_URL"]) as connection:
        if file_clock:
            # The migration principal can read the specified file on the isolated
            # PostgreSQL host. Expose only that file through a restricted helper.
            expression = sql.SQL("SELECT pg_read_file({})::timestamp AT TIME ZONE 'UTC'").format(sql.Literal(args[1]))
            connection.execute(sql.SQL("""
                CREATE OR REPLACE FUNCTION bicycle.bdd_file_clock() RETURNS timestamptz
                LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
                AS {}
            """).format(sql.Literal(expression.as_string(connection))))
            connection.execute("REVOKE ALL ON FUNCTION bicycle.bdd_file_clock() FROM PUBLIC")
            connection.execute("GRANT EXECUTE ON FUNCTION bicycle.bdd_file_clock() TO bicycle_owner")
        connection.execute("SET ROLE bicycle_owner")
        if file_clock:
            expression = sql.SQL("SELECT bicycle.bdd_file_clock()")
        elif argument in ("reset", "restore"):
            expression = sql.SQL("SELECT clock_timestamp()")
        else:
            instant = datetime.fromisoformat(argument.replace("Z", "+00:00"))
            if instant.utcoffset() is None or instant.utcoffset().total_seconds() != 0:
                raise ValueError("Expected UTC timestamp")
            expression = sql.SQL("SELECT {}::timestamptz").format(sql.Literal(instant))
        connection.execute(sql.SQL("""
            CREATE OR REPLACE FUNCTION bicycle.decision_clock() RETURNS timestamptz
            LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = bicycle, pg_catalog, pg_temp
            AS {}
        """).format(sql.Literal(expression.as_string(connection))))
        connection.execute("RESET ROLE")
        if not file_clock:
            connection.execute("DROP FUNCTION IF EXISTS bicycle.bdd_file_clock()")


if __name__ == "__main__":
    main()
