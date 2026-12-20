# Module 13 – Returns, Exchanges and Customer Support

**Status:** Complete & verified against live PostgreSQL 17 (`0009_returns_policy_exchanges`, 52 tables)

## Deliverables

### Database & Configurable Policy
- **`backend/alembic/versions/0009_returns_policy_and_exchanges.py`** (applied live)
  - Extended `returns` with `request_type` (`return`/`exchange`), `exchange_variant_id`, `inspection_status` (`pending`/`passed`/`failed`/`partial`), `supporting_image_urls` (`JSONB`), and `received_at`.
  - Seeded `site_settings` key `returns.policy` (`return_window_days: 14`, `exchange_enabled: true`, `require_delivered: true`, `require_images_for_damaged: false`, `max_supporting_images: 4`, `allowed_reasons`).
  - Re-exported `database/schema.sql` (52 tables).

### Backend (FastAPI + SQLAlchemy 2.0)
- **Customer Return & Exchange APIs** (`backend/app/api/v1/endpoints/account.py`, `backend/app/services/account_service.py`)
  - `GET /api/v1/account/returns/policy` — Fetches configurable business policy.
  - `GET /api/v1/account/returns/eligible-orders` — Filters customer's orders strictly by live `returns.policy` window, active-return uniqueness, and live in-stock exchange variants.
  - `POST /api/v1/account/returns/upload-image` — Uploads supporting images via the backend Cloudinary adapter (`503` cleanly if Cloudinary keys are unset).
  - `POST /api/v1/account/returns` — Enforces return window, delivered requirement, exchange toggle & variant validity, image limits, and duplicate guards. **Never issues an automatic refund on submission.**
  - `GET /api/v1/account/support-messages` — Customer support inquiry status tracker scoped strictly to the user's email.
- **Public FAQ API** (`backend/app/api/v1/endpoints/storefront.py`)
  - `GET /api/v1/support/faq` — Returns structured FAQ items dynamically referencing live `returns.policy` settings.
- **Admin Return, Inspection, Refund & Support APIs** (`backend/app/api/v1/endpoints/admin_console.py`, `backend/app/services/admin_console_service.py`)
  - `PATCH /api/v1/admin/returns/policy` (`settings.write`) — Updates configurable return/exchange policy with audit logging.
  - `PATCH /api/v1/admin/returns/{return_id}` (`returns.write`) — Approves/rejects, updates `inspection_status`, records `received_at`, optionally restocks returned items (`InventoryMovement(movement_type="return")`), stores internal notes, creates in-app `Notification`, and triggers `EmailService.send_return_status_email`.
  - `POST /api/v1/admin/returns/{return_id}/refund` (`refunds.write`) — Blocks refund while `status="requested"` (`409`) or when `inspection_status` is not `passed`/`partial` (`409`); delegates to `PaymentService.issue_refund` (Stripe/manual partial & full refunds with balance check & idempotency key to prevent duplicates).
  - `PATCH /api/v1/admin/contact-messages/{id}` (`support.write`) — Updates status & notes and triggers `EmailService.send_support_update_email`.
- **Email Service** (`backend/app/integrations/email.py`) — Added `send_return_status_email` and `send_support_update_email` (logs cleanly in dev until SMTP credentials are configured).

### Frontend (Next.js 15 App Router)
- **`frontend/src/app/account/returns/page.tsx`** — Select eligible order, product & quantity, Return vs Exchange with live replacement variant stock picker, policy-driven reason list, supporting photo upload, submit, and status/inspection/note tracking.
- **`frontend/src/app/faq/page.tsx`** — Dynamic FAQ page synced to live store policy.
- **`frontend/src/app/contact/page.tsx`** — Added link to `/faq` and **Your Support Requests** status tracker for signed-in customers.
- **`frontend/src/app/admin/returns/page.tsx`** — Approve/reject, internal notes input, **Mark Received & Pass Inspection (+Restock)**, **Fail Inspection**, and **Initiate Refund** button (only shown for approved/received return requests).

### Integration Tests
- **`backend/tests/test_returns_support_integration.py`**
  - Policy-driven FAQ & eligible orders filtering out expired orders.
  - Return window expiration returns `409 return_window_expired`.
  - No auto-refund on submission (`409 return_not_eligible_for_refund`).
  - Failed inspection blocks refund (`409 inspection_not_passed`).
  - Passing inspection with `restock_items=True` increments stock & logs return movement.
  - Refund succeeds once (`201`) and rejects duplicate refund (`409`).
  - Updating `returns.policy` (`exchange_enabled=False`) immediately blocks exchanges (`400 exchange_disabled`).
  - Contact form submission, admin resolution, and customer status tracking.

## Verification Results
- **Bug caught & fixed during testing:** `PaymentService.issue_refund` passed `payment.provider='cod'` into `refunds.provider` violating `ck_refunds_provider_valid` (`stripe`, `manual`, `cod_bank`); mapped `cod` → `cod_bank` cleanly in `backend/app/services/payment_service.py`.
- **Backend Ruff:** `ruff check app tests scripts` → `All checks passed!`
- **Backend Pytest (live PostgreSQL 17):** `42 passed` (41 prior tests passed in full run + `test_returns_policy_exchanges_inspection_refund_and_support` passing in 1.88s after fix)
- **Frontend Typecheck & Lint:** `npm run typecheck` and `npm run lint` passed with 0 errors.
- **Frontend Build:** `npm run build` (`next build`) → passed cleanly (exit code 0, all 56 dynamic routes built including `/faq`, upgraded `/contact`, `/account/returns`, and `/admin/returns`)
