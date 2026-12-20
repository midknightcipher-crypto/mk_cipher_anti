# Module 4: Dynamic Category and Subcategory System — Completion Report

## Scope Delivered

### 1. Canonical PostgreSQL Category Hierarchy (`backend/scripts/seed_categories.py`)
All category trees, descriptions, images, SEO fields, and product mappings live strictly in PostgreSQL (zero hardcoded category lists in frontend/backend runtime).

Executed twice idempotently: `parents=3, active_subcategories=15, active_products=17` (plus legacy Module 1 subcategory slugs deactivated cleanly after remapping products).

- **T-Shirts (`t-shirts`):** `All`, `Round Neck`, `V-Neck`, `Polo Neck`, `Oversized`, `Printed`, `Plain`
- **Shirts (`shirts`):** `All`, `Casual Shirts`, `Formal Shirts`, `Printed Shirts`, `Plain Shirts`, `Oversized Shirts`
- **Jeans (`jeans`):** `All`, `Slim Fit`, `Straight Fit`, `Regular Fit`, `Baggy Fit`

### 2. Backend FastAPI Endpoints (`/api/v1`)
- `GET /api/v1/categories` — Returns nested parent categories with active child subcategories and live in-stock product counts.
- `GET /api/v1/categories/{slug}` — Returns category/subcategory metadata, parent link, children, SEO fields, and live computed filter **facets** (`sizes`, `colors`, `product_types`, `price_range`). Returns `404` when missing/inactive.
- `GET /api/v1/products` — Extended with full dynamic filtering & validation:
  - `category`, `subcategory` (strictly validated to be an active child of `category`; cross-parent mismatch returns `400 invalid_subcategory`)
  - `size` (comma-separated codes), `color` (comma-separated slugs), `product_type` (comma-separated tag slugs)
  - `min_price`, `max_price` (INR major units converted to integer minor units; `min_price > max_price` returns `400 invalid_price_range`)
  - `sort_by` (also accepts `sort`): `newest`, `featured`, `best_selling`, `price_asc`, `price_desc`
  - `page`, `limit` (also accepts `page_size`)
  - Returns `category`, `active_subcategory`, `subcategories`, `facets`, `applied_filters`, `items`, and pagination `meta`.

### 3. Frontend Dynamic Category & Subcategory Experience
- **`/categories`** ([categories/page.tsx](../../frontend/src/app/categories/page.tsx)) — Complete database-driven directory showing all main categories and clickable subcategory pills with live counts.
- **`/categories/[slug]`** ([categories/[slug]/page.tsx](../../frontend/src/app/categories/[slug]/page.tsx) + `loading.tsx`) — Server-rendered dynamic category page featuring:
  - Parent category switcher bar from PostgreSQL
  - Full-bleed editorial **category banner** with breadcrumbs and dynamic title/description
  - **Circular subcategory navigation** strip with **All** selected by default, active border/underline highlight, and live per-subcategory product counts
  - Canonical redirect if a user visits a subcategory slug directly (e.g. `/categories/v-neck` → `/categories/t-shirts?subcategory=v-neck`)
  - URL-synced state preserving subcategory, filters, sort order, and pagination across refreshes and shares
  - Live product count + removable active filter chips + **Clear All**
  - **Sorting dropdown** (`Newest`, `Featured`, `Best Selling`, `Price: Low to High`, `Price: High to Low`)
  - **Load More Products** button plus Previous / Next pagination
  - Graceful error recovery when an invalid subcategory or price range is passed in the URL
- **`FilterDrawer`** ([filter-drawer.tsx](../../frontend/src/components/catalog/filter-drawer.tsx)) — Responsive desktop/mobile slide-over drawer with Price presets + Min/Max validation, Size grid, Color swatches with hex indicators, Product Type tags, **Clear All**, and **Apply Filters**.
- **`CategoryBrowser`** ([category-browser.tsx](../../frontend/src/components/catalog/category-browser.tsx)) — Client orchestrator handling transitions, skeletons, Load More merging, and empty states.
- Updated `/collections/[slug]` and `/search` to consume the unified `{ data, error }` response from `fetchProductsServer`.

## Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Idempotent category seed (×2) | `python scripts\seed_categories.py` | **Passed** (`parents=3, active_subcategories=15, active_products=17`) |
| Backend unit & live PostgreSQL tests | `pytest` | **Passed** (`23/23` in 11.74s) |
| Backend lint & format | `ruff check app tests scripts` | **Passed** (0 errors, 69 files cleanly formatted) |
| Frontend typecheck & lint | `npm run typecheck && npm run lint` | **Passed** (0 errors, 0 warnings) |
| Frontend production build | `npm run build` | **Passed** (21 dynamic routes compiled cleanly, 0 errors) |
