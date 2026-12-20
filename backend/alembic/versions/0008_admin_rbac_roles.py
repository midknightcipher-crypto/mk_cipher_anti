"""Seed specialist admin RBAC roles and permission mappings.

Revision ID: 0008_admin_rbac_roles
Revises: 0007_shipment_webhook_events
Create Date: 2026-12-20 03:55:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008_admin_rbac_roles"
down_revision: str | None = "0007_shipment_webhook_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO roles (id, name, slug, description, is_system)
        VALUES
            (gen_random_uuid(), 'Product Manager', 'product_manager', 'Manage products, categories, collections, media, and storefront content.', true),
            (gen_random_uuid(), 'Inventory Manager', 'inventory_manager', 'View catalog and manage stock adjustments and movement logs.', true),
            (gen_random_uuid(), 'Order Manager', 'order_manager', 'Manage orders, shipments, returns, payments, and refunds.', true),
            (gen_random_uuid(), 'Customer Support', 'customer_support', 'Handle support messages, reviews, customers, and order inquiries.', true)
        ON CONFLICT (slug) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.slug = 'product_manager'
          AND p.code IN ('catalog.read', 'catalog.write', 'media.write', 'content.write', 'reviews.moderate')
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.slug = 'inventory_manager'
          AND p.code IN ('catalog.read', 'inventory.read', 'inventory.write')
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.slug = 'order_manager'
          AND p.code IN ('orders.read', 'orders.write', 'payments.read', 'refunds.write', 'shipments.read', 'shipments.write', 'returns.write', 'customers.read')
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.slug = 'customer_support'
          AND p.code IN ('customers.read', 'orders.read', 'shipments.read', 'returns.write', 'reviews.moderate', 'support.write')
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM roles
        WHERE slug IN ('product_manager', 'inventory_manager', 'order_manager', 'customer_support')
        """
    )
