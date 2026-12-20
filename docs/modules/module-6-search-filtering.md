# Module 6: Search, Filtering and Sorting — Completion Report

## Scope Delivered

### 1. Database Indexes & History (`0004_search_indexes`)
- Enabled PostgreSQL **`pg_trgm`** extension and created GIN trigram indexes on:
  - `products.name` (`ix_products_name_trgm`)
  - `products.sku_prefix` (`ix_products_sku_prefix_trgm`)
  - `products.short_description` (`ix_products_short_desc_trgm`)
  - `product_variants.sku` (`ix_product_variants_sku_trgm`)
- Added B-tree index on `products.fit_type` (`ix_products_fit_type`) and GIN index on `products.attributes_json` (`ix_products_attributes_gin`).
- Created **`recent_searches`** table (UUID PK, `user_id` or `visitor_token` owner check, partial unique normalized query indexes, `searched_at` indexes). Total schema: **51 tables** (re-exported to `database/schema.sql`).
- Backfilled `pattern` attributes across all 17 seeded products via `backend/scripts/backfill_patterns.py`.

### 2. Backend Search, Filtering & Sorting APIs (`/api/v1`)
- **`GET /api/v1/products`**:
  - Searches active, non-deleted products by **name**, **SKU prefix**, **variant SKU**, **category/parent category name & slug**, **short & full description**, and **tags**.
  - Filters (all combinable): `category`, `subcategory` (strict parent validation), `size`, `color`, `product_type`, **`fit`**, **`pattern`**, **`availability`** (`in_stock`, `out_of_stock`, `all`), `min_price`, `max_price`.
  - Sorting (`sort_by`): **`newest`**, **`price_asc`**, **`price_desc`**, **`popularity`** (weighted sales + wishlists + views), **`best_selling`** (paid/confirmed order quantity), **`rating`** (approved review average).
  - Never returns `draft`, `archived`, or soft-deleted products even under `availability=all` or `out_of_stock`.
  - Returns dynamic facets including `sizes`, `colors`, `product_types`, `fits`, `patterns`, `availability` counts, and `price_range`.
- **`GET /api/v1/search/suggestions?q=...`** — Live autocomplete returning matching products (with image/SKU/price), categories, and popular terms.
- **`GET /api/v1/search/recent`**, **`POST /api/v1/search/recent`**, **`DELETE /api/v1/search/recent`** — Persistent search history for authenticated customers and guest visitors (`mc_visitor_id` HttpOnly cookie), with single-entry and clear-all support.

### 3. Frontend Product Discovery UI
- **`SiteHeader`** ([site-header.tsx](../../frontend/src/components/layout/site-header.tsx)) — Upgraded expandable search panel with debounced autocomplete suggestions (products + categories), recent search history with Clear, popular terms, Clear text button, and persistence on submit.
- **`/search`** ([search/page.tsx](../../frontend/src/app/search/page.tsx) + [search-discovery-view.tsx](../../frontend/src/components/catalog/search-discovery-view.tsx)) — Complete discovery page featuring:
  - Search input with live autocomplete & **Clear** button
  - Persisted **Recent Searches** chips with per-item remove & **Clear History**
  - Responsive **FilterDrawer** ([filter-drawer.tsx](../../frontend/src/components/catalog/filter-drawer.tsx)) with Main Category, Subcategory, Availability, Price presets + Min/Max, Size, Color, Fit, Pattern, and Product Type
  - All 6 sorting options (`Newest First`, `Price: Low to High`, `Price: High to Low`, `Popularity`, `Best Selling`, `Customer Rating`)
  - URL-synced state preserving filters during sorting & pagination, removable active filter chips, **Clear All**, live count, and no-result empty state
- **`CategoryBrowser`** ([category-browser.tsx](../../frontend/src/components/catalog/category-browser.tsx)) — Updated with all 6 sort options and Fit, Pattern, and Availability filter chips.

## Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Live Alembic migration | `alembic upgrade head` | **Passed** (`0004_search_indexes`, 51 tables) |
| Pattern backfill | `python scripts\backfill_patterns.py` | **Passed** (`updated=17`) |
| Backend unit & live PostgreSQL tests | `pytest` | **Passed** (`28/28` in 32.26s) |
| Backend lint & format | `ruff check app tests scripts` | **Passed** (0 errors, 77 files clean) |
| Frontend typecheck & lint | `npm run typecheck && npm run lint` | **Passed** (0 errors, 0 warnings) |
| Frontend production build | `npm run build` | **Passed** (27 dynamic routes compiled cleanly, 0 errors) |
