# Database migrations

Ordered SQL files are applied once by `python db/migrate.py` using
`MIGRATION_DATABASE_URL`. The migration ledger and transaction lock prevent
duplicate application. The initial database roles are provisioned by
`db/init/01-roles.sh` in Compose. Application queries use the allowlisted
security-definer functions through the function gateway.
