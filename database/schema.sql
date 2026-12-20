-- =============================================================================
-- MIDKNIGHT CIPHER — PostgreSQL 17 Schema (48 Tables)
-- Generated deterministically from SQLAlchemy 2.0 ORM metadata.
-- Source of truth for migrations: backend/alembic/versions/
-- =============================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Table: colors
CREATE TABLE colors (
	name VARCHAR(60) NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	hex_code VARCHAR(7) NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_colors PRIMARY KEY (id), 
	CONSTRAINT ck_colors_hex_valid CHECK (hex_code ~ '^#[0-9A-Fa-f]{6}$'), 
	CONSTRAINT uq_colors_name UNIQUE (name)
);
CREATE UNIQUE INDEX ix_colors_slug ON colors (slug);

-- Table: coupons
CREATE TABLE coupons (
	code VARCHAR(50) NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	description TEXT, 
	discount_type VARCHAR(20) NOT NULL, 
	discount_value BIGINT NOT NULL, 
	min_order_amount_minor BIGINT DEFAULT '0' NOT NULL, 
	max_discount_amount_minor BIGINT, 
	usage_limit_total INTEGER, 
	usage_limit_per_user INTEGER, 
	used_count INTEGER DEFAULT '0' NOT NULL, 
	starts_at TIMESTAMP WITH TIME ZONE, 
	ends_at TIMESTAMP WITH TIME ZONE, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_coupons PRIMARY KEY (id), 
	CONSTRAINT ck_coupons_code_uppercase CHECK (code = upper(code)), 
	CONSTRAINT ck_coupons_discount_type_valid CHECK (discount_type IN ('percentage', 'fixed_amount', 'free_shipping')), 
	CONSTRAINT ck_coupons_discount_value_non_negative CHECK (discount_value >= 0), 
	CONSTRAINT ck_coupons_percentage_bps_max CHECK (discount_type != 'percentage' OR discount_value <= 10000), 
	CONSTRAINT ck_coupons_min_order_non_negative CHECK (min_order_amount_minor >= 0), 
	CONSTRAINT ck_coupons_max_discount_non_negative CHECK (max_discount_amount_minor IS NULL OR max_discount_amount_minor >= 0), 
	CONSTRAINT ck_coupons_usage_limit_total_positive CHECK (usage_limit_total IS NULL OR usage_limit_total > 0), 
	CONSTRAINT ck_coupons_usage_limit_user_positive CHECK (usage_limit_per_user IS NULL OR usage_limit_per_user > 0), 
	CONSTRAINT ck_coupons_used_count_non_negative CHECK (used_count >= 0), 
	CONSTRAINT ck_coupons_valid_date_window CHECK (ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at), 
	CONSTRAINT uq_coupons_code UNIQUE (code)
);
CREATE INDEX ix_coupons_active_dates ON coupons (is_active, starts_at, ends_at);
CREATE UNIQUE INDEX ix_coupons_code_upper ON coupons (upper(code));

-- Table: departments
CREATE TABLE departments (
	name VARCHAR(100) NOT NULL, 
	slug VARCHAR(100) NOT NULL, 
	description TEXT, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_departments PRIMARY KEY (id), 
	CONSTRAINT uq_departments_name UNIQUE (name)
);
CREATE UNIQUE INDEX ix_departments_slug ON departments (slug);

-- Table: newsletter_subscribers
CREATE TABLE newsletter_subscribers (
	email VARCHAR(255) NOT NULL, 
	source VARCHAR(60) DEFAULT 'homepage' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	subscribed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	unsubscribed_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_newsletter_subscribers PRIMARY KEY (id), 
	CONSTRAINT ck_email_lowercase CHECK (email = lower(email)), 
	CONSTRAINT uq_newsletter_subscribers_email UNIQUE (email)
);
CREATE INDEX ix_newsletter_subscribers_active ON newsletter_subscribers (is_active);
CREATE UNIQUE INDEX ix_newsletter_subscribers_email_lower ON newsletter_subscribers (email);

-- Table: permissions
CREATE TABLE permissions (
	code VARCHAR(120) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	module VARCHAR(60) NOT NULL, 
	description TEXT, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_permissions PRIMARY KEY (id), 
	CONSTRAINT uq_permissions_code UNIQUE (code)
);
CREATE INDEX ix_permissions_module ON permissions (module);

-- Table: roles
CREATE TABLE roles (
	name VARCHAR(80) NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	description TEXT, 
	is_system BOOLEAN DEFAULT 'false' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_roles PRIMARY KEY (id), 
	CONSTRAINT uq_roles_name UNIQUE (name)
);
CREATE UNIQUE INDEX ix_roles_slug ON roles (slug);

-- Table: sizes
CREATE TABLE sizes (
	code VARCHAR(20) NOT NULL, 
	name VARCHAR(60) NOT NULL, 
	size_group VARCHAR(20) DEFAULT 'alpha' NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_sizes PRIMARY KEY (id), 
	CONSTRAINT ck_sizes_group_valid CHECK (size_group IN ('alpha', 'numeric', 'one_size'))
);
CREATE UNIQUE INDEX ix_sizes_code ON sizes (code);

-- Table: tags
CREATE TABLE tags (
	name VARCHAR(60) NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_tags PRIMARY KEY (id), 
	CONSTRAINT uq_tags_name UNIQUE (name)
);
CREATE UNIQUE INDEX ix_tags_slug ON tags (slug);

-- Table: users
CREATE TABLE users (
	email VARCHAR(255) NOT NULL, 
	phone VARCHAR(32), 
	password_hash VARCHAR(255) NOT NULL, 
	first_name VARCHAR(100) NOT NULL, 
	last_name VARCHAR(100) DEFAULT '' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	is_email_verified BOOLEAN DEFAULT 'false' NOT NULL, 
	email_verified_at TIMESTAMP WITH TIME ZONE, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_users PRIMARY KEY (id), 
	CONSTRAINT ck_users_email_lowercase CHECK (email = lower(email)), 
	CONSTRAINT uq_users_email UNIQUE (email)
);
CREATE UNIQUE INDEX ix_users_email_lower ON users (lower(email));
CREATE INDEX ix_users_is_active ON users (is_active);
CREATE INDEX ix_users_phone ON users (phone);

