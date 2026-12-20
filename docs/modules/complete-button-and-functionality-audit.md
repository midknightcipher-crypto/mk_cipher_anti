# Complete Website Button & Functionality Audit — MIDKNIGHT CIPHER

**Date:** 2026-12-20  
**Scope:** End-to-end source code audit, Playwright live browser workflow audit (Desktop `1440×900` + Mobile `390×844`), and Pytest backend integration verification across every storefront, customer account, public content, checkout, and admin console route.

---

## 1. Executive Summary

| Verification Suite | Command / Runner | Result |
| --- | --- | --- |
| **Backend Pytest Suite** | `.venv\Scripts\pytest.exe -q` | **44 passed**, 0 failed (1 Starlette deprecation warning) |
| **Backend Static Analysis** | `.venv\Scripts\ruff.exe check app tests scripts/pw_audit_fixture.py` | **All checks passed** |
| **Frontend TypeScript Check** | `npm run typecheck` | **0 errors** |
| **Frontend Production Build** | `npm run build` | **60 routes compiled cleanly** |
| **Playwright E2E Browser Audit** | `npx playwright test` (system Chrome, headless) | **7 / 7 test suites passed** (0 page errors, 0 unexpected 4xx/5xx, 0 broken images) |
| **Static Placeholder Scan** | Source inspection across `frontend/src` | **0** `href="#"`, **0** `href=""`, **0** `onClick={() => {}}`, **0** `alert('Coming soon')`, **0** `console.log` placeholders |

---

## 2. Issues Found & Fixed During Audit

### A. Source Code & UX Defects Fixed
1. **Checkout Coupon Enter-Key Bug** — `frontend/src/app/checkout/page.tsx`
   - **Problem:** Pressing `Enter` inside the coupon code input submitted the entire checkout `<form>` (`handlePlaceOrder`) instead of applying the coupon.
   - **Fix:** Refactored `handleApplyCoupon` to run standalone and added `onKeyDown` intercept for `Enter` with `e.preventDefault()`, plus `aria-label="Coupon code"`. Verified live in Playwright Test 6 (`CIPHER10` applies and stays on `/checkout`).
2. **Cart Drawer Direct Checkout Button** — `frontend/src/components/cart/cart-drawer.tsx`
   - **Problem:** The slide-over Cart Drawer only linked to `/cart` and `/collections/new-arrivals` without a direct checkout action.
   - **Fix:** Added a primary **Proceed to Checkout** link to `/checkout` above **View Bag & Apply Coupon**. Verified live in Playwright Tests 3 & 6.
3. **Missing `try/catch`, Busy Locks & Status Feedback on Admin Mutations**
   - `frontend/src/app/admin/collections/page.tsx` (`toggleActive`, `handleCreate`) — added `try/catch`, `busyId` button disable, and inline success/error messages.
   - `frontend/src/app/admin/coupons/page.tsx` (`toggle`, `handleCreate`) — added `try/catch`, `busyId` button disable, and inline success/error messages.
   - `frontend/src/app/admin/content/page.tsx` (`toggleSection`, `deleteBanner`, `addBanner`, `load`) — added `try/catch`, `busyId` disable, inline success/error messages, and surfaced fetch errors instead of swallowing them silently.
   - `frontend/src/app/admin/reviews/page.tsx` (`moderate`) — added `try/catch`, `busyId` disable, and inline success/error messages.
   - `frontend/src/app/admin/support/page.tsx` (`setMsgStatus`, `toggleSub`) — added `try/catch`, `busyId` disable, and inline success/error messages.
   - `frontend/src/app/admin/inventory/page.tsx` (`adjust`) — added inline success feedback and disabled `Apply` button when delta is empty or `0`.
   - `frontend/src/app/admin/products/[id]/page.tsx` (`handleSetPrimaryImage`, `handleDeleteImage`) — cleared stale banners and added inline success feedback on image primary/remove actions.

