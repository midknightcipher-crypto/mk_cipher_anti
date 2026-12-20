# Module 2: Authentication and Customer Accounts — Completion Report

## Live Database Prerequisite Verified (Module 1 Gate Cleared)
- Executed `alembic upgrade head` against live PostgreSQL 17:
  - `0001_initial_baseline` → `0002_full_48_table_schema` succeeded cleanly.
- Executed `backend/scripts/apply_seed.py` (`database/seed.sql`) **twice** to confirm idempotency:
  - `tables: 48`, `roles: 4`, `permissions: 20`, `role_permissions: 50`, `departments: 4`, `categories: 12`, `sizes: 6`, `colors: 11`, `site_settings: 5`, `homepage_sections: 6` (identical across both runs).
- Verified live `GET /api/v1/health`: HTTP `200`, `status: "ok"`, `database.status: "up"`, `alembic_revision: "0002_full_48_table_schema"`, `table_count: 48`.

## What Was Built

### Backend (`/backend`)
- **Security & Auth Core:**
  - `app/core/security.py`: Argon2id password hashing (`argon2-cffi`), HS256 JWT access tokens (`PyJWT`), cryptographically random opaque tokens hashed with SHA-256 before DB storage.
  - `app/core/rate_limit.py`: Sliding-window rate limiter protecting register/login/forgot-password/resend-verification (`429 rate_limited`).
  - `app/integrations/email.py`: Email abstraction logging verification and password-reset URLs in dev (ready to plug in SMTP/SES/Resend in production).
  - `app/api/deps.py`: `get_auth_context`, `get_current_user`, `require_roles(...)`, and `require_permissions(...)` RBAC dependencies.
- **Endpoints (`/api/v1`):**
  - `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `POST /auth/refresh`
  - `POST /auth/verify-email`, `POST /auth/resend-verification`
  - `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/change-password`
  - `GET /users/me`, `PATCH /users/me`
  - `GET /users/addresses`, `POST /users/addresses`, `PATCH /users/addresses/{id}`, `DELETE /users/addresses/{id}`
- **Guest Cart Merge:**
  - `app/repositories/cart_merge_repository.py`: Atomic merge of active `mc_guest_cart` items into customer's active cart on login/register inside the caller's DB transaction.
- **Security Invariants:**
  - HttpOnly cookies (`mc_access_token` at `/`, `mc_refresh_token` scoped to `/api/v1/auth`).
  - Refresh token rotation with reuse detection that revokes all active user sessions on replay.
  - Non-enumerating `forgot-password` responses.
  - Single-use expiring email verification and password reset tokens.
  - Password reset and password change invalidate existing sessions.
  - Cross-user ownership enforcement on all address endpoints.
  - `dev_token` exposed **only** when `expose_dev_auth_tokens=true` and `environment != "production"`.

### Frontend (`/frontend`)
- **Pages:** `/register`, `/login`, `/forgot-password`, `/reset-password`, `/verify-email`, `/account`, `/account/profile`, `/account/addresses`, `/account/security`.
- **State & Client:**
  - `src/stores/auth-store.ts` (Zustand session cache)
  - `src/lib/api-client.ts` (credentials included, `204` handling, automatic single-retry refresh on `401`)
  - `src/lib/auth-schemas.ts` (Zod schemas matching backend Pydantic rules)
  - `src/components/auth/auth-guard.tsx` & `account-nav.tsx`
  - Dynamic `SiteHeader` displaying Sign In / Register for guests and customer account link when authenticated.

## Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Live Alembic migration | `alembic upgrade head` | **Passed** (`0002_full_48_table_schema`) |
| Idempotent seed (×2) | `python scripts\apply_seed.py` | **Passed** (48 tables, identical row counts on both runs) |
| Live `/api/v1/health` | `GET /api/v1/health` | **Passed** (`200 ok`, `table_count: 48`) |
| Backend unit & live PostgreSQL integration tests | `pytest` | **Passed** (15/15 in 3.67s) |
| Backend formatting & lint | `ruff check app tests scripts` | **Passed** (0 errors) |
| Frontend typecheck | `npm run typecheck` | **Passed** (0 errors) |
| Frontend lint | `npm run lint` | **Passed** (0 errors, 0 warnings) |
| Frontend production build | `npm run build` | **Passed** (14/14 static pages compiled cleanly) |

## Next Step Notes
- Notice in production you must set a strong random `JWT_SECRET_KEY` (≥ 32 chars), `COOKIE_SECURE=true`, and wire a real SMTP/transactional email provider into `app/integrations/email.py`.
- In multi-node production deployments, swap `SlidingWindowRateLimiter` (`app/core/rate_limit.py`) to Redis.
- Ready for **Module 3** (Catalog, Admin Product Management & Cloudinary Integration) whenever you give the go-ahead.
