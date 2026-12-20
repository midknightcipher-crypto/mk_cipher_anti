"""Apply database/seed.sql idempotently and print core table counts."""

from pathlib import Path

from sqlalchemy import text

from app.db.session import engine

ROOT_DIR = Path(__file__).resolve().parents[2]
SEED_SQL_PATH = ROOT_DIR / "database" / "seed.sql"


def main() -> None:
    seed_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(seed_sql))
    with engine.connect() as conn:
        counts = {
            "tables": conn.execute(
                text(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                    "AND table_name != 'alembic_version'"
                )
            ).scalar_one(),
            "roles": conn.execute(text("SELECT COUNT(*) FROM roles")).scalar_one(),
            "permissions": conn.execute(text("SELECT COUNT(*) FROM permissions")).scalar_one(),
            "role_permissions": conn.execute(
                text("SELECT COUNT(*) FROM role_permissions")
            ).scalar_one(),
            "departments": conn.execute(text("SELECT COUNT(*) FROM departments")).scalar_one(),
            "categories": conn.execute(text("SELECT COUNT(*) FROM categories")).scalar_one(),
            "sizes": conn.execute(text("SELECT COUNT(*) FROM sizes")).scalar_one(),
            "colors": conn.execute(text("SELECT COUNT(*) FROM colors")).scalar_one(),
            "site_settings": conn.execute(text("SELECT COUNT(*) FROM site_settings")).scalar_one(),
            "homepage_sections": conn.execute(
                text("SELECT COUNT(*) FROM homepage_sections")
            ).scalar_one(),
        }
    print("Seed applied successfully:", counts)


if __name__ == "__main__":
    main()
