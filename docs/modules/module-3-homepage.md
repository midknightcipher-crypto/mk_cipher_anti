# Module 3: MIDKNIGHT CIPHER Homepage — Completion Report

## Scope Delivered

### 1. Database Migration (`0003_homepage_and_storefront`)
- Expanded `homepage_sections` `section_type` check constraint (`ck_homepage_sections_type_valid`) to support all homepage section types:
  - `announcement_bar`, `hero_banner`, `new_arrivals`, `trending_products`, `category_grid`, `featured_collections`, `featured_collection`, `best_sellers`, `recently_viewed`, `featured_products`, `brand_story`, `editorial_split`, `services_benefits`, `banner_strip`, `newsletter`.
- Added **`newsletter_subscribers`** (UUID PK, lowercase unique email check + index, `source`, `is_active`, UTC timestamps).
- Added **`recently_viewed_products`** (UUID PK, `user_id` or `visitor_token` owner check, partial unique indexes per owner + product, `viewed_at` index).
- Re-exported `database/schema.sql` (**50 tables total**).
- Added idempotent `backend/scripts/seed_homepage.py` seeding 6 bespoke generated monochrome studio images (`frontend/public/images/*.jpg`), 2 featured collections, 2 banners, 3 tags, **9 active in-stock menswear products** (3 T-shirts, 3 shirts, 3 jeans) + 1 deliberate `draft` fixture + 1 deliberate `0`-stock fixture, `site_settings` (`storefront.announcement`, `storefront.footer`), and all ordered `homepage_sections`. **Zero fake orders** were seeded so Best Sellers reflects real sales only.

### 2. Backend FastAPI Endpoints (`/api/v1`)
- `GET /storefront/chrome` — Announcement bar, header categories, footer config, social links, support details.
- `GET /storefront/homepage` — Complete admin-ordered active sections hydrated with live PostgreSQL data (never leaks draft/deleted/zero-stock items).
- `GET /categories`, `GET /collections` — Active category & featured collection listings with live in-stock product counts.
- `GET /products` — Filter by `category`, `collection` (including virtual `new-arrivals`, `trending`, `best-sellers`, `featured`, `all`), `q` search, `sort` (`newest`, `best_selling`, `price_asc`, `price_desc`), paginated.
- `GET /products/{slug}` — Full active PDP data (images, variants, live stock, fabric/care/fit, tags, related products). Returns `404` for draft/deleted products.
- `POST /recently-viewed` — Persists browsing history for signed-in users or guest `mc_visitor_id` HttpOnly cookie.
- `GET /cart`, `POST /cart/items`, `PATCH /cart/items/{id}`, `DELETE /cart/items/{id}` — Persistent DB-backed shopping bag for guests (`mc_guest_cart`) and authenticated users with live stock clamping (`409 insufficient_stock`) and live price lookup.
- `GET /wishlist`, `POST /wishlist/toggle` — Authenticated wishlist management.
- `POST /newsletter/subscribe` — Rate-limited, idempotent newsletter subscription.
- `POST /contact` — Rate-limited customer support inquiry persistence into `contact_messages`.
- Admin controls (`content.write` / `settings.write` RBAC enforced):
  - `GET /admin/homepage/sections`, `PATCH /admin/homepage/sections/{id}`
  - `PATCH /admin/homepage/banners/{id}`
  - `PATCH /admin/homepage/settings/{setting_key}`

### 3. Frontend Storefront — All 14 Sections in Exact Order
1. **Announcement bar** (`AnnouncementBar`) — Admin-controlled promo/free-shipping bar.
2. **Header / Navigation** (`SiteHeader`) — Brand logo, New Arrivals, T-Shirts, Shirts, Jeans, expandable Search bar (`/search?q=...`), Wishlist icon with badge (`/wishlist`), Account icon (`/account` or `/login`), Shopping Bag icon with badge opening slide-over `CartDrawer`, responsive mobile drawer.
3. **Hero banner** (`HeroBannerSection`) — Full-bleed monochrome editorial photography, headline, subtitle, configured `cta_url`.
4. **New Arrivals** (`ProductSection`) — Dynamic in-stock new arrivals with View All → `/collections/new-arrivals`.
5. **Trending Products** (`ProductSection`) — Ranked by `trending` tag, orders, wishlist, and view signals.
6. **Shop by Category** (`CategoryGridSection`) — T-Shirts, Shirts, Jeans cards linking to `/categories/[slug]`.
7. **Featured Collections** (`FeaturedCollectionsSection`) — Dynamic banners linking to `/collections/[slug]`.
8. **Best Sellers** (`ProductSection`) — Ranked strictly by actual paid/confirmed `order_items` sales (honest empty state when zero orders exist).
9. **Recently Viewed Products** (`ProductSection`) — Powered by PostgreSQL browsing history.
10. **Featured Products** (`ProductSection`) — Admin-selected `is_featured = true` active in-stock products.
11. **Brand Story** (`BrandStorySection`) — Editorial split about MIDKNIGHT CIPHER linking to `/about`.
12. **Services & Benefits** (`ServicesBenefitsSection`) — Secure payments, shipping, returns policy, customer support.
13. **Newsletter Subscription** (`NewsletterSection`) — RHF + Zod form wired to `POST /api/v1/newsletter/subscribe`.
14. **Footer** (`SiteFooter`) — About, Contact, Policies, Social media, Customer support from backend chrome.

### 4. Connected Target Routes
- `/` (with `loading.tsx` skeleton & error recovery state)
- `/products/[slug]` (gallery, color/size selector, live stock, add-to-bag, wishlist toggle, auto-tracks recently viewed)
- `/categories/[slug]` (subcategories, sort, pagination, empty state)
- `/collections/[slug]` (DB collections + virtual collections `new-arrivals`, `trending`, `best-sellers`, `featured`, `all`)
- `/search?q=...` (live catalog search across names, descriptions, categories, SKU prefixes, tags)
- `/wishlist` (authenticated saved pieces)
- `/about`, `/contact` (real inquiry form persisted to PostgreSQL), `/policies/[slug]` (`shipping`, `returns`, `privacy`, `terms`)

## Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Live Alembic migration | `alembic upgrade head` | **Passed** (`0003_homepage_and_storefront`) |
| Idempotent homepage seed (×2) | `python scripts\seed_homepage.py` | **Passed** (`products_total=11, active=10, sections=14`, 12 active incl. announcement) |
| Schema export | `python scripts\export_schema.py` | **Passed** (`50` tables) |
| Backend unit & live PostgreSQL tests | `pytest` | **Passed** (`19/19` in 7.06s) |
| Backend lint & format | `ruff check app tests scripts` | **Passed** (0 errors, 67 files formatted cleanly) |
| Frontend typecheck | `npm run typecheck` | **Passed** (0 errors) |
| Frontend lint | `npm run lint` | **Passed** (0 errors, 0 warnings) |
| Frontend production build | `npm run build` | **Passed** (20 dynamic routes compiled cleanly, 0 errors) |

## Generated Visual Assets Note
- 6 bespoke monochrome studio photographs were generated and copied to `frontend/public/images/` (`hero-banner.jpg`, `brand-story.jpg`, `cat-tshirts.jpg`, `prod-tee-obsidian.jpg`, `prod-shirt-obsidian.jpg`, `prod-jeans-indigo.jpg`).
- Additional image generation calls hit the image model's weekly quota (`RESOURCE_EXHAUSTED 429`), so category/product variants reuse those 6 cohesive local studio assets until additional photos or Cloudinary uploads are added in the Admin Catalog module.
