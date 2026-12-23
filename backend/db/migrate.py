"""Apply ordered migrations using separately provisioned migration credentials."""
import os
from pathlib import Path

import psycopg


def main():
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(195729)")
        connection.execute("CREATE TABLE IF NOT EXISTS public.schema_migrations (identifier uuid PRIMARY KEY DEFAULT gen_random_uuid(), version text UNIQUE NOT NULL)")
        for migration in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            if not connection.execute("SELECT 1 FROM public.schema_migrations WHERE version=%s", (migration.name,)).fetchone():
                connection.execute(migration.read_text())
                connection.execute("INSERT INTO public.schema_migrations(version) VALUES (%s)", (migration.name,))


if __name__ == "__main__":
    main()
    if os.environ.get("DEMO_SEED", "false").lower() == "true":
        from seed import seed
        seed()
