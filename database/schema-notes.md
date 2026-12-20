# Database Schema Notes — 48-Table Architecture

## Core Conventions

- **Engine:** PostgreSQL 17
- **Primary keys:** UUID v4 (`UUID(as_uuid=True)`) on every entity table (composite PKs on the 4 join tables: `role_permissions`, `user_roles`, `product_collections`, `product_tags`).
- **Timestamps:** UTC timezone-aware (`TIMESTAMPTZ`) via `CreatedAtMixin` / `TimestampMixin`.
- **Money:** `BIGINT` integer minor units (e.g., INR paise where ₹1,999.00 = `199900`) alongside explicit ISO-4217 `currency` code (`INR` default).
- **Migrations:** Immutable Alembic revisions under `backend/alembic/versions/` (`0001_initial_baseline` → `0002_full_48_table_schema`).
- **Artifacts:**
  - `database/schema.sql` — Deterministic PostgreSQL 17 DDL exported directly from SQLAlchemy 2.0 ORM metadata (`backend/scripts/export_schema.py`).
  - `database/seed.sql` — Idempotent `INSERT ... ON CONFLICT DO NOTHING` seed script (roles, permissions, role mappings, departments, Men categories & subcategories, sizes `XS–XXL`, monochrome/neutral colors, site settings, homepage sections).

## Table Inventory (48 Tables)

| Domain | Count | Tables |
| --- | --- | --- |
| Users, Auth & RBAC | 9 | `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `user_sessions`, `email_verification_tokens`, `password_reset_tokens`, `addresses` |
| Uploaded Media | 1 | `media_assets` |
| Catalog & Stock Snapshot | 12 | `departments`, `categories`, `collections`, `sizes`, `colors`, `products`, `product_images`, `product_variants`, `product_collections`, `tags`, `product_tags`, `inventory` |
| Inventory Audit Ledger | 1 | `inventory_movements` |
| Carts & Wishlists | 4 | `carts`, `cart_items`, `wishlists`, `wishlist_items` |
| Coupons | 2 | `coupons`, `coupon_usages` |
| Orders, Payments, Shipments & Returns | 9 | `orders`, `order_items`, `order_status_history`, `payments`, `payment_events`, `shipments`, `shipment_items`, `shipment_tracking_events`, `returns` |
| Return Items, Refunds & Reviews | 4 | `return_items`, `refunds`, `reviews`, `review_images` |
| Content, Notifications, Support, Settings & Audit | 6 | `banners`, `homepage_sections`, `notifications`, `contact_messages`, `site_settings`, `admin_activity_logs` |

## Relationship & Integrity Audit Fixes Applied

1. **Zero circular FK dependencies:** Verified via SQLAlchemy `Base.metadata.sorted_tables`. `orders` references `coupons` while `coupon_usages` references `orders` and `coupons` (linear DAG). `refunds` references `orders`, `payments`, and `returns` cleanly without cycles.
2. **Self-referential loop prevention:** `categories.parent_id` and `user_sessions.replaced_by_session_id` both use `ON DELETE SET NULL` and explicit `CHECK (... IS DISTINCT FROM id)`.
3. **PostgreSQL NULL uniqueness trap on wishlists:** Standard `UNIQUE (wishlist_id, product_id, variant_id)` treats `NULL != NULL`. Added partial unique index `uq_wishlist_items_null_variant` on `(wishlist_id, product_id) WHERE variant_id IS NULL`.
4. **Case-insensitive uniqueness:** Enforced via lowercase/uppercase `CHECK` constraints plus functional unique indexes (`ix_users_email_lower` on `lower(email)` and `ix_coupons_code_upper` on `upper(code)`). Fixed SQLAlchemy expression syntax (`text(...)` instead of string literal `func.lower("email")`).
5. **Historical order integrity:** `order_items.product_id` and `order_items.variant_id` use `ON DELETE SET NULL` alongside immutable name/SKU/color/size/price/image snapshots.
6. **Inventory safety:** Separated current stock (`inventory`, 1:1 with `product_variants`) from immutable ledger (`inventory_movements`), enforcing `quantity_reserved <= quantity_on_hand` and non-negative bounds at DB level.
7. **PostgreSQL 63-byte identifier limit:** Removed redundant table-name doubling in `ck_%(constraint_name)s` so every table, constraint, and index identifier stays strictly under 63 bytes (verified in `backend/tests/test_schema.py`).
8. **Date window & enum checks:** Added `ends_at > starts_at` checks for `collections`, `coupons`, and `banners`, hex regex validation (`^#[0-9A-Fa-f]{6}$`) for `colors.hex_code`, rating `1..5` check on `reviews`, and owner-presence checks on `carts` and `orders`.
