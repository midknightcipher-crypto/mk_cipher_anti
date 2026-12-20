"""Add newsletter_subscribers, recently_viewed_products, and expand homepage_sections types.

Revision ID: 0003_homepage_and_storefront
Revises: 0002_full_48_table_schema
Create Date: 2026-12-20 01:00:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_homepage_and_storefront"
down_revision: str | None = "0002_full_48_table_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_SECTION_TYPES = (
    "section_type IN ('hero_banner', 'featured_collection', 'new_arrivals', "
    "'category_grid', 'editorial_split', 'banner_strip', 'newsletter')"
)
NEW_SECTION_TYPES = (
    "section_type IN ('announcement_bar', 'hero_banner', 'new_arrivals', "
    "'trending_products', 'category_grid', 'featured_collections', "
    "'featured_collection', 'best_sellers', 'recently_viewed', "
    "'featured_products', 'brand_story', 'editorial_split', "
    "'services_benefits', 'banner_strip', 'newsletter')"
)


def upgrade() -> None:
    op.execute(
        "ALTER TABLE homepage_sections DROP CONSTRAINT IF EXISTS ck_homepage_sections_type_valid"
    )
    op.execute(
        f"ALTER TABLE homepage_sections ADD CONSTRAINT ck_homepage_sections_type_valid "
        f"CHECK ({NEW_SECTION_TYPES})"
    )

    op.execute(
        """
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
            CONSTRAINT ck_newsletter_subscribers_email_lowercase CHECK (email = lower(email)),
            CONSTRAINT uq_newsletter_subscribers_email UNIQUE (email)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX ix_newsletter_subscribers_email_lower "
        "ON newsletter_subscribers (email)"
    )
    op.execute(
        "CREATE INDEX ix_newsletter_subscribers_active ON newsletter_subscribers (is_active)"
    )

    op.execute(
        """
        CREATE TABLE recently_viewed_products (
            user_id UUID,
            visitor_token VARCHAR(128),
            product_id UUID NOT NULL,
            viewed_at TIMESTAMP WITH TIME ZONE NOT NULL,
            id UUID NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_recently_viewed_products PRIMARY KEY (id),
            CONSTRAINT ck_recently_viewed_products_owner_present
                CHECK (user_id IS NOT NULL OR visitor_token IS NOT NULL),
            CONSTRAINT fk_recently_viewed_products_product_id_products
                FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE,
            CONSTRAINT fk_recently_viewed_products_user_id_users
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_recently_viewed_user_product "
        "ON recently_viewed_products (user_id, product_id) WHERE user_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_recently_viewed_visitor_product "
        "ON recently_viewed_products (visitor_token, product_id) WHERE visitor_token IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX ix_recently_viewed_user_viewed_at "
        "ON recently_viewed_products (user_id, viewed_at)"
    )
    op.execute(
        "CREATE INDEX ix_recently_viewed_visitor_viewed_at "
        "ON recently_viewed_products (visitor_token, viewed_at)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS recently_viewed_products")
    op.execute("DROP TABLE IF EXISTS newsletter_subscribers")
    op.execute(
        "ALTER TABLE homepage_sections DROP CONSTRAINT IF EXISTS ck_homepage_sections_type_valid"
    )
    op.execute(
        f"ALTER TABLE homepage_sections ADD CONSTRAINT ck_homepage_sections_type_valid "
        f"CHECK ({OLD_SECTION_TYPES})"
    )
