# Module 9 – Stripe Payment Integration

**Status:** Complete & verified against live PostgreSQL 17 (zero migration required; uses existing `payments`, `payment_events`, and `refunds` tables)

## Deliverables

### Backend (FastAPI + SQLAlchemy 2.0 + httpx)
- **`backend/app/core/config.py`** — Added `stripe_publishable_key`, `stripe_webhook_tolerance_seconds`, `stripe_inr_enabled`, and `stripe_api_version` alongside `stripe_secret_key` and `stripe_webhook_secret`.
- **`backend/.env.example`** & **`frontend/.env.example`** — Updated with clear test-mode variable documentation (no real secrets stored).
- **`backend/app/integrations/stripe_client.py`**
  - REST API v1 client using `httpx` with pluggable `transport` for testability and explicit `Idempotency-Key` headers on mutating calls.
  - Supports **Checkout Sessions** (`POST /v1/checkout/sessions`), **PaymentIntents** (`POST /v1/payment_intents`), **Session Retrieval** (`GET /v1/checkout/sessions/{id}`), and **Refunds** (`POST /v1/refunds`).
  - Strict `INR` currency guard: rejects `INR` with `400 currency_not_enabled` when `STRIPE_INR_ENABLED=false`.
  - Unconfigured guard: returns `503 stripe_not_configured` when credentials are absent (never fakes payment sessions or marks orders paid).
  - Exact Stripe-Signature HMAC-SHA256 verifier (`verify_stripe_webhook_signature`) supporting timestamp tolerance checks, multi-`v1` secret rotation, and constant-time comparison (`hmac.compare_digest`).
- **`backend/app/schemas/payment.py`** — Public-safe payment config DTO (never leaks secret keys), session/intent creation, verify, cancel, webhook ack, refund, and admin audit DTOs.
- **`backend/app/schemas/order.py`** & **`backend/app/repositories/order_repository.py`** — Surfaced non-sensitive Stripe references (`provider_payment_intent_id`, `provider_charge_id`, `payment_method_type`) on order payment attempts.
- **`backend/app/services/payment_service.py`**
  - Uses authoritative PostgreSQL `order.total_minor` & `order.currency` (never trusts frontend amounts or confirmation flags).
  - Reuses active open Checkout Sessions to avoid duplicates; on retry after `failed`/`cancelled`, creates a **new** `Payment` attempt row preserving immutable history.
  - Verified idempotent webhook receiver (`payment_events` unique `(provider, external_event_id)` + `IntegrityError` handling).
  - Recursive card/secret key scrubbing (`_sanitize_payload`) before storing `payment_events.payload_json` or returning admin metadata.
  - Amount & currency verification before marking any order `paid`.
  - Handles `checkout.session.completed` (paid & unpaid), `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed`, `checkout.session.expired`, `payment_intent.succeeded`, `payment_intent.processing`, `payment_intent.payment_failed`, `payment_intent.canceled`, and `charge.refunded`.
  - Atomic inventory commitment on verified payment success (`quantity_on_hand -= qty`, `quantity_reserved -= qty`, `InventoryMovement(reference_type="order_sale")`), guarded idempotently so duplicate webhooks never double-deduct stock.
  - Full & partial Stripe refunds (`refunds.write` RBAC), preventing over-refunding (`400 refund_exceeds_balance`), syncing `Refund`, `Payment`, `Order`, `OrderStatusHistory`, and `AdminActivityLog`.
- **`backend/app/api/v1/endpoints/payments.py`** & **`backend/app/api/v1/router.py`**
  - `GET /api/v1/payments/config`
  - `POST /api/v1/payments/stripe/session`
  - `GET /api/v1/payments/orders/{order_number}/verify`
  - `POST /api/v1/payments/orders/{order_number}/cancel-checkout`
  - `POST /api/v1/webhooks/stripe`
  - `POST /api/v1/admin/orders/{order_id}/refunds` (`refunds.write`)
  - `GET /api/v1/admin/payments` (`payments.read`)
  - `GET /api/v1/admin/payments/events` (`payments.read`)

