"""Add pg_trgm search indexes, fit_type index, and recent_searches table.

Revision ID: 0004_search_indexes
Revises: 0003_homepage_and_storefront
Create Date: 2026-12-20 01:30:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_search_indexes"
down_revision: str | None = "0003_homepage_and_storefront"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # Fast trigram search indexes for product discovery
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_products_name_trgm "
        "ON products USING gin (name gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_products_sku_prefix_trgm "
        "ON products USING gin (sku_prefix gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_products_short_desc_trgm "
        "ON products USING gin (short_description gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_product_variants_sku_trgm "
        "ON product_variants USING gin (sku gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_products_fit_type ON products (fit_type)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_products_attributes_gin "
        "ON products USING gin (attributes_json)"
    )

    # Persisted recent search history for authenticated users and guest visitors
    op.execute(
        """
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
            CONSTRAINT ck_recent_searches_owner_present
                CHECK (user_id IS NOT NULL OR visitor_token IS NOT NULL),
            CONSTRAINT fk_recent_searches_user_id_users
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_recent_searches_user_query "
        "ON recent_searches (user_id, normalized_query) WHERE user_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_recent_searches_visitor_query "
        "ON recent_searches (visitor_token, normalized_query) WHERE visitor_token IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX ix_recent_searches_user_searched_at "
        "ON recent_searches (user_id, searched_at)"
    )
    op.execute(
        "CREATE INDEX ix_recent_searches_visitor_searched_at "
        "ON recent_searches (visitor_token, searched_at)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS recent_searches")
    op.execute("DROP INDEX IF EXISTS ix_products_attributes_gin")
    op.execute("DROP INDEX IF EXISTS ix_products_fit_type")
    op.execute("DROP INDEX IF EXISTS ix_product_variants_sku_trgm")
    op.execute("DROP INDEX IF EXISTS ix_products_short_desc_trgm")
    op.execute("DROP INDEX IF EXISTS ix_products_sku_prefix_trgm")
    op.execute("DROP INDEX IF EXISTS ix_products_name_trgm")