-- Table: addresses
CREATE TABLE addresses (
	user_id UUID NOT NULL, 
	label VARCHAR(60), 
	recipient_name VARCHAR(150) NOT NULL, 
	phone VARCHAR(32) NOT NULL, 
	line1 VARCHAR(255) NOT NULL, 
	line2 VARCHAR(255), 
	landmark VARCHAR(150), 
	city VARCHAR(100) NOT NULL, 
	state VARCHAR(100) NOT NULL, 
	postal_code VARCHAR(20) NOT NULL, 
	country_code VARCHAR(2) DEFAULT 'IN' NOT NULL, 
	address_type VARCHAR(20) DEFAULT 'shipping' NOT NULL, 
	is_default_shipping BOOLEAN DEFAULT 'false' NOT NULL, 
	is_default_billing BOOLEAN DEFAULT 'false' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_addresses PRIMARY KEY (id), 
	CONSTRAINT ck_addresses_type_valid CHECK (address_type IN ('shipping', 'billing', 'both')), 
	CONSTRAINT fk_addresses_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_addresses_postal_code ON addresses (postal_code);
CREATE INDEX ix_addresses_user_id ON addresses (user_id);

-- Table: admin_activity_logs
CREATE TABLE admin_activity_logs (
	actor_user_id UUID, 
	action VARCHAR(120) NOT NULL, 
	entity_type VARCHAR(80) NOT NULL, 
	entity_id UUID, 
	changes_json JSONB DEFAULT '{}' NOT NULL, 
	ip_address VARCHAR(64), 
	user_agent VARCHAR(500), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_admin_activity_logs PRIMARY KEY (id), 
	CONSTRAINT fk_admin_activity_logs_actor_user_id_users FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_admin_activity_logs_actor_created ON admin_activity_logs (actor_user_id, created_at);
CREATE INDEX ix_admin_activity_logs_entity ON admin_activity_logs (entity_type, entity_id);

-- Table: carts
CREATE TABLE carts (
	user_id UUID, 
	guest_token VARCHAR(128), 
	currency VARCHAR(3) DEFAULT 'INR' NOT NULL, 
	status VARCHAR(20) DEFAULT 'active' NOT NULL, 
	applied_coupon_id UUID, 
	expires_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_carts PRIMARY KEY (id), 
	CONSTRAINT ck_carts_owner_present CHECK (user_id IS NOT NULL OR guest_token IS NOT NULL), 
	CONSTRAINT ck_carts_status_valid CHECK (status IN ('active', 'converted', 'abandoned')), 
	CONSTRAINT fk_carts_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT uq_carts_guest_token UNIQUE (guest_token), 
	CONSTRAINT fk_carts_applied_coupon_id_coupons FOREIGN KEY(applied_coupon_id) REFERENCES coupons (id) ON DELETE SET NULL
);
CREATE INDEX ix_carts_expires_at ON carts (expires_at);
CREATE INDEX ix_carts_user_status ON carts (user_id, status);

-- Table: contact_messages
CREATE TABLE contact_messages (
	name VARCHAR(150) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	phone VARCHAR(32), 
	subject VARCHAR(200) NOT NULL, 
	message TEXT NOT NULL, 
	status VARCHAR(20) DEFAULT 'new' NOT NULL, 
	assigned_to UUID, 
	admin_notes TEXT, 
	resolved_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_contact_messages PRIMARY KEY (id), 
	CONSTRAINT ck_contact_messages_status_valid CHECK (status IN ('new', 'in_progress', 'resolved', 'spam')), 
	CONSTRAINT fk_contact_messages_assigned_to_users FOREIGN KEY(assigned_to) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_contact_messages_email ON contact_messages (email);
CREATE INDEX ix_contact_messages_status_created ON contact_messages (status, created_at);

-- Table: email_verification_tokens
CREATE TABLE email_verification_tokens (
	user_id UUID NOT NULL, 
	token_hash VARCHAR(255) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	used_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_email_verification_tokens PRIMARY KEY (id), 
	CONSTRAINT fk_email_verification_tokens_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT uq_email_verification_tokens_token_hash UNIQUE (token_hash)
);
CREATE INDEX ix_email_verification_tokens_expires_at ON email_verification_tokens (expires_at);
CREATE INDEX ix_email_verification_tokens_user_id ON email_verification_tokens (user_id);

-- Table: media_assets
CREATE TABLE media_assets (
	public_id VARCHAR(255) NOT NULL, 
	url TEXT NOT NULL, 
	secure_url TEXT NOT NULL, 
	resource_type VARCHAR(30) DEFAULT 'image' NOT NULL, 
	file_format VARCHAR(20), 
	mime_type VARCHAR(100), 
	width INTEGER, 
	height INTEGER, 
	bytes_size BIGINT, 
	folder VARCHAR(255), 
	alt_text VARCHAR(255), 
	uploaded_by UUID, 
	metadata_json JSONB DEFAULT '{}' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_media_assets PRIMARY KEY (id), 
	CONSTRAINT uq_media_assets_public_id UNIQUE (public_id), 
	CONSTRAINT fk_media_assets_uploaded_by_users FOREIGN KEY(uploaded_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_media_assets_folder ON media_assets (folder);
CREATE INDEX ix_media_assets_uploaded_by ON media_assets (uploaded_by);

-- Table: notifications
CREATE TABLE notifications (
	user_id UUID NOT NULL, 
	channel VARCHAR(20) DEFAULT 'in_app' NOT NULL, 
	notification_type VARCHAR(60) NOT NULL, 
	title VARCHAR(180) NOT NULL, 
	message TEXT NOT NULL, 
	action_url TEXT, 
	is_read BOOLEAN DEFAULT 'false' NOT NULL, 
	read_at TIMESTAMP WITH TIME ZONE, 
	metadata_json JSONB DEFAULT '{}' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_notifications PRIMARY KEY (id), 
	CONSTRAINT ck_notifications_channel_valid CHECK (channel IN ('in_app', 'email', 'sms')), 
	CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_notifications_user_read_created ON notifications (user_id, is_read, created_at);

-- Table: orders
CREATE TABLE orders (
	order_number VARCHAR(32) NOT NULL, 
	user_id UUID, 
	guest_email VARCHAR(255), 
	currency VARCHAR(3) DEFAULT 'INR' NOT NULL, 
	status VARCHAR(30) DEFAULT 'pending_payment' NOT NULL, 
	payment_status VARCHAR(30) DEFAULT 'pending' NOT NULL, 
	fulfillment_status VARCHAR(30) DEFAULT 'unfulfilled' NOT NULL, 
	subtotal_minor BIGINT NOT NULL, 
	discount_minor BIGINT DEFAULT '0' NOT NULL, 
	shipping_minor BIGINT DEFAULT '0' NOT NULL, 
	tax_minor BIGINT DEFAULT '0' NOT NULL, 
	total_minor BIGINT NOT NULL, 
	coupon_id UUID, 
	coupon_code_snapshot VARCHAR(50), 
	shipping_address_snapshot JSONB NOT NULL, 
	billing_address_snapshot JSONB NOT NULL, 
	customer_notes TEXT, 
	internal_notes TEXT, 
	placed_at TIMESTAMP WITH TIME ZONE, 
	paid_at TIMESTAMP WITH TIME ZONE, 
	cancelled_at TIMESTAMP WITH TIME ZONE, 
	idempotency_key VARCHAR(120), 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_orders PRIMARY KEY (id), 
	CONSTRAINT ck_orders_status_valid CHECK (status IN ('pending_payment', 'confirmed', 'processing', 'shipped', 'delivered', 'cancelled', 'refunded', 'partially_refunded')), 
	CONSTRAINT ck_orders_payment_status_valid CHECK (payment_status IN ('pending', 'authorized', 'paid', 'failed', 'refunded', 'partially_refunded')), 
	CONSTRAINT ck_orders_fulfillment_status_valid CHECK (fulfillment_status IN ('unfulfilled', 'processing', 'shipped', 'delivered', 'returned', 'cancelled')), 
	CONSTRAINT ck_orders_subtotal_non_negative CHECK (subtotal_minor >= 0), 
	CONSTRAINT ck_orders_discount_non_negative CHECK (discount_minor >= 0), 
	CONSTRAINT ck_orders_shipping_non_negative CHECK (shipping_minor >= 0), 
	CONSTRAINT ck_orders_tax_non_negative CHECK (tax_minor >= 0), 
	CONSTRAINT ck_orders_total_non_negative CHECK (total_minor >= 0), 
	CONSTRAINT ck_orders_buyer_present CHECK (user_id IS NOT NULL OR guest_email IS NOT NULL), 
	CONSTRAINT fk_orders_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT fk_orders_coupon_id_coupons FOREIGN KEY(coupon_id) REFERENCES coupons (id) ON DELETE SET NULL, 
	CONSTRAINT uq_orders_idempotency_key UNIQUE (idempotency_key)
);
CREATE UNIQUE INDEX ix_orders_order_number ON orders (order_number);
CREATE INDEX ix_orders_payment_status ON orders (payment_status);
CREATE INDEX ix_orders_status_created ON orders (status, created_at);
CREATE INDEX ix_orders_user_created ON orders (user_id, created_at);

-- Table: password_reset_tokens
CREATE TABLE password_reset_tokens (
	user_id UUID NOT NULL, 
	token_hash VARCHAR(255) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	used_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_password_reset_tokens PRIMARY KEY (id), 
	CONSTRAINT fk_password_reset_tokens_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT uq_password_reset_tokens_token_hash UNIQUE (token_hash)
);
CREATE INDEX ix_password_reset_tokens_expires_at ON password_reset_tokens (expires_at);
CREATE INDEX ix_password_reset_tokens_user_id ON password_reset_tokens (user_id);

-- Table: recent_searches
CREATE TABLE recent_searches (
	user_id UUID, 
	visitor_token VARCHAR(128), 
	query VARCHAR(120) NOT NULL, 
	normalized_query VARCHAR(120) NOT NULL, 
	searched_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_recent_searches PRIMARY KEY (id), 
	CONSTRAINT ck_owner_present CHECK (user_id IS NOT NULL OR visitor_token IS NOT NULL), 
	CONSTRAINT fk_recent_searches_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_recent_searches_user_searched_at ON recent_searches (user_id, searched_at);
CREATE INDEX ix_recent_searches_visitor_searched_at ON recent_searches (visitor_token, searched_at);
CREATE UNIQUE INDEX uq_recent_searches_user_query ON recent_searches (user_id, normalized_query) WHERE user_id IS NOT NULL;
CREATE UNIQUE INDEX uq_recent_searches_visitor_query ON recent_searches (visitor_token, normalized_query) WHERE visitor_token IS NOT NULL;

-- Table: role_permissions
CREATE TABLE role_permissions (
	role_id UUID NOT NULL, 
	permission_id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_role_permissions PRIMARY KEY (role_id, permission_id), 
	CONSTRAINT fk_role_permissions_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
	CONSTRAINT fk_role_permissions_permission_id_permissions FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE
);
CREATE INDEX ix_role_permissions_permission_id ON role_permissions (permission_id);

-- Table: site_settings
CREATE TABLE site_settings (
	setting_key VARCHAR(100) NOT NULL, 
	value_json JSONB DEFAULT '{}' NOT NULL, 
	group_name VARCHAR(60) DEFAULT 'general' NOT NULL, 
	description TEXT, 
	is_public BOOLEAN DEFAULT 'false' NOT NULL, 
	updated_by UUID, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_site_settings PRIMARY KEY (id), 
	CONSTRAINT uq_site_settings_setting_key UNIQUE (setting_key), 
	CONSTRAINT fk_site_settings_updated_by_users FOREIGN KEY(updated_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_site_settings_group_public ON site_settings (group_name, is_public);

-- Table: user_roles
CREATE TABLE user_roles (
	user_id UUID NOT NULL, 
	role_id UUID NOT NULL, 
	assigned_by UUID, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role_id), 
	CONSTRAINT fk_user_roles_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_user_roles_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
	CONSTRAINT fk_user_roles_assigned_by_users FOREIGN KEY(assigned_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_user_roles_role_id ON user_roles (role_id);

-- Table: user_sessions
CREATE TABLE user_sessions (
	user_id UUID NOT NULL, 
	refresh_token_hash VARCHAR(255) NOT NULL, 
	user_agent VARCHAR(500), 
	ip_address VARCHAR(64), 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	replaced_by_session_id UUID, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_user_sessions PRIMARY KEY (id), 
	CONSTRAINT ck_user_sessions_no_self_replace CHECK (replaced_by_session_id IS DISTINCT FROM id), 
	CONSTRAINT fk_user_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT uq_user_sessions_refresh_token_hash UNIQUE (refresh_token_hash), 
	CONSTRAINT fk_user_sessions_replaced_by_session_id_user_sessions FOREIGN KEY(replaced_by_session_id) REFERENCES user_sessions (id) ON DELETE SET NULL
);
CREATE INDEX ix_user_sessions_expires_at ON user_sessions (expires_at);
CREATE INDEX ix_user_sessions_user_id ON user_sessions (user_id);

-- Table: wishlists
CREATE TABLE wishlists (
	user_id UUID NOT NULL, 
	name VARCHAR(100) DEFAULT 'Saved Items' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_wishlists PRIMARY KEY (id), 
	CONSTRAINT uq_wishlists_user_id UNIQUE (user_id), 
	CONSTRAINT fk_wishlists_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- Table: banners
CREATE TABLE banners (
	title VARCHAR(160) NOT NULL, 
	subtitle VARCHAR(320), 
	cta_label VARCHAR(80), 
	cta_url TEXT, 
	desktop_media_id UUID, 
	mobile_media_id UUID, 
	placement VARCHAR(30) DEFAULT 'hero' NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	starts_at TIMESTAMP WITH TIME ZONE, 
	ends_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_banners PRIMARY KEY (id), 
	CONSTRAINT ck_banners_placement_valid CHECK (placement IN ('hero', 'mid_page', 'collection', 'announcement')), 
	CONSTRAINT ck_banners_valid_date_window CHECK (ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at), 
	CONSTRAINT fk_banners_desktop_media_id_media_assets FOREIGN KEY(desktop_media_id) REFERENCES media_assets (id) ON DELETE SET NULL, 
	CONSTRAINT fk_banners_mobile_media_id_media_assets FOREIGN KEY(mobile_media_id) REFERENCES media_assets (id) ON DELETE SET NULL
);
CREATE INDEX ix_banners_placement_active_sort ON banners (placement, is_active, sort_order);

-- Table: categories
CREATE TABLE categories (
	department_id UUID, 
	parent_id UUID, 
	name VARCHAR(120) NOT NULL, 
	slug VARCHAR(140) NOT NULL, 
	description TEXT, 
	image_asset_id UUID, 
	seo_title VARCHAR(160), 
	seo_description VARCHAR(320), 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_categories PRIMARY KEY (id), 
	CONSTRAINT ck_categories_no_self_parent CHECK (parent_id IS DISTINCT FROM id), 
	CONSTRAINT fk_categories_department_id_departments FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
	CONSTRAINT fk_categories_parent_id_categories FOREIGN KEY(parent_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT fk_categories_image_asset_id_media_assets FOREIGN KEY(image_asset_id) REFERENCES media_assets (id) ON DELETE SET NULL
);
CREATE INDEX ix_categories_department_id ON categories (department_id);
CREATE INDEX ix_categories_is_active_sort ON categories (is_active, sort_order);
CREATE INDEX ix_categories_parent_id ON categories (parent_id);
CREATE UNIQUE INDEX ix_categories_slug ON categories (slug);

-- Table: collections
CREATE TABLE collections (
	department_id UUID, 
	banner_asset_id UUID, 
	name VARCHAR(120) NOT NULL, 
	slug VARCHAR(140) NOT NULL, 
	description TEXT, 
	is_featured BOOLEAN DEFAULT 'false' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	starts_at TIMESTAMP WITH TIME ZONE, 
	ends_at TIMESTAMP WITH TIME ZONE, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	seo_title VARCHAR(160), 
	seo_description VARCHAR(320), 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_collections PRIMARY KEY (id), 
	CONSTRAINT ck_collections_valid_date_window CHECK (ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at), 
	CONSTRAINT fk_collections_department_id_departments FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
	CONSTRAINT fk_collections_banner_asset_id_media_assets FOREIGN KEY(banner_asset_id) REFERENCES media_assets (id) ON DELETE SET NULL
);
CREATE INDEX ix_collections_active_featured ON collections (is_active, is_featured);
CREATE UNIQUE INDEX ix_collections_slug ON collections (slug);

-- Table: coupon_usages
CREATE TABLE coupon_usages (
	coupon_id UUID NOT NULL, 
	user_id UUID, 
	order_id UUID NOT NULL, 
	discount_applied_minor BIGINT NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_coupon_usages PRIMARY KEY (id), 
	CONSTRAINT coupon_usages_coupon_order UNIQUE (coupon_id, order_id), 
	CONSTRAINT ck_coupon_usages_discount_non_negative CHECK (discount_applied_minor >= 0), 
	CONSTRAINT fk_coupon_usages_coupon_id_coupons FOREIGN KEY(coupon_id) REFERENCES coupons (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_coupon_usages_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT fk_coupon_usages_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE
);
CREATE INDEX ix_coupon_usages_order_id ON coupon_usages (order_id);
CREATE INDEX ix_coupon_usages_user_id ON coupon_usages (user_id);

-- Table: order_status_history
CREATE TABLE order_status_history (
	order_id UUID NOT NULL, 
	from_status VARCHAR(30), 
	to_status VARCHAR(30) NOT NULL, 
	note TEXT, 
	changed_by UUID, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_order_status_history PRIMARY KEY (id), 
	CONSTRAINT fk_order_status_history_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT fk_order_status_history_changed_by_users FOREIGN KEY(changed_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_order_status_history_order_created ON order_status_history (order_id, created_at);

-- Table: payments
CREATE TABLE payments (
	order_id UUID NOT NULL, 
	provider VARCHAR(30) NOT NULL, 
	provider_payment_intent_id VARCHAR(120), 
	provider_charge_id VARCHAR(120), 
	currency VARCHAR(3) DEFAULT 'INR' NOT NULL, 
	amount_minor BIGINT NOT NULL, 
	status VARCHAR(30) DEFAULT 'pending' NOT NULL, 
	payment_method_type VARCHAR(50), 
	failure_code VARCHAR(80), 
	failure_message TEXT, 
	idempotency_key VARCHAR(120), 
	metadata_json JSONB DEFAULT '{}' NOT NULL, 
	paid_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_payments PRIMARY KEY (id), 
	CONSTRAINT ck_payments_provider_valid CHECK (provider IN ('stripe', 'cod', 'manual')), 
	CONSTRAINT ck_payments_amount_non_negative CHECK (amount_minor >= 0), 
	CONSTRAINT ck_payments_status_valid CHECK (status IN ('pending', 'requires_action', 'succeeded', 'failed', 'cancelled', 'refunded', 'partially_refunded')), 
	CONSTRAINT fk_payments_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT uq_payments_provider_payment_intent_id UNIQUE (provider_payment_intent_id), 
	CONSTRAINT uq_payments_idempotency_key UNIQUE (idempotency_key)
);
CREATE INDEX ix_payments_order_id ON payments (order_id);
CREATE INDEX ix_payments_status ON payments (status);

-- Table: shipments
CREATE TABLE shipments (
	order_id UUID NOT NULL, 
	provider VARCHAR(30) DEFAULT 'shiprocket' NOT NULL, 
	shiprocket_order_id VARCHAR(80), 
	shiprocket_shipment_id VARCHAR(80), 
	awb_code VARCHAR(80), 
	courier_name VARCHAR(120), 
	courier_company_id VARCHAR(60), 
	tracking_url TEXT, 
	label_url TEXT, 
	manifest_url TEXT, 
	shipping_cost_minor BIGINT DEFAULT '0' NOT NULL, 
	weight_grams INTEGER, 
	status VARCHAR(30) DEFAULT 'pending' NOT NULL, 
	estimated_delivery_at TIMESTAMP WITH TIME ZONE, 
	shipped_at TIMESTAMP WITH TIME ZONE, 
	delivered_at TIMESTAMP WITH TIME ZONE, 
	metadata_json JSONB DEFAULT '{}' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_shipments PRIMARY KEY (id), 
	CONSTRAINT ck_shipments_provider_valid CHECK (provider IN ('shiprocket', 'manual')), 
	CONSTRAINT ck_shipments_cost_non_negative CHECK (shipping_cost_minor >= 0), 
	CONSTRAINT ck_shipments_weight_non_negative CHECK (weight_grams IS NULL OR weight_grams >= 0), 
	CONSTRAINT ck_shipments_status_valid CHECK (status IN ('pending', 'label_generated', 'ready_to_ship', 'picked_up', 'in_transit', 'out_for_delivery', 'delivered', 'rto', 'cancelled')), 
	CONSTRAINT fk_shipments_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT uq_shipments_awb_code UNIQUE (awb_code)
);
CREATE INDEX ix_shipments_order_id ON shipments (order_id);
CREATE INDEX ix_shipments_shiprocket_order_id ON shipments (shiprocket_order_id);
CREATE INDEX ix_shipments_shiprocket_shipment_id ON shipments (shiprocket_shipment_id);
CREATE INDEX ix_shipments_status ON shipments (status);

-- Table: homepage_sections
CREATE TABLE homepage_sections (
	section_key VARCHAR(80) NOT NULL, 
	title VARCHAR(160), 
	subtitle VARCHAR(320), 
	section_type VARCHAR(40) NOT NULL, 
	collection_id UUID, 
	banner_id UUID, 
	config_json JSONB DEFAULT '{}' NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_homepage_sections PRIMARY KEY (id), 
	CONSTRAINT ck_homepage_sections_type_valid CHECK (section_type IN ('announcement_bar', 'hero_banner', 'new_arrivals', 'trending_products', 'category_grid', 'featured_collections', 'featured_collection', 'best_sellers', 'recently_viewed', 'featured_products', 'brand_story', 'editorial_split', 'services_benefits', 'banner_strip', 'newsletter')), 
	CONSTRAINT uq_homepage_sections_section_key UNIQUE (section_key), 
	CONSTRAINT fk_homepage_sections_collection_id_collections FOREIGN KEY(collection_id) REFERENCES collections (id) ON DELETE SET NULL, 
	CONSTRAINT fk_homepage_sections_banner_id_banners FOREIGN KEY(banner_id) REFERENCES banners (id) ON DELETE SET NULL
);
CREATE INDEX ix_homepage_sections_active_sort ON homepage_sections (is_active, sort_order);

-- Table: payment_events
CREATE TABLE payment_events (
	payment_id UUID, 
	provider VARCHAR(30) NOT NULL, 
	external_event_id VARCHAR(150) NOT NULL, 
	event_type VARCHAR(120) NOT NULL, 
	signature_verified BOOLEAN DEFAULT 'false' NOT NULL, 
	processing_status VARCHAR(20) DEFAULT 'received' NOT NULL, 
	payload_json JSONB NOT NULL, 
	error_message TEXT, 
	processed_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_payment_events PRIMARY KEY (id), 
	CONSTRAINT payment_events_provider_event UNIQUE (provider, external_event_id), 
	CONSTRAINT ck_payment_events_status_valid CHECK (processing_status IN ('received', 'processed', 'ignored', 'failed')), 
	CONSTRAINT fk_payment_events_payment_id_payments FOREIGN KEY(payment_id) REFERENCES payments (id) ON DELETE SET NULL
);
CREATE INDEX ix_payment_events_payment_id ON payment_events (payment_id);
CREATE INDEX ix_payment_events_type ON payment_events (event_type);

-- Table: products
CREATE TABLE products (
	department_id UUID, 
	category_id UUID NOT NULL, 
	name VARCHAR(180) NOT NULL, 
	slug VARCHAR(200) NOT NULL, 
	sku_prefix VARCHAR(40), 
	short_description VARCHAR(400), 
	description TEXT, 
	fabric_composition VARCHAR(255), 
	care_instructions TEXT, 
	fit_type VARCHAR(80), 
	model_info VARCHAR(255), 
	currency VARCHAR(3) DEFAULT 'INR' NOT NULL, 
	base_price_minor BIGINT NOT NULL, 
	compare_at_price_minor BIGINT, 
	tax_rate_bps INTEGER DEFAULT '0' NOT NULL, 
	status VARCHAR(20) DEFAULT 'draft' NOT NULL, 
	is_featured BOOLEAN DEFAULT 'false' NOT NULL, 
	is_new_arrival BOOLEAN DEFAULT 'false' NOT NULL, 
	attributes_json JSONB DEFAULT '{}' NOT NULL, 
	seo_title VARCHAR(160), 
	seo_description VARCHAR(320), 
	published_at TIMESTAMP WITH TIME ZONE, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_products PRIMARY KEY (id), 
	CONSTRAINT ck_products_base_price_non_negative CHECK (base_price_minor >= 0), 
	CONSTRAINT ck_products_compare_price_gte_base CHECK (compare_at_price_minor IS NULL OR compare_at_price_minor >= base_price_minor), 
	CONSTRAINT ck_products_tax_bps_valid CHECK (tax_rate_bps >= 0 AND tax_rate_bps <= 10000), 
	CONSTRAINT ck_products_status_valid CHECK (status IN ('draft', 'active', 'archived')), 
	CONSTRAINT fk_products_department_id_departments FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
	CONSTRAINT fk_products_category_id_categories FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE RESTRICT
);
CREATE INDEX ix_products_category_status ON products (category_id, status);
CREATE INDEX ix_products_department_status ON products (department_id, status);
CREATE INDEX ix_products_featured_new ON products (is_featured, is_new_arrival);
CREATE UNIQUE INDEX ix_products_slug ON products (slug);

-- Table: shipment_tracking_events
CREATE TABLE shipment_tracking_events (
	shipment_id UUID NOT NULL, 
	external_event_id VARCHAR(150), 
	status_code VARCHAR(50), 
	status_label VARCHAR(120) NOT NULL, 
	location VARCHAR(200), 
	description TEXT, 
	event_timestamp TIMESTAMP WITH TIME ZONE NOT NULL, 
	raw_payload_json JSONB DEFAULT '{}' NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_shipment_tracking_events PRIMARY KEY (id), 
	CONSTRAINT shipment_tracking_events_unique UNIQUE (shipment_id, external_event_id), 
	CONSTRAINT fk_shipment_tracking_events_shipment_id_shipments FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
);
CREATE INDEX ix_shipment_tracking_shipment_time ON shipment_tracking_events (shipment_id, event_timestamp);

-- Table: shipment_webhook_events
CREATE TABLE shipment_webhook_events (
	shipment_id UUID, 
	provider VARCHAR(30) DEFAULT 'shiprocket' NOT NULL, 
	external_event_id VARCHAR(150) NOT NULL, 
	awb_code VARCHAR(80), 
	event_type VARCHAR(120) NOT NULL, 
	signature_verified BOOLEAN DEFAULT 'false' NOT NULL, 
	processing_status VARCHAR(20) DEFAULT 'received' NOT NULL, 
	payload_json JSONB NOT NULL, 
	error_message TEXT, 
	processed_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_shipment_webhook_events PRIMARY KEY (id), 
	CONSTRAINT shipment_webhook_events_provider_event UNIQUE (provider, external_event_id), 
	CONSTRAINT ck_shipment_webhook_events_status_valid CHECK (processing_status IN ('received', 'processed', 'ignored', 'failed')), 
	CONSTRAINT fk_shipment_webhook_events_shipment_id_shipments FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE SET NULL
);
CREATE INDEX ix_shipment_webhook_events_awb ON shipment_webhook_events (awb_code);
CREATE INDEX ix_shipment_webhook_events_shipment_id ON shipment_webhook_events (shipment_id);
CREATE INDEX ix_shipment_webhook_events_type ON shipment_webhook_events (event_type);

-- Table: product_collections
CREATE TABLE product_collections (
	product_id UUID NOT NULL, 
	collection_id UUID NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_product_collections PRIMARY KEY (product_id, collection_id), 
	CONSTRAINT fk_product_collections_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	CONSTRAINT fk_product_collections_collection_id_collections FOREIGN KEY(collection_id) REFERENCES collections (id) ON DELETE CASCADE
);
CREATE INDEX ix_product_collections_collection_id ON product_collections (collection_id);

-- Table: product_images
CREATE TABLE product_images (
	product_id UUID NOT NULL, 
	color_id UUID, 
	media_asset_id UUID NOT NULL, 
	alt_text VARCHAR(255), 
	is_primary BOOLEAN DEFAULT 'false' NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_product_images PRIMARY KEY (id), 
	CONSTRAINT fk_product_images_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	CONSTRAINT fk_product_images_color_id_colors FOREIGN KEY(color_id) REFERENCES colors (id) ON DELETE SET NULL, 
	CONSTRAINT fk_product_images_media_asset_id_media_assets FOREIGN KEY(media_asset_id) REFERENCES media_assets (id) ON DELETE RESTRICT
);
CREATE INDEX ix_product_images_color_id ON product_images (color_id);
CREATE INDEX ix_product_images_product_sort ON product_images (product_id, sort_order);

-- Table: product_tags
CREATE TABLE product_tags (
	product_id UUID NOT NULL, 
	tag_id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_product_tags PRIMARY KEY (product_id, tag_id), 
	CONSTRAINT fk_product_tags_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	CONSTRAINT fk_product_tags_tag_id_tags FOREIGN KEY(tag_id) REFERENCES tags (id) ON DELETE CASCADE
);
CREATE INDEX ix_product_tags_tag_id ON product_tags (tag_id);

-- Table: product_variants
CREATE TABLE product_variants (
	product_id UUID NOT NULL, 
	size_id UUID NOT NULL, 
	color_id UUID NOT NULL, 
	sku VARCHAR(80) NOT NULL, 
	barcode VARCHAR(80), 
	price_override_minor BIGINT, 
	compare_at_price_minor BIGINT, 
	weight_grams INTEGER, 
	is_active BOOLEAN DEFAULT 'true' NOT NULL, 
	attributes_json JSONB DEFAULT '{}' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_product_variants PRIMARY KEY (id), 
	CONSTRAINT product_variants_combo UNIQUE (product_id, size_id, color_id), 
	CONSTRAINT ck_product_variants_price_non_negative CHECK (price_override_minor IS NULL OR price_override_minor >= 0), 
	CONSTRAINT ck_product_variants_compare_price_non_negative CHECK (compare_at_price_minor IS NULL OR compare_at_price_minor >= 0), 
	CONSTRAINT ck_product_variants_weight_non_negative CHECK (weight_grams IS NULL OR weight_grams >= 0), 
	CONSTRAINT fk_product_variants_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	CONSTRAINT fk_product_variants_size_id_sizes FOREIGN KEY(size_id) REFERENCES sizes (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_product_variants_color_id_colors FOREIGN KEY(color_id) REFERENCES colors (id) ON DELETE RESTRICT, 
	CONSTRAINT uq_product_variants_barcode UNIQUE (barcode)
);
CREATE INDEX ix_product_variants_product_active ON product_variants (product_id, is_active);
CREATE INDEX ix_product_variants_size_color ON product_variants (size_id, color_id);
CREATE UNIQUE INDEX ix_product_variants_sku ON product_variants (sku);

-- Table: recently_viewed_products
CREATE TABLE recently_viewed_products (
	user_id UUID, 
	visitor_token VARCHAR(128), 
	product_id UUID NOT NULL, 
	viewed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_recently_viewed_products PRIMARY KEY (id), 
	CONSTRAINT ck_owner_present CHECK (user_id IS NOT NULL OR visitor_token IS NOT NULL), 
	CONSTRAINT fk_recently_viewed_products_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_recently_viewed_products_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
);
CREATE INDEX ix_recently_viewed_user_viewed_at ON recently_viewed_products (user_id, viewed_at);
CREATE INDEX ix_recently_viewed_visitor_viewed_at ON recently_viewed_products (visitor_token, viewed_at);
CREATE UNIQUE INDEX uq_recently_viewed_user_product ON recently_viewed_products (user_id, product_id) WHERE user_id IS NOT NULL;
CREATE UNIQUE INDEX uq_recently_viewed_visitor_product ON recently_viewed_products (visitor_token, product_id) WHERE visitor_token IS NOT NULL;

-- Table: cart_items
CREATE TABLE cart_items (
	cart_id UUID NOT NULL, 
	variant_id UUID NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price_snapshot_minor BIGINT NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_cart_items PRIMARY KEY (id), 
	CONSTRAINT cart_items_cart_variant UNIQUE (cart_id, variant_id), 
	CONSTRAINT ck_cart_items_quantity_positive CHECK (quantity > 0), 
	CONSTRAINT ck_cart_items_unit_price_non_negative CHECK (unit_price_snapshot_minor >= 0), 
	CONSTRAINT fk_cart_items_cart_id_carts FOREIGN KEY(cart_id) REFERENCES carts (id) ON DELETE CASCADE, 
	CONSTRAINT fk_cart_items_variant_id_product_variants FOREIGN KEY(variant_id) REFERENCES product_variants (id) ON DELETE CASCADE
);
CREATE INDEX ix_cart_items_variant_id ON cart_items (variant_id);

-- Table: inventory
CREATE TABLE inventory (
	variant_id UUID NOT NULL, 
	quantity_on_hand INTEGER DEFAULT '0' NOT NULL, 
	quantity_reserved INTEGER DEFAULT '0' NOT NULL, 
	low_stock_threshold INTEGER DEFAULT '5' NOT NULL, 
	allow_backorder BOOLEAN DEFAULT 'false' NOT NULL, 
	version INTEGER DEFAULT '0' NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_inventory PRIMARY KEY (id), 
	CONSTRAINT ck_inventory_on_hand_non_negative CHECK (quantity_on_hand >= 0), 
	CONSTRAINT ck_inventory_reserved_non_negative CHECK (quantity_reserved >= 0), 
	CONSTRAINT ck_inventory_reserved_lte_on_hand CHECK (quantity_reserved <= quantity_on_hand), 
	CONSTRAINT ck_inventory_threshold_non_negative CHECK (low_stock_threshold >= 0), 
	CONSTRAINT ck_inventory_version_non_negative CHECK (version >= 0), 
	CONSTRAINT uq_inventory_variant_id UNIQUE (variant_id), 
	CONSTRAINT fk_inventory_variant_id_product_variants FOREIGN KEY(variant_id) REFERENCES product_variants (id) ON DELETE CASCADE
);

-- Table: inventory_movements
CREATE TABLE inventory_movements (
	variant_id UUID NOT NULL, 
	movement_type VARCHAR(30) NOT NULL, 
	quantity_delta INTEGER NOT NULL, 
	quantity_before INTEGER NOT NULL, 
	quantity_after INTEGER NOT NULL, 
	reference_type VARCHAR(40), 
	reference_id UUID, 
	reason TEXT, 
	performed_by UUID, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_inventory_movements PRIMARY KEY (id), 
	CONSTRAINT ck_inventory_movements_type_valid CHECK (movement_type IN ('purchase', 'sale', 'reservation', 'release', 'return', 'adjustment', 'damage')), 
	CONSTRAINT ck_inventory_movements_before_non_negative CHECK (quantity_before >= 0), 
	CONSTRAINT ck_inventory_movements_after_non_negative CHECK (quantity_after >= 0), 
	CONSTRAINT fk_inventory_movements_variant_id_product_variants FOREIGN KEY(variant_id) REFERENCES product_variants (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_inventory_movements_performed_by_users FOREIGN KEY(performed_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_inventory_movements_reference ON inventory_movements (reference_type, reference_id);
CREATE INDEX ix_inventory_movements_variant_created ON inventory_movements (variant_id, created_at);

-- Table: order_items
CREATE TABLE order_items (
	order_id UUID NOT NULL, 
	product_id UUID, 
	variant_id UUID, 
	sku_snapshot VARCHAR(80) NOT NULL, 
	product_name_snapshot VARCHAR(180) NOT NULL, 
	color_snapshot VARCHAR(60), 
	size_snapshot VARCHAR(20), 
	image_url_snapshot TEXT, 
	quantity INTEGER NOT NULL, 
	unit_price_minor BIGINT NOT NULL, 
	discount_minor BIGINT DEFAULT '0' NOT NULL, 
	tax_minor BIGINT DEFAULT '0' NOT NULL, 
	line_total_minor BIGINT NOT NULL, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_order_items PRIMARY KEY (id), 
	CONSTRAINT ck_order_items_quantity_positive CHECK (quantity > 0), 
	CONSTRAINT ck_order_items_unit_price_non_negative CHECK (unit_price_minor >= 0), 
	CONSTRAINT ck_order_items_discount_non_negative CHECK (discount_minor >= 0), 
	CONSTRAINT ck_order_items_tax_non_negative CHECK (tax_minor >= 0), 
	CONSTRAINT ck_order_items_line_total_non_negative CHECK (line_total_minor >= 0), 
	CONSTRAINT fk_order_items_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT fk_order_items_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE SET NULL, 
	CONSTRAINT fk_order_items_variant_id_product_variants FOREIGN KEY(variant_id) REFERENCES product_variants (id) ON DELETE SET NULL
);
CREATE INDEX ix_order_items_order_id ON order_items (order_id);
CREATE INDEX ix_order_items_variant_id ON order_items (variant_id);

-- Table: returns
CREATE TABLE returns (
	return_number VARCHAR(32) NOT NULL, 
	order_id UUID NOT NULL, 
	user_id UUID, 
	request_type VARCHAR(20) DEFAULT 'return' NOT NULL, 
	exchange_variant_id UUID, 
	status VARCHAR(30) DEFAULT 'requested' NOT NULL, 
	inspection_status VARCHAR(20) DEFAULT 'pending' NOT NULL, 
	reason VARCHAR(180) NOT NULL, 
	customer_notes TEXT, 
	admin_notes TEXT, 
	supporting_image_urls JSONB DEFAULT '[]' NOT NULL, 
	requested_at TIMESTAMP WITH TIME ZONE, 
	received_at TIMESTAMP WITH TIME ZONE, 
	resolved_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_returns PRIMARY KEY (id), 
	CONSTRAINT ck_returns_status_valid CHECK (status IN ('requested', 'approved', 'rejected', 'pickup_scheduled', 'received', 'refunded', 'closed')), 
	CONSTRAINT ck_returns_request_type_valid CHECK (request_type IN ('return', 'exchange')), 
	CONSTRAINT ck_returns_inspection_status_valid CHECK (inspection_status IN ('pending', 'passed', 'failed', 'partial')), 
	CONSTRAINT fk_returns_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT fk_returns_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT fk_returns_exchange_variant_id_product_variants FOREIGN KEY(exchange_variant_id) REFERENCES product_variants (id) ON DELETE SET NULL
);
CREATE INDEX ix_returns_order_id ON returns (order_id);
CREATE UNIQUE INDEX ix_returns_return_number ON returns (return_number);
CREATE INDEX ix_returns_status ON returns (status);
CREATE INDEX ix_returns_user_id ON returns (user_id);

-- Table: wishlist_items
CREATE TABLE wishlist_items (
	wishlist_id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	variant_id UUID, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_wishlist_items PRIMARY KEY (id), 
	CONSTRAINT wishlist_items_unique_variant UNIQUE (wishlist_id, product_id, variant_id), 
	CONSTRAINT fk_wishlist_items_wishlist_id_wishlists FOREIGN KEY(wishlist_id) REFERENCES wishlists (id) ON DELETE CASCADE, 
	CONSTRAINT fk_wishlist_items_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	CONSTRAINT fk_wishlist_items_variant_id_product_variants FOREIGN KEY(variant_id) REFERENCES product_variants (id) ON DELETE CASCADE
);
CREATE INDEX ix_wishlist_items_product_id ON wishlist_items (product_id);
CREATE UNIQUE INDEX uq_wishlist_items_null_variant ON wishlist_items (wishlist_id, product_id) WHERE variant_id IS NULL;

-- Table: refunds
CREATE TABLE refunds (
	order_id UUID NOT NULL, 
	payment_id UUID, 
	return_id UUID, 
	provider VARCHAR(30) NOT NULL, 
	provider_refund_id VARCHAR(120), 
	currency VARCHAR(3) DEFAULT 'INR' NOT NULL, 
	amount_minor BIGINT NOT NULL, 
	status VARCHAR(20) DEFAULT 'pending' NOT NULL, 
	reason TEXT, 
	initiated_by UUID, 
	refunded_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_refunds PRIMARY KEY (id), 
	CONSTRAINT ck_refunds_amount_positive CHECK (amount_minor > 0), 
	CONSTRAINT ck_refunds_status_valid CHECK (status IN ('pending', 'succeeded', 'failed', 'cancelled')), 
	CONSTRAINT ck_refunds_provider_valid CHECK (provider IN ('stripe', 'manual', 'cod_bank')), 
	CONSTRAINT fk_refunds_order_id_orders FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	CONSTRAINT fk_refunds_payment_id_payments FOREIGN KEY(payment_id) REFERENCES payments (id) ON DELETE SET NULL, 
	CONSTRAINT fk_refunds_return_id_returns FOREIGN KEY(return_id) REFERENCES returns (id) ON DELETE SET NULL, 
	CONSTRAINT uq_refunds_provider_refund_id UNIQUE (provider_refund_id), 
	CONSTRAINT fk_refunds_initiated_by_users FOREIGN KEY(initiated_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_refunds_order_id ON refunds (order_id);
CREATE INDEX ix_refunds_payment_id ON refunds (payment_id);
CREATE INDEX ix_refunds_return_id ON refunds (return_id);

-- Table: return_items
CREATE TABLE return_items (
	return_id UUID NOT NULL, 
	order_item_id UUID NOT NULL, 
	quantity INTEGER NOT NULL, 
	condition_notes TEXT, 
	restock_approved BOOLEAN DEFAULT 'false' NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_return_items PRIMARY KEY (id), 
	CONSTRAINT return_items_unique UNIQUE (return_id, order_item_id), 
	CONSTRAINT ck_return_items_quantity_positive CHECK (quantity > 0), 
	CONSTRAINT fk_return_items_return_id_returns FOREIGN KEY(return_id) REFERENCES returns (id) ON DELETE CASCADE, 
	CONSTRAINT fk_return_items_order_item_id_order_items FOREIGN KEY(order_item_id) REFERENCES order_items (id) ON DELETE CASCADE
);
CREATE INDEX ix_return_items_order_item_id ON return_items (order_item_id);

-- Table: reviews
CREATE TABLE reviews (
	product_id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	order_item_id UUID, 
	rating INTEGER NOT NULL, 
	title VARCHAR(160), 
	body TEXT, 
	is_verified_purchase BOOLEAN DEFAULT 'false' NOT NULL, 
	status VARCHAR(20) DEFAULT 'pending' NOT NULL, 
	moderated_by UUID, 
	moderated_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_reviews PRIMARY KEY (id), 
	CONSTRAINT reviews_product_user UNIQUE (product_id, user_id), 
	CONSTRAINT ck_reviews_rating_range CHECK (rating >= 1 AND rating <= 5), 
	CONSTRAINT ck_reviews_status_valid CHECK (status IN ('pending', 'approved', 'rejected')), 
	CONSTRAINT fk_reviews_product_id_products FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE, 
	CONSTRAINT fk_reviews_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_reviews_order_item_id_order_items FOREIGN KEY(order_item_id) REFERENCES order_items (id) ON DELETE SET NULL, 
	CONSTRAINT fk_reviews_moderated_by_users FOREIGN KEY(moderated_by) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_reviews_product_status ON reviews (product_id, status);
CREATE INDEX ix_reviews_user_id ON reviews (user_id);

-- Table: shipment_items
CREATE TABLE shipment_items (
	shipment_id UUID NOT NULL, 
	order_item_id UUID NOT NULL, 
	quantity INTEGER NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_shipment_items PRIMARY KEY (id), 
	CONSTRAINT shipment_items_unique UNIQUE (shipment_id, order_item_id), 
	CONSTRAINT ck_shipment_items_quantity_positive CHECK (quantity > 0), 
	CONSTRAINT fk_shipment_items_shipment_id_shipments FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE, 
	CONSTRAINT fk_shipment_items_order_item_id_order_items FOREIGN KEY(order_item_id) REFERENCES order_items (id) ON DELETE CASCADE
);
CREATE INDEX ix_shipment_items_order_item_id ON shipment_items (order_item_id);

-- Table: review_images
CREATE TABLE review_images (
	review_id UUID NOT NULL, 
	media_asset_id UUID NOT NULL, 
	sort_order INTEGER DEFAULT '0' NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_review_images PRIMARY KEY (id), 
	CONSTRAINT fk_review_images_review_id_reviews FOREIGN KEY(review_id) REFERENCES reviews (id) ON DELETE CASCADE, 
	CONSTRAINT fk_review_images_media_asset_id_media_assets FOREIGN KEY(media_asset_id) REFERENCES media_assets (id) ON DELETE RESTRICT
);
CREATE INDEX ix_review_images_review_sort ON review_images (review_id, sort_order);

COMMIT;
