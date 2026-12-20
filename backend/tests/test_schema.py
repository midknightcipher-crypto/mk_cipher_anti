from pathlib import Path

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from app.models import Base

EXPECTED_TABLES = {
    # Auth & RBAC (9)
    "users",
    "roles",
    "permissions",
    "role_permissions",
    "user_roles",
    "user_sessions",
    "email_verification_tokens",
    "password_reset_tokens",
    "addresses",
    # Media (1)
    "media_assets",
    # Catalog & Inventory snapshot (12)
    "departments",
    "categories",
    "collections",
    "sizes",
    "colors",
    "products",
    "product_images",
    "product_variants",
    "product_collections",
    "tags",
    "product_tags",
    "inventory",
    # Inventory movements (1)
    "inventory_movements",
    # Shopping (6)
    "carts",
    "cart_items",
    "wishlists",
    "wishlist_items",
    "recently_viewed_products",
    "recent_searches",
    # Coupons (2)
    "coupons",
    "coupon_usages",
    # Orders, Payments, Shipments, Returns (10)
    "orders",
    "order_items",
    "order_status_history",
    "payments",
    "payment_events",
    "shipments",
    "shipment_items",
    "shipment_tracking_events",
    "shipment_webhook_events",
    "returns",
    # Return items, Refunds, Reviews (4)
    "return_items",
    "refunds",
    "reviews",
    "review_images",
    # Content & Operations (7)
    "banners",
    "homepage_sections",
    "notifications",
    "contact_messages",
    "site_settings",
    "admin_activity_logs",
    "newsletter_subscribers",
}

JOIN_TABLES = {"role_permissions", "user_roles", "product_collections", "product_tags"}


def test_exact_52_table_count_and_names() -> None:
    actual_tables = set(Base.metadata.tables.keys())
    assert len(actual_tables) == 52
    assert actual_tables == EXPECTED_TABLES


def test_sorted_tables_has_no_circular_fk_dependencies() -> None:
    sorted_names = [t.name for t in Base.metadata.sorted_tables]
    assert len(sorted_names) == 52


def test_uuid_primary_keys_and_utc_timestamps() -> None:
    for table_name, table in Base.metadata.tables.items():
        if table_name not in JOIN_TABLES:
            assert "id" in table.c, f"{table_name} missing UUID id column"
            assert isinstance(table.c.id.type, PG_UUID), f"{table_name}.id must be PostgreSQL UUID"
        assert "created_at" in table.c, f"{table_name} missing created_at column"
        assert isinstance(table.c.created_at.type, DateTime)
        assert table.c.created_at.type.timezone is True, f"{table_name}.created_at must be UTC TZ"


def test_critical_constraints_and_indexes_exist() -> None:
    all_constraints = {
        c.name for table in Base.metadata.tables.values() for c in table.constraints if c.name
    }
    all_indexes = {
        i.name for table in Base.metadata.tables.values() for i in table.indexes if i.name
    }

    expected_constraints = {
        "ck_inventory_reserved_lte_on_hand",
        "ck_categories_no_self_parent",
        "ck_user_sessions_no_self_replace",
        "ck_reviews_rating_range",
        "ck_carts_owner_present",
        "ck_orders_buyer_present",
        "ck_colors_hex_valid",
        "ck_coupons_code_uppercase",
        "ck_users_email_lowercase",
    }
    assert expected_constraints.issubset(all_constraints)

    expected_indexes = {
        "ix_users_email_lower",
        "ix_coupons_code_upper",
        "uq_wishlist_items_null_variant",
    }
    assert expected_indexes.issubset(all_indexes)


def test_postgres_identifier_length_limit() -> None:
    too_long: list[str] = []
    for table in Base.metadata.tables.values():
        if len(table.name) > 63:
            too_long.append(table.name)
        for constraint in table.constraints:
            if constraint.name and len(constraint.name) > 63:
                too_long.append(constraint.name)
        for index in table.indexes:
            if index.name and len(index.name) > 63:
                too_long.append(index.name)
    assert not too_long, f"Identifiers exceeding PostgreSQL 63-byte limit: {too_long}"


def test_sql_exports_exist_and_seed_is_complete() -> None:
    root = Path(__file__).resolve().parents[2]
    schema_sql = (root / "database" / "schema.sql").read_text(encoding="utf-8")
    seed_sql = (root / "database" / "seed.sql").read_text(encoding="utf-8")

    assert schema_sql.count("CREATE TABLE ") == 52
    for size in ("XS", "S", "M", "L", "XL", "XXL"):
        assert f"'{size}'" in seed_sql
    for role in ("super_admin", "admin", "staff", "customer"):
        assert f"'{role}'" in seed_sql
    for category in ("t-shirts", "shirts", "jeans"):
        assert f"'{category}'" in seed_sql
