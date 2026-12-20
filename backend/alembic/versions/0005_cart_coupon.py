"""Add applied_coupon_id column to carts table.

Revision ID: 0005_cart_coupon
Revises: 0004_search_indexes
Create Date: 2026-12-20 02:12:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005_cart_coupon"
down_revision: str | None = "0004_search_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE carts ADD COLUMN applied_coupon_id UUID NULL")
    op.execute(
        "ALTER TABLE carts ADD CONSTRAINT fk_carts_applied_coupon_id_coupons "
        "FOREIGN KEY (applied_coupon_id) REFERENCES coupons (id) ON DELETE SET NULL"
    )
    op.execute("CREATE INDEX ix_carts_applied_coupon_id ON carts (applied_coupon_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_carts_applied_coupon_id")
    op.execute("ALTER TABLE carts DROP CONSTRAINT IF EXISTS fk_carts_applied_coupon_id_coupons")
    op.execute("ALTER TABLE carts DROP COLUMN IF EXISTS applied_coupon_id")
