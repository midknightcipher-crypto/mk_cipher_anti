"""Initial baseline migration for MIDKNIGHT CIPHER.

Revision ID: 0001_initial_baseline
Revises:
Create Date: 2026-12-20 00:10:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_initial_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Ensure pgcrypto is available for database-side UUID helpers if needed.
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")


def downgrade() -> None:
    # Do not drop pgcrypto automatically as shared databases may rely on it.
    pass
