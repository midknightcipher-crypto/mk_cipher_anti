# Module 10 – Shiprocket Shipping Integration

**Status:** Complete & verified against live PostgreSQL 17 (`0007_shipment_webhook_events`, 52 tables)

## Deliverables

### Database & Migrations
- **`backend/alembic/versions/0007_shipment_webhook_events.py`** (applied live)
  - Created `shipment_webhook_events` table with unique `(provider, external_event_id)` constraint, `signature_verified`, `processing_status` check constraint, `awb_code`, and JSONB audit payload.
  - Added `ShipmentWebhookEvent` ORM model in `backend/app/models/orders.py` and exported in `backend/app/models/__init__.py`.
  - Re-exported `database/schema.sql` (52 tables) and updated `backend/tests/test_schema.py`.

### Backend (FastAPI + SQLAlchemy 2.0 + httpx)
- **`backend/app/core/config.py`** & **`backend/.env.example`** — Added `SHIPROCKET_BASE_URL`, `SHIPROCKET_PICKUP_POSTCODE`, `SHIPROCKET_DEFAULT_WEIGHT_GRAMS`, `SHIPROCKET_DEFAULT_LENGTH_CM`, `SHIPROCKET_DEFAULT_BREADTH_CM`, `SHIPROCKET_DEFAULT_HEIGHT_CM`, and `SHIPROCKET_TOKEN_TTL_SECONDS` (alongside existing `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_WEBHOOK_TOKEN`, `SHIPROCKET_PICKUP_LOCATION`). All credentials remain strictly server-side.
- **`backend/app/integrations/shiprocket_client.py`**
  - Verified against official Shiprocket External API v2 (`https://apiv2.shiprocket.in/v1/external`).
  - Thread-safe 10-day JWT token cache (`POST /auth/login`) with automatic single refresh on HTTP `401` and exponential retry on transient `429`/`5xx`/network failures (reusing refreshed tokens cleanly).
  - Covers pickup locations (`GET /settings/company/pickup`), courier serviceability & rates (`GET /courier/serviceability/`), adhoc order creation (`POST /orders/create/adhoc`), AWB & courier assignment (`POST /courier/assign/awb`), label generation (`POST /courier/generate/label`), pickup request (`POST /courier/generate/pickup`), tracking (`GET /courier/track/awb/{awb}` & `/track/shipment/{id}`), cancellation (`POST /orders/cancel` & `/orders/cancel/shipment/awbs`), and reverse return orders (`POST /orders/create/return`).
  - Constant-time webhook token verifier (`verify_shiprocket_webhook_token` via `hmac.compare_digest` on `x-api-key`).
- **`backend/app/schemas/shipping.py`** & **`backend/app/services/shipping_service.py`**
  - Public-safe shipping readiness config (`GET /api/v1/shipping/config`) — never leaks credentials or tokens.
  - Honest serviceability fallback (`source="standard_rules"`) when Shiprocket keys are absent, switching automatically to live courier options & rates (`source="shiprocket"`) once configured.
  - Duplicate forward-shipment guard (`409 shipment_already_exists`), double-AWB guard (`409 awb_already_assigned`), and duplicate return-shipment guard (`409 return_shipment_already_exists`).
  - **Integrity rule:** Orders are never marked `delivered` by frontend actions — only via verified Shiprocket tracking sync or authenticated Shiprocket webhooks.
  - Idempotent webhook receiver (`POST /api/v1/webhooks/shiprocket`) storing sanitized events in `shipment_webhook_events` and chronological scans in `shipment_tracking_events`, handling in-transit, out-for-delivery, failed delivery/NDR, RTO, delivered, and cancelled states.
  - Admin NDR logging (`POST /admin/shipments/{id}/failed-delivery`) preserving honest non-delivered status.
