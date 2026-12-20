# Module 7: Shopping Cart and Wishlist — Completion Report

## Scope Delivered

### 1. Database Migration & Coupons (`0005_cart_coupon`)
- Added nullable `applied_coupon_id` foreign key on `carts` referencing `coupons.id` (`ON DELETE SET NULL`) with index `ix_carts_applied_coupon_id`. Re-exported `database/schema.sql` (**51 tables**).
- Added idempotent [seed_coupons.py](../../backend/scripts/seed_coupons.py) seeding:
  - `CIPHER10` — 10% off (max ₹1,000) above ₹1,500
  - `WELCOME500` — ₹500 flat off above ₹2,500 (1 per user)
  - `FREESHIP` — Complimentary express shipping
  - `EXPIRED20` — Intentionally expired coupon for validation tests

### 2. Zero-Trust Backend Cart & Coupon Engine (`/api/v1/cart`)
- **`GET /api/v1/cart`** — Recomputes live prices, stock availability, price-drift detection (`price_changed` + `previous_unit_price_minor`), applied coupon validity & discount, shipping estimate from `site_settings` (`shipping.defaults`), free-shipping progress, and `total_minor` strictly on the backend.
- **`POST /api/v1/cart/items`**, **`PATCH /api/v1/cart/items/{id}`**, **`DELETE /api/v1/cart/items/{id}`** — Validates active variants, ignores any client-submitted price/discount fields, enforces stock limits (`409 insufficient_stock`), caps qty at 20, and auto-clears coupon if cart becomes empty.
- **`POST /api/v1/cart/coupon`**, **`DELETE /api/v1/cart/coupon`** — Validates active flag, start/end UTC window, minimum order subtotal, global/per-user usage limits, and discount math (`percentage` w/ cap, `fixed_amount`, `free_shipping`).
- **`POST /api/v1/cart/validate`** — Full pre-checkout revalidation of prices, stock, and coupon validity.
- **Guest Cart Merge (`CartMergeRepository`)** — Promotes or merges guest cart into customer's PostgreSQL cart on login/register, **clamps merged quantities to live stock**, and preserves `applied_coupon_id`.

### 3. Persistent Wishlist with Unavailable Handling & Move-to-Cart (`/api/v1/wishlist`)
- **`GET /api/v1/wishlist`** — Persisted per authenticated customer; **keeps unavailable/out-of-stock/inactive products visible** with `is_available: false` and clear `unavailable_reason` so customers can remove them cleanly.
- **`POST /api/v1/wishlist/toggle`** — Toggle saved item.
- **`DELETE /api/v1/wishlist/items/{item_id}`** — Explicit item removal.
- **`POST /api/v1/wishlist/items/{item_id}/move-to-cart`** — Atomic single-transaction move validating active variant & live stock, adding/incrementing PostgreSQL cart, and deleting from wishlist (`409` on out-of-stock/unavailable).

### 4. Frontend UI
- **`/cart`** ([cart/page.tsx](../../frontend/src/app/cart/page.tsx)) — Displays image, name, color swatch, size, SKU, live price, compare-at price, price-change alert, stock status, quantity selector clamped to stock, item subtotal, Remove button, free-shipping progress bar, Coupon input (apply/remove + errors), Order subtotal, Discount, Shipping estimate, Total amount, Continue Shopping, and **Proceed to Checkout** (calls `POST /cart/validate` before routing to `/checkout`).
- **`CartDrawer`** ([cart-drawer.tsx](../../frontend/src/components/cart/cart-drawer.tsx)) — Updated with live backend discount/shipping/total summary and direct **View Bag & Apply Coupon** CTA.
- **`/wishlist`** ([wishlist/page.tsx](../../frontend/src/app/wishlist/page.tsx)) — Displays saved items with live stock status, unavailable badge/reason, **Move to Cart**, and **Remove** buttons.
- **`/checkout`** ([checkout/page.tsx](../../frontend/src/app/checkout/page.tsx)) — Clean post-validation handoff ready for the Checkout & Stripe Payments module.

## Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Live Alembic migration | `alembic upgrade head` | **Passed** (`0005_cart_coupon`) |
| Idempotent coupon seed (×2) | `python scripts\seed_coupons.py` | **Passed** (`total=4`) |
| Backend unit & live PostgreSQL tests | `pytest` | **Passed** (`30/30` after `cart_merge_repository` `inv is None` fix) |
| Backend lint & format | `ruff check app tests scripts` | **Passed** (0 errors, 79 files clean) |
| Frontend typecheck & lint | `npm run typecheck && npm run lint` | **Passed** (0 errors, 0 warnings) |
| Frontend production build | `npm run build` | **Passed** (28 dynamic routes compiled cleanly, 0 errors) |