### B. Live Playwright Audit Defects Caught & Fixed
4. **Mobile Horizontal Overflow (`scrollWidth: 620px` on `390px` viewport)** — `frontend/src/app/categories/[slug]/loading.tsx`
   - **Problem:** During client-side navigation from `/` mobile menu to `/categories/t-shirts`, the circular subcategory skeleton strip rendered 6 × 80px items with `gap-6` and no `overflow-x-hidden`, causing transient horizontal overflow (`620px > 390px`).
   - **Fix:** Added `overflow-hidden` on the skeleton section wrapper, `overflow-x-hidden` on the flex container, and `shrink-0` on each skeleton item. Verified zero overflow in Playwright Test 5.
5. **Size Guide Modal Missing `Escape` Dismissal & Duplicate Accessible Label** — `frontend/src/components/catalog/product-detail-client.tsx`
   - **Problem:** Pressing `Escape` did not close the Size Guide modal, background scroll was not locked, and the full-screen backdrop button shared a conflicting `aria-label="Close size guide"` pattern.
   - **Fix:** Added `useEffect` listening for `Escape` + `document.body.style.overflow = "hidden"` when open, and updated backdrop `aria-label` to `"Dismiss size guide"`. Verified live in Playwright Test 3.
6. **Nested `<main>` Landmark in Admin Layout** — `frontend/src/app/admin/layout.tsx`
   - **Problem:** `RootLayout` already wraps page content in `<main id="main-content">`, and `AdminLayout` rendered a second `<main>` inside it, violating single-landmark HTML/ARIA semantics (flagged by Playwright strict locator resolution).
   - **Fix:** Replaced inner `<main>` with `<section aria-label="Admin content">`. Verified live in Playwright Test 7.
7. **Test Fixture Cleanup Table Name** — `backend/scripts/pw_audit_fixture.py`
   - **Problem:** Referenced `product_reviews` instead of the live PostgreSQL table name `reviews`.
   - **Fix:** Updated to `reviews` and confirmed clean deletion of all temporary test records for both `pwaudit01` and `pwaudit02`.

---

## 3. Routes & Interactive Workflows Verified Live in Playwright

Config: [`frontend/playwright.config.ts`](../../frontend/playwright.config.ts)  
Spec: [`frontend/tests/e2e/full-audit.spec.ts`](../../frontend/tests/e2e/full-audit.spec.ts)  
Fixture helper: [`backend/scripts/pw_audit_fixture.py`](../../backend/scripts/pw_audit_fixture.py)

1. **Homepage, Header, Search Overlay, Newsletter & Footer (Desktop `1440×900`) — PASS (3.1s)**
   - Brand logo, hero heading, image integrity (`naturalWidth > 0`).
   - Newsletter invalid-email inline error + valid subscription status banner (`POST /newsletter/subscribe`).
   - All footer `<a>` links checked for non-empty, non-`#` real destinations.
   - Search overlay open, input typing, live debounced suggestions, `Clear` button, submit navigation to `/search?q=Cipher`.
2. **Dynamic Categories, Subcategories, Filters, Sorting & Search Discovery — PASS (4.8s)**
   - `/categories` and `/categories/t-shirts` image and heading checks.
   - Circular subcategory button updates URL (`?subcategory=...`), sort dropdown preserves subcategory (`?sort_by=price_asc`), **All** button resets URL.
   - Filter Drawer opens and dismisses cleanly.
   - `/search?q=zzznomatch9999` renders empty state; **Clear Search & Filters** resets to `/search`.
3. **Product Details, Gallery, Variants, Size Guide, Cart Drawer & Cart Page — PASS (2.8s)**
   - `/products/cipher-heavyweight-boxy-tee-obsidian` gallery thumbnail switching, image integrity.
   - Size Guide modal opens and closes cleanly on `Escape`.
   - Quantity increment/decrement controls.
   - **Add to Bag** opens Cart Drawer with **Proceed to Checkout** link.
   - `/cart` invalid coupon shows inline error, valid `CIPHER10` applies and displays remove button, remove coupon works, item removal empties guest cart cleanly.
