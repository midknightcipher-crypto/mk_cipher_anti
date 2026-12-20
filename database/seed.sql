-- =============================================================================
-- MIDKNIGHT CIPHER — Idempotent Initial Seed Data (PostgreSQL 17)
-- Safe to run multiple times without creating duplicate records.
-- No fake products, fake orders, or real user passwords are seeded here.
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- 1. Default Roles
-- -----------------------------------------------------------------------------
INSERT INTO roles (id, name, slug, description, is_system)
VALUES
    (gen_random_uuid(), 'Super Admin', 'super_admin', 'Full unrestricted platform access.', true),
    (gen_random_uuid(), 'Admin', 'admin', 'Store management across catalog, orders, fulfillment, and content.', true),
    (gen_random_uuid(), 'Product Manager', 'product_manager', 'Manage products, categories, collections, media, and storefront content.', true),
    (gen_random_uuid(), 'Inventory Manager', 'inventory_manager', 'View catalog and manage stock adjustments and movement logs.', true),
    (gen_random_uuid(), 'Order Manager', 'order_manager', 'Manage orders, shipments, returns, payments, and refunds.', true),
    (gen_random_uuid(), 'Customer Support', 'customer_support', 'Handle support messages, reviews, customers, and order inquiries.', true),
    (gen_random_uuid(), 'Staff', 'staff', 'Operational access to orders, shipments, inventory, and customer support.', true),
    (gen_random_uuid(), 'Customer', 'customer', 'Default storefront customer role.', true)
ON CONFLICT (slug) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 2. Permissions
-- -----------------------------------------------------------------------------
INSERT INTO permissions (id, code, name, module, description)
VALUES
    (gen_random_uuid(), 'catalog.read', 'View Catalog', 'catalog', 'View products, categories, variants, and collections.'),
    (gen_random_uuid(), 'catalog.write', 'Manage Catalog', 'catalog', 'Create, update, and archive products, categories, and collections.'),
    (gen_random_uuid(), 'media.write', 'Manage Media', 'media', 'Upload and delete Cloudinary media assets.'),
    (gen_random_uuid(), 'inventory.read', 'View Inventory', 'inventory', 'View stock levels and inventory movement logs.'),
    (gen_random_uuid(), 'inventory.write', 'Adjust Inventory', 'inventory', 'Adjust stock quantities with movement reasons.'),
    (gen_random_uuid(), 'orders.read', 'View Orders', 'orders', 'View customer orders and status history.'),
    (gen_random_uuid(), 'orders.write', 'Manage Orders', 'orders', 'Update order statuses and internal notes.'),
    (gen_random_uuid(), 'payments.read', 'View Payments', 'payments', 'Inspect payment records and webhook events.'),
    (gen_random_uuid(), 'refunds.write', 'Issue Refunds', 'payments', 'Initiate and manage order refunds.'),
    (gen_random_uuid(), 'shipments.read', 'View Shipments', 'shipments', 'View Shiprocket shipments and tracking events.'),
    (gen_random_uuid(), 'shipments.write', 'Manage Shipments', 'shipments', 'Create shipments, assign AWBs, and retrieve labels.'),
    (gen_random_uuid(), 'returns.write', 'Manage Returns', 'returns', 'Approve, reject, or resolve customer return requests.'),
    (gen_random_uuid(), 'customers.read', 'View Customers', 'customers', 'View customer profiles and order history.'),
    (gen_random_uuid(), 'coupons.write', 'Manage Coupons', 'coupons', 'Create, update, and toggle discount coupons.'),
    (gen_random_uuid(), 'reviews.moderate', 'Moderate Reviews', 'reviews', 'Approve or reject product reviews.'),
    (gen_random_uuid(), 'content.write', 'Manage Storefront Content', 'content', 'Manage banners and homepage sections.'),
    (gen_random_uuid(), 'support.write', 'Manage Support Messages', 'support', 'Respond to and resolve contact messages.'),
    (gen_random_uuid(), 'settings.write', 'Manage Site Settings', 'settings', 'Update global storefront configuration.'),
    (gen_random_uuid(), 'audit.read', 'View Audit Logs', 'audit', 'Inspect admin activity logs.'),
    (gen_random_uuid(), 'roles.manage', 'Manage Roles & Permissions', 'auth', 'Assign roles and manage access control.')
ON CONFLICT (code) DO NOTHING;

-- Map all permissions to super_admin
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
CROSS JOIN permissions p
WHERE r.slug = 'super_admin'
ON CONFLICT (role_id, permission_id) DO NOTHING;

-- Map operational & management permissions to admin (excluding roles.manage)
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
CROSS JOIN permissions p
WHERE r.slug = 'admin'
  AND p.code <> 'roles.manage'
