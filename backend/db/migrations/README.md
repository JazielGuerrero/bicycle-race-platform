# Database migrations

Ordered SQL files are applied once by `python db/migrate.py` using
`MIGRATION_DATABASE_URL`. The migration ledger and transaction lock prevent
duplicate application. The initial database roles are provisioned by
`db/init/01-roles.sh` in Compose. Application queries use the allowlisted
security-definer functions through the function gateway.

Migration 0011 upgrades the existing PoC schema in place. Historical migrations
remain immutable. The new functions expose persistence facts and parameterized
writes. Feature controllers own authorization, lifecycle, deadline, validation
and response rules and compose the functions within transactions.
