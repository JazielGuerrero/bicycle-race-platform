# Database migrations

Reserved for ordered, versioned schema and PostgreSQL function definitions. No migrations are implemented. Application data access must use database functions; migrations may contain DDL. Migration credentials must be separate from the function-only runtime role. Choose and document migration tooling in the packaging/database implementation task.