ON CONFLICT (role_id, permission_id) DO NOTHING;

-- Map fulfillment & support permissions to staff
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM roles r
CROSS JOIN permissions p
WHERE r.slug = 'staff'
  AND p.code IN (
      'catalog.read',
      'inventory.read',
      'inventory.write',
      'orders.read',
      'orders.write',
      'shipments.read',
      'shipments.write',
      'returns.write',
      'customers.read',
      'reviews.moderate',
      'support.write'
  )
ON CONFLICT (role_id, permission_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 3. Departments (Men active now; future expansion ready)
-- -----------------------------------------------------------------------------
INSERT INTO departments (id, name, slug, description, sort_order, is_active)
VALUES
    (gen_random_uuid(), 'Men', 'men', 'Modern minimalist menswear.', 1, true),
    (gen_random_uuid(), 'Women', 'women', 'Future women''s apparel collection.', 2, false),
    (gen_random_uuid(), 'Unisex', 'unisex', 'Future gender-neutral essentials.', 3, false),
    (gen_random_uuid(), 'Accessories', 'accessories', 'Future accessories line.', 4, false)
ON CONFLICT (slug) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 4. Initial Categories & Subcategories (Men)
-- -----------------------------------------------------------------------------
INSERT INTO categories (id, department_id, parent_id, name, slug, description, sort_order, is_active)
SELECT
    gen_random_uuid(),
    d.id,
    NULL,
    v.name,
    v.slug,
    v.description,
    v.sort_order,
    true
FROM departments d
CROSS JOIN (
    VALUES
        ('T-Shirts', 't-shirts', 'Refined heavyweight and everyday essential T-shirts.', 1),
        ('Shirts', 'shirts', 'Contemporary tailored and relaxed woven shirts.', 2),
        ('Jeans', 'jeans', 'Modern architectural denim silhouettes.', 3)
) AS v(name, slug, description, sort_order)
WHERE d.slug = 'men'
ON CONFLICT (slug) DO NOTHING;

-- Subcategories for T-Shirts
INSERT INTO categories (id, department_id, parent_id, name, slug, description, sort_order, is_active)
SELECT
    gen_random_uuid(),
    p.department_id,
    p.id,
    v.name,
    v.slug,
    v.description,
    v.sort_order,
    true
FROM categories p
CROSS JOIN (
    VALUES
        ('Oversized T-Shirts', 'oversized-t-shirts', 'Dropped-shoulder boxy silhouettes.', 1),
        ('Essential Crew Necks', 'essential-crew-necks', 'Minimalist everyday crew neck tees.', 2),
        ('Graphic T-Shirts', 'graphic-t-shirts', 'Restrained monochrome graphic editions.', 3)
) AS v(name, slug, description, sort_order)
WHERE p.slug = 't-shirts'
ON CONFLICT (slug) DO NOTHING;

-- Subcategories for Shirts
INSERT INTO categories (id, department_id, parent_id, name, slug, description, sort_order, is_active)
SELECT
    gen_random_uuid(),
    p.department_id,
    p.id,
    v.name,
    v.slug,
    v.description,
    v.sort_order,
    true
FROM categories p
CROSS JOIN (
    VALUES
        ('Oxford Shirts', 'oxford-shirts', 'Structured cotton oxford shirts.', 1),
        ('Linen Shirts', 'linen-shirts', 'Breathable neutral linen shirts.', 2),
        ('Formal Shirts', 'formal-shirts', 'Crisp minimalist dress shirts.', 3)
) AS v(name, slug, description, sort_order)
WHERE p.slug = 'shirts'
ON CONFLICT (slug) DO NOTHING;

-- Subcategories for Jeans
INSERT INTO categories (id, department_id, parent_id, name, slug, description, sort_order, is_active)
SELECT
    gen_random_uuid(),
    p.department_id,
    p.id,
    v.name,
    v.slug,
    v.description,
    v.sort_order,
    true
FROM categories p
CROSS JOIN (
    VALUES
        ('Slim Fit Jeans', 'slim-fit-jeans', 'Tapered clean-line denim.', 1),
        ('Straight Fit Jeans', 'straight-fit-jeans', 'Classic straight-leg denim.', 2),
        ('Relaxed Fit Jeans', 'relaxed-fit-jeans', 'Roomy contemporary wide-straight denim.', 3)
) AS v(name, slug, description, sort_order)
WHERE p.slug = 'jeans'
ON CONFLICT (slug) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 5. Sizes (XS, S, M, L, XL, XXL)
-- -----------------------------------------------------------------------------
INSERT INTO sizes (id, code, name, size_group, sort_order, is_active)
VALUES
    (gen_random_uuid(), 'XS', 'Extra Small', 'alpha', 1, true),
    (gen_random_uuid(), 'S', 'Small', 'alpha', 2, true),
    (gen_random_uuid(), 'M', 'Medium', 'alpha', 3, true),
    (gen_random_uuid(), 'L', 'Large', 'alpha', 4, true),
    (gen_random_uuid(), 'XL', 'Extra Large', 'alpha', 5, true),
    (gen_random_uuid(), 'XXL', 'Double Extra Large', 'alpha', 6, true)
ON CONFLICT (code) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 6. Initial Monochrome & Neutral Colors
-- -----------------------------------------------------------------------------
INSERT INTO colors (id, name, slug, hex_code, sort_order, is_active)
VALUES
    (gen_random_uuid(), 'Obsidian Black', 'obsidian-black', '#0A0A0A', 1, true),
    (gen_random_uuid(), 'Charcoal', 'charcoal', '#2A2A2A', 2, true),
    (gen_random_uuid(), 'Graphite', 'graphite', '#4A4A4A', 3, true),
    (gen_random_uuid(), 'Slate Grey', 'slate-grey', '#6E6E6E', 4, true),
    (gen_random_uuid(), 'Stone', 'stone', '#A8A6A1', 5, true),
    (gen_random_uuid(), 'Off-White', 'off-white', '#F2F1EE', 6, true),
    (gen_random_uuid(), 'Pure White', 'pure-white', '#FFFFFF', 7, true),
    (gen_random_uuid(), 'Raw Indigo', 'raw-indigo', '#1C2434', 8, true),
    (gen_random_uuid(), 'Washed Indigo', 'washed-indigo', '#4B5B73', 9, true),
    (gen_random_uuid(), 'Sand', 'sand', '#C9BFA9', 10, true),
    (gen_random_uuid(), 'Olive Noir', 'olive-noir', '#3B3D32', 11, true)
ON CONFLICT (slug) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 7. Default Site Settings
-- -----------------------------------------------------------------------------
INSERT INTO site_settings (id, setting_key, value_json, group_name, description, is_public)
VALUES
    (gen_random_uuid(), 'brand.identity', '{"name": "MIDKNIGHT CIPHER", "tagline": "Modern menswear engineered in monochrome."}'::jsonb, 'brand', 'Core brand display strings.', true),
    (gen_random_uuid(), 'commerce.currency', '{"code": "INR", "symbol": "₹", "minor_unit_exponent": 2}'::jsonb, 'commerce', 'Primary storefront currency settings.', true),
    (gen_random_uuid(), 'shipping.defaults', '{"free_shipping_threshold_minor": 299900, "standard_fee_minor": 14900, "currency": "INR"}'::jsonb, 'shipping', 'Default shipping fee rules prior to courier override.', true),
    (gen_random_uuid(), 'seo.defaults', '{"title": "MIDKNIGHT CIPHER — Modern Men''s Fashion", "description": "Minimalist, sophisticated men''s T-shirts, shirts, and jeans."}'::jsonb, 'seo', 'Default SEO metadata.', true),
    (gen_random_uuid(), 'support.contact', '{"email": "support@midknightcipher.com", "hours": "Mon-Sat, 10:00-18:00 IST"}'::jsonb, 'support', 'Public customer support details.', true)
ON CONFLICT (setting_key) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 8. Default Homepage Section Definitions
-- -----------------------------------------------------------------------------
INSERT INTO homepage_sections (id, section_key, title, subtitle, section_type, config_json, sort_order, is_active)
VALUES
    (gen_random_uuid(), 'hero', 'Minimalist Menswear', 'Engineered in monochrome.', 'hero_banner', '{}'::jsonb, 1, true),
    (gen_random_uuid(), 'new-arrivals', 'New Arrivals', 'Latest additions to the collection.', 'new_arrivals', '{"limit": 8}'::jsonb, 2, true),
    (gen_random_uuid(), 'core-categories', 'Shop by Category', 'T-Shirts, Shirts, and Jeans.', 'category_grid', '{"slugs": ["t-shirts", "shirts", "jeans"]}'::jsonb, 3, true),
    (gen_random_uuid(), 'featured-collection', 'Featured Edit', 'Curated seasonal silhouettes.', 'featured_collection', '{}'::jsonb, 4, true),
    (gen_random_uuid(), 'editorial', 'Form & Fabric', 'Restrained geometry for everyday longevity.', 'editorial_split', '{}'::jsonb, 5, true),
    (gen_random_uuid(), 'newsletter', 'Private Releases', 'Early access to limited drops.', 'newsletter', '{}'::jsonb, 6, true)
ON CONFLICT (section_key) DO NOTHING;

COMMIT;
