# Database Operations Guide

This guide covers common database operations including setup, migrations, and troubleshooting.

## Table of Contents
- [Database Setup](#database-setup)
- [Running Migrations](#running-migrations)
- [Resetting Databases](#resetting-databases)
- [Common Issues](#common-issues)
- [Testing](#testing)

## Database Setup

### Initial Setup

The project uses two PostgreSQL databases:
1. **db** (main database): `agent` - for sessions, messages, documents, and chunks
2. **vector-db**: `vector` - reserved for future use

Both databases use the `ankane/pgvector` Docker image which includes the pgvector extension for vector embeddings.

### Environment Variables

```bash
# Main database
DB_HOST=db
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=postgres
DB_NAME=agent
DB_EXTERNAL_PORT=5433  # Exposed to host

# Vector database (reserved)
VECTOR_DB_HOST=vector-db
VECTOR_DB_PORT=5432
VECTOR_DB_USER=postgres
VECTOR_DB_PASSWORD=postgres
VECTOR_DB_NAME=vector
VECTOR_DB_EXTERNAL_PORT=6432
```

### Starting the Databases

```bash
# Start all services including databases
docker compose -f infra/compose/docker-compose.dev.yml up -d

# Or just databases
docker compose -f infra/compose/docker-compose.dev.yml up -d db vector-db
```

## Running Migrations

### Using Alembic in Docker Container

The recommended way to run migrations is through the backend Docker container:

```bash
# Run all pending migrations
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic upgrade head

# Rollback one migration
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic downgrade -1

# View migration history
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic current

# View all migrations
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic history
```

### Creating New Migrations

```bash
# Auto-generate migration from model changes
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic revision --autogenerate -m "description of changes"

# Create empty migration
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic revision -m "description of changes"
```

### Using Local Environment

If you have Python environment set up locally:

```bash
cd backend

# Ensure DATABASE_URL is set
export DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5433/agent"

# Run migrations
alembic upgrade head

# Create migration
alembic revision --autogenerate -m "description"
```

## Resetting Databases

### Full Database Reset (Production/Development)

**⚠️ WARNING: This will delete all data in the database!**

```bash
# 1. Terminate all connections
docker exec compose-db-1 psql -U postgres -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'agent' AND pid <> pg_backend_pid()"

# 2. Drop and recreate database
docker exec compose-db-1 psql -U postgres -c "DROP DATABASE agent"
docker exec compose-db-1 psql -U postgres -c "CREATE DATABASE agent"

# 3. Run all migrations
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic upgrade head
```

### Test Database Reset

The test database (`agent_test`) is automatically managed by pytest fixtures.

To manually reset:

```bash
# Drop and recreate test database
docker exec compose-db-1 psql -U postgres -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'agent_test' AND pid <> pg_backend_pid()"
docker exec compose-db-1 psql -U postgres -c "DROP DATABASE IF EXISTS agent_test"
docker exec compose-db-1 psql -U postgres -c "CREATE DATABASE agent_test"

# Tests will run migrations automatically via init_db()
```

## Common Issues

### Issue: "column documents.owner does not exist"

**Cause**: Database schema is out of sync with code. The production database has an old schema.

**Solution**:
1. Reset the database (see [Full Database Reset](#full-database-reset-productiondevelopment))
2. Run migrations from scratch
3. Verify schema: `docker exec compose-db-1 psql -U postgres -d agent -c "\d documents"`

### Issue: Migration fails with "url" KeyError

**Cause**: `DATABASE_URL` environment variable is not set when running alembic.

**Solution**: Always include `-e DATABASE_URL=...` when running alembic in Docker:

```bash
docker exec -e DATABASE_URL="postgresql+asyncpg://postgres:postgres@db:5432/agent" \
  -w /app/backend \
  compose-backend-1 \
  alembic upgrade head
```

### Issue: "database is being accessed by other users"

**Cause**: Active connections to the database prevent dropping it.

**Solution**: Terminate all connections first:

```bash
docker exec compose-db-1 psql -U postgres -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'agent' AND pid <> pg_backend_pid()"
```

### Issue: Tests use different schema than production

**Cause**: Tests use `init_db()` which calls `Base.metadata.create_all()`, bypassing migrations.

**Prevention**:
- Run schema validation tests: `pytest backend/tests/test_database_schema.py -v`
- These tests compare the actual DB schema against SQLAlchemy models
- Add to CI/CD to catch schema drift early

## Testing

### Running Schema Validation Tests

```bash
# Basic schema validation (fast)
pytest backend/tests/test_database_schema.py -v

# Include migration tests (slow, requires database reset)
RUN_MIGRATION_TESTS=1 pytest backend/tests/test_database_schema.py -v
```

### Test Database vs Production Database

**Test Database** (`agent_test`):
- Automatically created by pytest fixtures
- Schema created via `Base.metadata.create_all()` (SQLAlchemy models)
- Cleaned between test runs
- Used for all integration tests

**Production Database** (`agent`):
- Created manually via Docker
- Schema created via Alembic migrations
- Persistent across application restarts
- Should match test DB schema

**Why they can differ**:
- If migrations are not kept in sync with models
- If production DB is not migrated after model changes
- If test fixtures bypass migrations

**Prevention**:
- Always run `test_database_schema.py` tests
- Keep migrations up to date with model changes
- Use `alembic revision --autogenerate` to create migrations from model changes

### Integration Test Requirements

Integration tests require:
1. PostgreSQL database running on `DB_EXTERNAL_PORT` (default: 5433)
2. Database must be accessible from host machine
3. Tests will auto-skip if database is unavailable

To run integration tests:

```bash
# Start database
docker compose -f infra/compose/docker-compose.dev.yml up -d db

# Run tests
pytest backend/tests/api_integration/ -v
```

## Migration Best Practices

1. **Always review autogenerated migrations** before applying them
2. **Test migrations on a copy of production data** before applying to production
3. **Keep migrations reversible** - ensure `downgrade()` works
4. **One logical change per migration** - easier to debug and rollback
5. **Include data migrations when needed** - not just schema changes
6. **Document complex migrations** - explain why the change was needed
7. **Run schema validation tests** after creating new migrations

## Backup and Restore

### Backup Database

```bash
# Backup to file
docker exec compose-db-1 pg_dump -U postgres agent > backup_$(date +%Y%m%d_%H%M%S).sql

# Backup with compression
docker exec compose-db-1 pg_dump -U postgres -Fc agent > backup_$(date +%Y%m%d_%H%M%S).dump
```

### Restore Database

```bash
# From SQL file
docker exec -i compose-db-1 psql -U postgres agent < backup.sql

# From compressed dump
docker exec -i compose-db-1 pg_restore -U postgres -d agent backup.dump
```

## Troubleshooting Checklist

When encountering database issues:

1. ✅ Check database is running: `docker ps | grep db`
2. ✅ Check migrations status: `alembic current` and `alembic history`
3. ✅ Verify DATABASE_URL is set correctly
4. ✅ Check schema matches models: `pytest backend/tests/test_database_schema.py`
5. ✅ Review recent migration files in `backend/alembic/versions/`
6. ✅ Check database logs: `docker logs compose-db-1 --tail 100`
7. ✅ Verify no stale connections: `docker exec compose-db-1 psql -U postgres -c "SELECT * FROM pg_stat_activity WHERE datname = 'agent'"`

## Additional Resources

- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [pgvector Documentation](https://github.com/pgvector/pgvector)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
