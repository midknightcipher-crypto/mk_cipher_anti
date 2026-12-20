# Module 11 – Customer Account and Engagement

**Status:** Complete & verified against live PostgreSQL 17 (zero migration required; uses existing `users`, `addresses`, `orders`, `shipments`, `wishlists`, `recently_viewed_products`, `reviews`, `returns`, `return_items`, and `notifications` tables)

## Deliverables

### Backend (FastAPI + SQLAlchemy 2.0)
- **`backend/app/schemas/account.py`** — DTOs for dashboard summary, customer reviews, return requests & line items, and notifications.
- **`backend/app/services/account_service.py`**
  - `get_summary` — Live counts for total/active orders, wishlist items, addresses, reviews, return requests, unread notifications, and recently viewed products.
  - `list_my_reviews` & `delete_my_review` — Scoped strictly to `user_id` (`403` on cross-user access), includes `is_verified_purchase` and moderation status.
  - `list_my_returns` & `create_return_request` — Enforces ownership (`403`), delivered-order eligibility (`409`), duplicate active return protection (`409`), line-item quantity validation, creates `ReturnRequest` + `ReturnItem` rows, and logs an in-app `Notification`.
  - `list_notifications`, `set_notification_read`, & `mark_all_notifications_read` — Scoped strictly to `user_id` (`403` on cross-user mutation), supports `unread_only` filter and read/unread toggling.
- **`backend/app/api/v1/endpoints/account.py`** & **`backend/app/api/v1/router.py`**
  - `GET /api/v1/account/summary`
  - `GET /api/v1/account/reviews`
  - `DELETE /api/v1/account/reviews/{review_id}`
  - `GET /api/v1/account/returns`
  - `POST /api/v1/account/returns`
  - `GET /api/v1/account/notifications`
  - `PATCH /api/v1/account/notifications/{notification_id}/read`
  - `POST /api/v1/account/notifications/read-all`

### Frontend (Next.js 15 App Router — All 12 Account Pages)
1. **My Account Dashboard** (`/account`) — Live summary stat cards and email verification banner ([page.tsx](../../frontend/src/app/account/page.tsx)).
2. **My Orders** (`/account/orders`) — Paginated order history (Module 8).
3. **Order Details** (`/orders/[orderNumber]`) — Full snapshot, cancel, Pay/Retry Stripe, and tracking section (Modules 8–10).
4. **Track Order** (`/account/track`) — Order number lookup or one-click selector showing courier, AWB, delivery status, live link, and tracking timeline.
5. **My Wishlist** (`/account/wishlist`) — Account-integrated wishlist with Move to Bag & Remove (mirrors `/wishlist`).
6. **My Addresses** (`/account/addresses`) — Address book CRUD with default toggles (Module 2).
7. **Edit Profile** (`/account/profile`) — Profile details editor (Module 2).
8. **Change Password** (`/account/security`) — Password update & session rotation (Module 2).
9. **Recently Viewed Products** (`/account/recently-viewed`) — Customer browsing history from `GET /api/v1/recently-viewed`.
10. **My Reviews** (`/account/reviews`) — Lists reviews with verified-purchase badge, status, and delete action.
11. **Return Requests** (`/account/returns`) — Submit return requests for delivered orders and track statuses/notes.
12. **Notifications** (`/account/notifications`) — Unread filter, read/unread toggle, and Mark All Read.
- Updated **`frontend/src/components/auth/account-nav.tsx`** with links to all account sections.
- Added **`frontend/src/types/account.ts`**.

### Integration Tests
- **`backend/tests/test_account_engagement_integration.py`**
  - Unauthenticated `401` guards on `/account/*`.
  - Verified-purchase review submission (`is_verified_purchase=True`), listing, cross-user `403`, and owner delete (`204`).
  - Return request non-delivered `409`, delivered `201` with `ReturnItem` & `Notification`, duplicate `409`, cross-user `403`.
  - Notification unread counts, read/unread toggle, cross-user `403`, `read-all`, and `unread_only` filter.
  - Dashboard summary counts accuracy.

## Verification Results
- **Backend Ruff:** `ruff check app tests scripts` → `All checks passed!`
- **Backend Pytest (live PostgreSQL 17):** `40 passed` (39 prior tests + `test_account_engagement_isolation_reviews_returns_and_notifications` passing in 5.13s)
- **Frontend Typecheck & Lint:** `npm run typecheck` (`tsc --noEmit`) & `npm run lint` (`eslint .`) → passed with 0 errors (exit code 0)
- **Frontend Build:** `npm run build` (`next build`) → passed cleanly (exit code 0, all 42 dynamic routes built including all `/account/*` engagement pages)
