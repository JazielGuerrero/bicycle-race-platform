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
    if len(args) != 1:
        raise SystemExit("Usage: clock.py [freeze] <UTC timestamp> | reset | restore")
    argument = args[0]
    with psycopg.connect(os.environ["BDD_MIGRATION_DATABASE_URL"]) as connection:
        connection.execute("SET ROLE bicycle_owner")
        if argument in ("reset", "restore"):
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


if __name__ == "__main__":
    main()