### Frontend (Next.js 15 App Router)
- **`frontend/src/types/order.ts`** — Added Stripe config, session, verification, and payment reference types.
- **`frontend/src/app/checkout/page.tsx`** — Shows live Stripe mode badge (`Test Mode` / `Keys Not Set`), INR availability notice, processing state (`Creating Order...` → `Launching Stripe Checkout...`), redirects to hosted Stripe Checkout URL, or routes honestly to `/payment/failed` if Stripe is unconfigured/errors.
- **`frontend/src/app/orders/[orderNumber]/payment/success/page.tsx`** — Authoritative backend verification with brief processing poll, honest pending webhook notice, and manual re-check button.
- **`frontend/src/app/orders/[orderNumber]/payment/failed/page.tsx`** — Failure state with **Retry Payment with Stripe** button.
- **`frontend/src/app/orders/[orderNumber]/payment/cancelled/page.tsx`** — Calls `/cancel-checkout` on mount to mark abandoned attempt `cancelled` while keeping order retryable with **Retry Payment with Stripe**.
- **`frontend/src/app/orders/[orderNumber]/page.tsx`** — Added **Pay with Stripe / Retry Payment** action and **Payment Attempts** panel displaying Stripe PaymentIntent/Charge references and failure messages.
- **`frontend/src/app/orders/[orderNumber]/confirmation/page.tsx`** — Added **Complete / Retry Payment with Stripe** button for `pending_payment` orders.

### Tests
- **`backend/tests/test_stripe_payments_integration.py`**
  - Signature verification (valid, tampered, wrong secret, expired timestamp, malformed header), unconfigured `503`, disabled INR `400`.
  - Public `/payments/config` secret non-leakage check.
  - Full lifecycle against live PostgreSQL 17 with `httpx.MockTransport`: session creation & reuse, invalid signature `400`, amount mismatch rejection, failed payment webhook, retry creating new attempt, cancelled return, processing state, verified success committing inventory once, card-field scrubbing in `payment_events`, duplicate webhook replay returning `duplicate=True` without double-deducting stock, customer `403` on refund/admin endpoints, partial refund, over-refund rejection, full refund → `refunded`, and admin audit endpoints.

## Required Credentials Before Enabling Live Payments

| Variable | Location | Test Mode Example | Live Mode Requirement |
| --- | --- | --- | --- |
| `STRIPE_SECRET_KEY` | `backend/.env` ONLY | `sk_test_...` | `sk_live_...` (or restricted `rk_live_...` key with Checkout, PaymentIntents, Refunds) |
| `STRIPE_WEBHOOK_SECRET` | `backend/.env` ONLY | `whsec_...` (from Stripe CLI or test webhook endpoint) | `whsec_...` from your live HTTPS webhook endpoint `https://<api-domain>/api/v1/webhooks/stripe` |
| `STRIPE_PUBLISHABLE_KEY` | `backend/.env` (optional) | `pk_test_...` | `pk_live_...` |
| `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` | `frontend/.env.local` | `pk_test_...` | `pk_live_...` (safe for browser; **never** put `sk_` keys here) |
| `STRIPE_INR_ENABLED` | `backend/.env` | `true` (if INR enabled on account) | Verify INR is enabled under Stripe India / Account Settings before going live |
| `FRONTEND_URL` | `backend/.env` | `http://localhost:3000` | Production HTTPS storefront URL for `success_url` / `cancel_url` |

**Webhook events to subscribe in Stripe Dashboard:**
- `checkout.session.completed`
- `checkout.session.async_payment_succeeded`
- `checkout.session.async_payment_failed`
- `checkout.session.expired`
- `payment_intent.succeeded`
- `payment_intent.processing`
- `payment_intent.payment_failed`
- `payment_intent.canceled`
- `charge.refunded`

## Verification Results
- **Backend Ruff:** `ruff check app tests scripts` → `All checks passed!`
- **Backend Pytest (live PostgreSQL 17):** `36 passed, 1 warning in 59.28s`
- **Frontend Typecheck & Lint:** `npm run typecheck` and `npm run lint` passed with 0 errors.
- **Frontend Build:** `npm run build` (`next build`) → passed cleanly (exit code 0, all 34 dynamic routes built including `/orders/[orderNumber]/payment/success`, `/orders/[orderNumber]/payment/failed`, `/orders/[orderNumber]/payment/cancelled`)
