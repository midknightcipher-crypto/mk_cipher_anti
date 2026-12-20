"""Export PostgreSQL 17 DDL (database/schema.sql) and optional Alembic migration snapshot."""

import argparse
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.models import Base

ROOT_DIR = Path(__file__).resolve().parents[2]
SCHEMA_SQL_PATH = ROOT_DIR / "database" / "schema.sql"
MIGRATION_PATH = ROOT_DIR / "backend" / "alembic" / "versions" / "0002_full_48_table_schema.py"


def collect_statements() -> tuple[list[str], list[str]]:
    dialect = postgresql.dialect()
    tables = Base.metadata.sorted_tables
    if len(tables) != 48:
        raise RuntimeError(f"Expected 48 tables in metadata, found {len(tables)}")

    statements: list[str] = []
    for table in tables:
        statements.append(str(CreateTable(table).compile(dialect=dialect)).strip())
        for index in sorted(table.indexes, key=lambda idx: idx.name or ""):
            statements.append(str(CreateIndex(index).compile(dialect=dialect)).strip())

    drop_order = [table.name for table in reversed(tables)]
    return statements, drop_order


def build_schema_sql() -> str:
    dialect = postgresql.dialect()
    lines: list[str] = [
        "-- =============================================================================",
        "-- MIDKNIGHT CIPHER — PostgreSQL 17 Schema (48 Tables)",
        "-- Generated deterministically from SQLAlchemy 2.0 ORM metadata.",
        "-- Source of truth for migrations: backend/alembic/versions/",
        "-- =============================================================================",
        "",
        "BEGIN;",
        "",
        "CREATE EXTENSION IF NOT EXISTS pgcrypto;",
        "",
    ]

    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect)).strip()
        lines.append(f"-- Table: {table.name}")
        lines.append(f"{ddl};")
        for index in sorted(table.indexes, key=lambda idx: idx.name or ""):
            idx_ddl = str(CreateIndex(index).compile(dialect=dialect)).strip()
            lines.append(f"{idx_ddl};")
        lines.append("")

    lines.append("COMMIT;")
    lines.append("")
    return "\n".join(lines)


def build_migration_source() -> str:
    statements, drop_order = collect_statements()
    lines: list[str] = [
        '"""Create complete 48-table MIDKNIGHT CIPHER schema.',
        "",
        "Revision ID: 0002_full_48_table_schema",
        "Revises: 0001_initial_baseline",
        "Create Date: 2026-12-20 00:35:00+00:00",
        '"""',
        "",
        "from collections.abc import Sequence",
        "",
        "from alembic import op",
        "",
        'revision: str = "0002_full_48_table_schema"',
        'down_revision: str | None = "0001_initial_baseline"',
        "branch_labels: str | Sequence[str] | None = None",
        "depends_on: str | Sequence[str] | None = None",
        "",
        "# Immutable DDL snapshot generated from audited SQLAlchemy 2.0 metadata.",
        "UPGRADE_STATEMENTS: tuple[str, ...] = (",
    ]
    for stmt in statements:
        lines.append(f"    {stmt!r},")
    lines.extend(
        [
            ")",
            "",
            "DROP_ORDER: tuple[str, ...] = (",
        ]
    )
    for table_name in drop_order:
        lines.append(f"    {table_name!r},")
    lines.extend(
        [
            ")",
            "",
            "",
            "def upgrade() -> None:",
            "    for statement in UPGRADE_STATEMENTS:",
            "        op.execute(statement)",
            "",
            "",
            "def downgrade() -> None:",
            "    for table_name in DROP_ORDER:",
            '        op.execute(f"DROP TABLE IF EXISTS {table_name}")',
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export PostgreSQL DDL artifacts.")
    parser.add_argument(
        "--with-migration",
        action="store_true",
        help="Also write backend/alembic/versions/0002_full_48_table_schema.py",
    )
    args = parser.parse_args()

    sql = build_schema_sql()
    SCHEMA_SQL_PATH.write_text(sql, encoding="utf-8")
    print(f"Exported {len(Base.metadata.sorted_tables)} tables to {SCHEMA_SQL_PATH}")

    if args.with_migration:
        MIGRATION_PATH.write_text(build_migration_source(), encoding="utf-8")
        print(f"Wrote immutable migration snapshot to {MIGRATION_PATH}")


if __name__ == "__main__":
    main()
