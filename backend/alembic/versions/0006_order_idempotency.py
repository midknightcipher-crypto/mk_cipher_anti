"""Add idempotency_key to orders and seed checkout.settings.

Revision ID: 0006_order_idempotency
Revises: 0005_cart_coupon
Create Date: 2026-12-20 02:23:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_order_idempotency"
down_revision: str | None = "0005_cart_coupon"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE orders ADD COLUMN idempotency_key VARCHAR(120) NULL")
    op.execute(
        "CREATE UNIQUE INDEX uq_orders_idempotency_key "
        "ON orders (idempotency_key) WHERE idempotency_key IS NOT NULL"
    )
    op.execute(
        """
        INSERT INTO site_settings (id, setting_key, value_json, group_name, description, is_public)
        VALUES (
            gen_random_uuid(),
            'checkout.settings',
            '{"guest_checkout_enabled": true, "cod_enabled": true, "stripe_enabled": true, "cod_max_amount_minor": 2000000}'::jsonb,
            'checkout',
            'Public checkout toggles for guest checkout and payment methods.',
            true
        )
        ON CONFLICT (setting_key) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM site_settings WHERE setting_key = 'checkout.settings'")
    op.execute("DROP INDEX IF EXISTS uq_orders_idempotency_key")
    op.execute("ALTER TABLE orders DROP COLUMN IF EXISTS idempotency_key")