- **`backend/app/api/v1/endpoints/shipping.py`** & **`backend/app/api/v1/router.py`**
  - `GET /api/v1/shipping/config`
  - `GET /api/v1/shipping/serviceability`
  - `GET /api/v1/orders/{order_number}/tracking`
  - `POST /api/v1/webhooks/shiprocket`
  - `GET /api/v1/admin/shipments/pickup-locations` (`shipments.read`)
  - `GET /api/v1/admin/shipments` (`shipments.read`)
  - `GET /api/v1/admin/shipments/events` (`shipments.read`)
  - `GET /api/v1/admin/shipments/{id}` (`shipments.read`)
  - `POST /api/v1/admin/shipments` (`shipments.write`)
  - `POST /api/v1/admin/shipments/{id}/awb` (`shipments.write`)
  - `POST /api/v1/admin/shipments/{id}/label` (`shipments.write`)
  - `POST /api/v1/admin/shipments/{id}/pickup` (`shipments.write`)
  - `POST /api/v1/admin/shipments/{id}/track` (`shipments.write`)
  - `POST /api/v1/admin/shipments/{id}/failed-delivery` (`shipments.write`)
  - `POST /api/v1/admin/shipments/{id}/cancel` (`shipments.write`)
  - `POST /api/v1/admin/shipments/returns` (`shipments.write`)

### Frontend (Next.js 15 App Router)
- **`frontend/src/types/shipping.ts`** — TypeScript contracts for Shiprocket config, couriers, shipments, and tracking events.
- **`frontend/src/app/admin/layout.tsx`** — Extended RBAC gate for `shipments.read` and added **Shipments** tab.
- **`frontend/src/app/admin/shipments/page.tsx`** — Shipments dashboard with credential status, Create Shipment form, order/status filters, and table linking to detail view.
- **`frontend/src/app/admin/shipments/[id]/page.tsx`** — Full shipment operations console: assign courier & generate AWB, download/generate shipping label, request pickup, sync tracking, log failed delivery (NDR), cancel shipment, initiate return shipment, and tracking timeline.
- **`frontend/src/app/orders/[orderNumber]/page.tsx`** — Added customer **Track Your Order** section showing courier name, AWB, delivery status badge, live tracking URL, and chronological tracking timeline (including return shipments).

### Integration Tests
- **`backend/tests/test_shiprocket_integration.py`**
  - Token caching, `401` auto-refresh (caught & fixed a bug where `need_refresh` stayed `True` across subsequent `503` retries), transient `503` retry, webhook token guard, unconfigured `503`.
  - Public config secret non-leakage, invalid pincode handling, honest `standard_rules` fallback.
  - Full lifecycle against live PostgreSQL 17 with `httpx.MockTransport`: create shipment + duplicate `409`, assign AWB + double-AWB `409`, label generation, pickup request, NDR logging, invalid webhook `401`, `In Transit` webhook → `shipped`, duplicate webhook replay `duplicate=True`, customer tracking endpoint, `Delivered` webhook → `delivered`, return shipment + duplicate `409`, cancellation, and admin audit endpoints.

## Live Credentials & Approval Requirements

Shiprocket does **not** provide a separate public sandbox host like Stripe's `sk_test_`; live operations require a Shiprocket account with an API user:
1. **API User (`SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`):** Created under Shiprocket Panel → **Settings → API → Configure → Create an API User** (separate from main login).
2. **Webhook Secret (`SHIPROCKET_WEBHOOK_TOKEN`):** Configured in Shiprocket Panel → **Settings → API → Webhooks**, sent as the `x-api-key` header to `https://<api-domain>/api/v1/webhooks/shiprocket`.
3. **Pickup Location & Pincode (`SHIPROCKET_PICKUP_LOCATION`, `SHIPROCKET_PICKUP_POSTCODE`):** Must match a verified pickup address configured inside Shiprocket Panel.
4. **Wallet / KYC Approval:** Generating AWBs, labels, scheduling pickups, and reverse return pickups require Shiprocket KYC verification and positive wallet balance (live carrier charges apply).

## Verification Results
- **Backend Ruff:** `ruff check app tests scripts` → `All checks passed!`
- **Backend Pytest (live PostgreSQL 17):** `39 passed, 1 warning in 37.41s`
- **Frontend Typecheck & Lint:** `npm run typecheck` and `npm run lint` passed with 0 errors.
- **Frontend Build:** `npm run build` (`next build`) → passed cleanly (exit code 0, all 36 dynamic routes built including `/admin/shipments`, `/admin/shipments/[id]`, and customer tracking on `/orders/[orderNumber]`)