4. **Public Content, Policies, FAQ, Contact, Track Order & 404 — PASS (10.1s)**
   - Verified headings on `/about`, `/faq`, `/size-guide`, `/policies/{shipping,returns,privacy,terms,cancellation}`, and `/status`.
   - `/contact` form validation & live submission (`POST /contact`).
   - `/track-order` invalid order number displays clean error state.
   - `/nonexistent-audit-404` renders branded 404 page.
5. **Mobile Responsiveness (`390×844`) & Mobile Menu — PASS (2.3s)**
   - Zero horizontal overflow on `/` and after client-side menu navigation to `/categories/t-shirts`.
   - Mobile hamburger menu toggle, navigation links, and mobile Filter Drawer open cleanly.
6. **Customer Auth, All Account Views, Checkout (Coupon Enter Key) & Order Cancel — PASS (16.1s)**
   - `/login` redirects into authenticated session.
   - Visited `/account`, `/account/orders`, `/account/track`, `/account/wishlist`, `/account/recently-viewed`, `/account/reviews`, `/account/returns`, `/account/notifications`, `/account/addresses`, `/account/profile`, `/account/security`.
   - Created saved address on `/account/addresses` and verified persistence.
   - Added product, navigated via Cart Drawer **Proceed to Checkout** to `/checkout`.
   - Verified pincode serviceability check.
   - Pressed `Enter` inside coupon field with `CIPHER10`: applied coupon **without** submitting checkout form.
   - Selected COD and clicked **Place Order** → redirected to `/orders/MC-.../confirmation`.
   - Navigated to Order Detail and executed **Cancel Order** with confirmation dialog → status updated to `cancelled`.
7. **Admin Dashboard & All 16 Console Routes + Live Mutation Feedback — PASS (20.8s)**
   - Authenticated as temporary `super_admin`; verified analytics KPIs (`Total Paid Sales`) and all 15 sub-routes (`/admin/{products,collections,taxonomy,inventory,orders,payments,shipments,customers,coupons,content,reviews,returns,support,activity-logs,roles}`).
   - **Collections:** Created collection + archived → verified inline confirmation banners.
   - **Coupons:** Created coupon + disabled → verified inline confirmation banners.
   - **Content:** Created banner + deleted → verified inline confirmation banners.
   - **Support:** Located Playwright-submitted contact message and marked `resolved` → verified inline confirmation banner.

---

## 4. Items Intentionally Blocked on External Credentials (Not Faked)

The following integrations are fully implemented and covered by backend Pytest mock/contract tests, and **honestly return HTTP `503`** until live credentials are added to `backend/.env`:

| Integration | Required Env Variables | Status Without Keys |
| --- | --- | --- |
| **Stripe Payments** | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` | Payment endpoints return `503`; checkout displays "Keys Not Set" badge. |
| **Shiprocket Shipping** | `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD`, `SHIPROCKET_WEBHOOK_SECRET` | Admin shipping console displays "Credentials Not Set"; shipment API actions fail cleanly. |
| **Cloudinary Media Uploads** | `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Admin product image uploader displays "Cloudinary Env Keys Pending". |

---

## 5. Known Minor Notes (Non-Blocking)

- `frontend/src/app/admin/content/page.tsx` currently renders `site_settings` as formatted read-only JSON (`<pre>`), while `PATCH /api/v1/admin/homepage/settings/{key}` exists in the backend.
- `frontend/src/app/admin/roles/page.tsx` renders the RBAC role/permission matrix as read-only; staff role assignment API (`PUT /api/v1/admin/users/{user_id}/roles`) is covered by backend tests.
- Unauthenticated page loads emit one expected `GET /api/v1/users/me` `401` probe from `useAuthStore.fetchMe()` to detect an active HttpOnly cookie session.
- All temporary Playwright users, orders, carts, collections, coupons, banners, contact messages, newsletter subscribers, and admin activity logs (`pwaudit01`, `pwaudit02`) were deleted from PostgreSQL after verification. Both temporary dev/prod server daemons were stopped cleanly.
