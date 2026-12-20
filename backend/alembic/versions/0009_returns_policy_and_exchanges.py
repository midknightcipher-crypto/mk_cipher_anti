"""Extend returns for exchanges, inspection status, images, and configurable policy.

Revision ID: 0009_returns_policy_exchanges
Revises: 0008_admin_rbac_roles
Create Date: 2026-12-20 04:10:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009_returns_policy_exchanges"
down_revision: str | None = "0008_admin_rbac_roles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE returns
            ADD COLUMN request_type VARCHAR(20) NOT NULL DEFAULT 'return',
            ADD COLUMN exchange_variant_id UUID NULL REFERENCES product_variants(id) ON DELETE SET NULL,
            ADD COLUMN inspection_status VARCHAR(20) NOT NULL DEFAULT 'pending',
            ADD COLUMN supporting_image_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
            ADD COLUMN received_at TIMESTAMPTZ NULL
        """
    )
    op.execute(
        "ALTER TABLE returns ADD CONSTRAINT ck_returns_request_type_valid "
        "CHECK (request_type IN ('return', 'exchange'))"
    )
    op.execute(
        "ALTER TABLE returns ADD CONSTRAINT ck_returns_inspection_status_valid "
        "CHECK (inspection_status IN ('pending', 'passed', 'failed', 'partial'))"
    )
    op.execute(
        """
        INSERT INTO site_settings (id, setting_key, value_json, group_name, description, is_public)
        VALUES (
            gen_random_uuid(),
            'returns.policy',
            '{
                "return_window_days": 14,
                "exchange_enabled": true,
                "require_delivered": true,
                "require_images_for_damaged": false,
                "max_supporting_images": 4,
                "allowed_reasons": [
                    "Size too small",
                    "Size too large",
                    "Fit not as expected",
                    "Damaged or defective",
                    "Wrong item received",
                    "Changed mind"
                ]
            }'::jsonb,
            'returns',
            'Configurable return and exchange eligibility policy.',
            true
        )
        ON CONFLICT (setting_key) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM site_settings WHERE setting_key = 'returns.policy'")
    op.execute("ALTER TABLE returns DROP CONSTRAINT IF EXISTS ck_returns_inspection_status_valid")
    op.execute("ALTER TABLE returns DROP CONSTRAINT IF EXISTS ck_returns_request_type_valid")
    op.execute(
        """
        ALTER TABLE returns
            DROP COLUMN IF EXISTS received_at,
            DROP COLUMN IF EXISTS supporting_image_urls,
            DROP COLUMN IF EXISTS inspection_status,
            DROP COLUMN IF EXISTS exchange_variant_id,
            DROP COLUMN IF EXISTS request_type
        """
    )
