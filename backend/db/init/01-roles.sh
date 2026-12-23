#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=runtime_password="$BICYCLE_RUNTIME_PASSWORD" <<'SQL'
CREATE ROLE bicycle_owner NOLOGIN;
CREATE ROLE bicycle_runtime LOGIN PASSWORD :'runtime_password';
SQL
