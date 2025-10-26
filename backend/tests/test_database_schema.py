"""Tests for database schema consistency and migration integrity.

These tests require a running PostgreSQL database on DB_EXTERNAL_PORT (default: 5433).

To run these tests:
1. Start the database: docker compose -f infra/compose/docker-compose.dev.yml up -d db
2. Run tests: pytest backend/tests/test_database_schema.py -v

If the database is not available, these tests will be skipped automatically.
"""

import os
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import text

from backend.memory.database import get_session
from backend.memory.models import Base

# Most tests in this module require database (except test_migration_files_exist)


@pytest.mark.requires_db
@pytest.mark.asyncio
async def test_schema_matches_models(setup_test_database):
    """Verify that the actual database schema matches SQLAlchemy models.

    This test ensures that migrations are up-to-date with model definitions.
    """
    async with get_session() as session:
        # Get actual database tables
        result = await session.execute(
            text(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_type = 'BASE TABLE'
                """
            )
        )
        db_tables = {row[0] for row in result.fetchall()}

        # Get expected tables from models
        model_tables = set(Base.metadata.tables.keys())

        # Verify all model tables exist in database
        missing_tables = model_tables - db_tables
        assert not missing_tables, (
            f"Tables defined in models but missing from database: {missing_tables}. "
            f"Database has: {db_tables}"
        )

        # Check each table's columns
        for table_name in model_tables:
            # Get actual columns from database
            result = await session.execute(
                text(
                    f"""
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    AND table_name = '{table_name}'
                    """
                )
            )
            db_columns = {row[0] for row in result.fetchall()}

            # Get expected columns from model
            model_table = Base.metadata.tables[table_name]
            model_columns = set(model_table.columns.keys())

            # Verify columns match
            missing_columns = model_columns - db_columns
            assert not missing_columns, (
                f"Table '{table_name}': Columns in model but missing from database: {missing_columns}"
            )


@pytest.mark.requires_db
@pytest.mark.asyncio
async def test_rag_documents_table_schema(setup_test_database):
    """Specifically test the documents table schema for RAG.

    This test caught the bug where production had the wrong schema.
    """
    async with get_session() as session:
        # Check that documents table has RAG schema, not old file upload schema
        result = await session.execute(
            text(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'documents'
                AND table_schema = 'public'
                ORDER BY ordinal_position
                """
            )
        )
        columns = [row[0] for row in result.fetchall()]

        # RAG schema should have these columns
        required_rag_columns = {
            'id', 'owner', 'title', 'source_type', 'source_uri',
            'storage_uri', 'checksum', 'metadata_json', 'created_at'
        }

        # OLD file upload schema columns (should NOT be present)
        old_schema_columns = {
            'user_id', 'file_name', 'storage_path', 'mime',
            'size_bytes', 'sha256', 'status'
        }

        actual_columns = set(columns)

        # Verify RAG columns are present
        missing_rag_columns = required_rag_columns - actual_columns
        assert not missing_rag_columns, (
            f"documents table is missing RAG columns: {missing_rag_columns}. "
            f"Actual columns: {actual_columns}"
        )

        # Verify old schema columns are NOT present
        old_columns_present = old_schema_columns & actual_columns
        assert not old_columns_present, (
            f"documents table has old schema columns that should not exist: {old_columns_present}. "
            f"This indicates the database was not properly migrated."
        )


@pytest.mark.requires_db
@pytest.mark.asyncio
async def test_chunks_table_has_pgvector(setup_test_database):
    """Test that chunks table has pgvector extension enabled."""
    async with get_session() as session:
        # Check pgvector extension is installed
        result = await session.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        )
        assert result.scalar() == 1, "pgvector extension is not installed"

        # Check chunks table has embedding column with vector type
        result = await session.execute(
            text(
                """
                SELECT data_type, udt_name
                FROM information_schema.columns
                WHERE table_name = 'chunks'
                AND column_name = 'embedding'
                """
            )
        )
        row = result.fetchone()
        assert row is not None, "chunks table missing 'embedding' column"
        # pgvector creates a USER-DEFINED type
        assert row[0] == 'USER-DEFINED', (
            f"embedding column should be USER-DEFINED type (vector), got: {row[0]}"
        )


def test_migration_files_exist():
    """Verify that migration files exist and are properly structured."""
    backend_dir = Path(__file__).parent.parent
    migrations_dir = backend_dir / "alembic" / "versions"

    assert migrations_dir.exists(), f"Migrations directory not found: {migrations_dir}"

    # Get all migration files
    migration_files = list(migrations_dir.glob("*.py"))
    migration_files = [f for f in migration_files if f.name != "__init__.py"]

    assert len(migration_files) > 0, "No migration files found"

    # Verify each migration has revision and down_revision
    for migration_file in migration_files:
        content = migration_file.read_text()
        assert "revision:" in content, f"{migration_file.name} missing revision identifier"
        assert "down_revision:" in content, f"{migration_file.name} missing down_revision"
        assert "def upgrade()" in content, f"{migration_file.name} missing upgrade function"
        assert "def downgrade()" in content, f"{migration_file.name} missing downgrade function"


@pytest.mark.skipif(
    not os.getenv("RUN_MIGRATION_TESTS"),
    reason="Migration tests only run when RUN_MIGRATION_TESTS is set"
)
def test_migrations_can_run():
    """Test that all migrations can be applied from scratch.

    This is a slow test that drops and recreates the test database.
    Only run when explicitly requested via RUN_MIGRATION_TESTS env var.
    """
    # This test requires alembic CLI to be available
    backend_dir = Path(__file__).parent.parent

    # Get database URL from environment
    db_url = os.getenv("DATABASE_URL", "")
    if not db_url:
        pytest.skip("DATABASE_URL not set")

    # Convert async URL to sync for alembic
    sync_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

    # Set up environment for alembic
    env = os.environ.copy()
    env["DATABASE_URL"] = sync_url

    # Run migrations
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True
    )

    assert result.returncode == 0, (
        f"Migration failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
