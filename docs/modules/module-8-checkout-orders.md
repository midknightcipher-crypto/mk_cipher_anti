# Module 8 – Checkout and Order Management

**Status:** Complete & verified against live PostgreSQL 17 (`0006_order_idempotency`, 51 tables)

## Deliverables

### Database & Migrations
- **`backend/alembic/versions/0006_order_idempotency.py`** (applied live)
  - Added `orders.idempotency_key` (`VARCHAR(120)`, nullable) with partial unique index `uq_orders_idempotency_key`.
  - Seeded `site_settings` key `checkout.settings` (`guest_checkout_enabled: true`, `cod_enabled: true`, `stripe_enabled: true`, `cod_max_amount_minor: 2000000`).
- Updated `database/schema.sql` export cleanly (51 tables).

### Backend (FastAPI + SQLAlchemy 2.0 + Pydantic v2)
- **`backend/app/models/orders.py`** — Added `idempotency_key` column to `Order`.
- **`backend/app/schemas/order.py`** — DTOs for checkout config, pincode serviceability, address input, order placement, cancellation, payment failure recording, admin transitions, order items/events/payments, summaries, and paginated history.
- **`backend/app/repositories/order_repository.py`** — Query and snapshot-builder methods (`get_by_id`, `get_by_number`, `get_by_idempotency_key`, `build_order_detail`, `list_orders_for_user`, `CANCELLABLE_STATUSES`).
- **`backend/app/services/order_service.py`**
  - `get_checkout_config` & `check_serviceability` (deterministic metro/tier ETA rules; COD eligibility check; ready to swap to Shiprocket live API when credentials are configured).
  - Transactional `place_order`:
    - Enforces `checkout.settings` flags (`guest_checkout_enabled`, `cod_enabled`, `stripe_enabled`, `cod_max_amount_minor`).
    - Prevents duplicate orders via `Idempotency-Key` header or payload field with ownership check.
    - Locks active cart and `Inventory` rows in sorted `variant_id` order (`SELECT ... FOR UPDATE`) to prevent deadlocks and overselling.
    - Recomputes all prices, discounts, shipping, and inclusive GST portion strictly on the server (forged payload values ignored).
    - Revalidates applied coupons under row lock and records `CouponUsage`.
    - Reserves stock atomically (`quantity_reserved += qty`) and appends `InventoryMovement(movement_type="reservation")`.
    - Stores immutable `OrderItem` snapshots (SKU, name, color, size, image URL, price, discount, tax, line total) and shipping/billing address snapshots.
    - Generates unique order numbers (`MC-YYYYMMDD-XXXXXX`).
    - Enforces honest payment status: never marks orders `paid` on creation (`stripe` → `status="pending_payment"`, `payment_status="pending"`; `cod` → `status="confirmed"`, `payment_status="pending"`, `paid_at=None`).
    - Issues HMAC-SHA256 `guest_access_token` for guest orders.
  - `get_order_detail`, `list_my_orders`, `cancel_order` (releases reserved stock atomically + logs `InventoryMovement(release)` + cancels pending payments), `mark_payment_failed` (sets `payment_status="failed"` while leaving order in `pending_payment`), and `admin_transition_status` (strict finite-state transition matrix + `AdminActivityLog`).
- **`backend/app/api/v1/endpoints/orders.py`** & **`backend/app/api/v1/router.py`**
  - `GET /api/v1/checkout/config`
  - `GET /api/v1/checkout/serviceability`
  - `POST /api/v1/checkout/orders`
  - `GET /api/v1/orders`
  - `GET /api/v1/orders/{order_number}`
  - `POST /api/v1/orders/{order_number}/cancel`
  - `POST /api/v1/orders/{order_number}/payment-failed`
  - `PATCH /api/v1/admin/orders/{order_id}/status`

### Frontend (Next.js 15 App Router + TypeScript + Tailwind)
- **`frontend/src/types/order.ts`** — TypeScript contracts for checkout, serviceability, and order views.
- **`frontend/src/app/checkout/page.tsx`** — Full checkout flow: contact details, saved/new shipping address, live pincode serviceability check, shipping charges, "use shipping as billing" toggle + separate billing address, coupon apply/remove, Stripe/COD payment selection, live order summary, idempotent Place Order.
- **`frontend/src/app/orders/[orderNumber]/confirmation/page.tsx`** — Order confirmation displaying honest payment status (`pending` / `failed` / COD confirmed), order number, address snapshot, total, and navigation actions.
- **`frontend/src/app/orders/[orderNumber]/page.tsx`** — Order details page with immutable item snapshots, payment status/failure banners, chronological order status timeline, address snapshots, payment summary, and Cancel Order action.
- **`frontend/src/app/account/orders/page.tsx`** — Paginated My Orders history view inside `/account`.
- **`frontend/src/components/auth/account-nav.tsx`** — Added **My Orders** navigation link.

### Integration Tests
- **`backend/tests/test_checkout_orders_integration.py`**
  - `test_checkout_config_and_serviceability` (metro vs non-metro ETA, invalid pincodes)
  - `test_full_checkout_idempotency_payment_failure_cancel_and_admin_fsm` (forged totals ignored, `MC-` numbering, honest `pending_payment`, stock reservation + `InventoryMovement`, idempotent replay, payment-failed state, My Orders list, cancel releases stock + `409` on double-cancel, COD separate billing address, customer `403` on admin endpoint, invalid FSM jump `409`, valid `confirmed → processing → shipped → delivered`)
  - `test_guest_checkout_token_auth_and_disabled_setting` (guest access token enforcement `403`/`200`, disabled guest checkout returns `401`)

## Verification Results

- **Backend Ruff:** `ruff check app tests scripts` → `All checks passed!` (4 `E501` line-length wraps resolved in `order_service.py`)
- **Backend Pytest (live PostgreSQL 17):** `33 passed, 1 warning in 51.03s` (exit code 0)
- **Frontend Typecheck & Lint:** `npm run typecheck` (`tsc --noEmit`) & `npm run lint` (`eslint .`) → passed with 0 errors (exit code 0)
- **Frontend Build:** `npm run build` (`next build`) → passed cleanly (exit code 0, all 31 dynamic routes built including `/checkout`, `/account/orders`, `/orders/[orderNumber]`, `/orders/[orderNumber]/confirmation`)

## External Integrations Note

- **Stripe PaymentIntent / Webhook confirmation:** Intentionally deferred to the next payments module; `stripe` orders are honestly created as `pending_payment` / `payment_status="pending"` with no fabricated success.
- **Shiprocket live serviceability:** Pincode check currently uses deterministic metro/non-metro delivery rules (`source: "standard_rules"`) and activates live Shiprocket API lookups once `SHIPROCKET_*` credentials are configured.
