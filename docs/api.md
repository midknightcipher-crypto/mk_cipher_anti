# API Conventions

Base path: `/api/v1`

## Response & Error Envelope

Every response includes an `X-Request-ID` header for tracing.

Errors return a consistent JSON structure:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": []
  },
  "request_id": "uuid-or-trace-id"
}
```

## Pagination Convention (used from Module 1+)

List endpoints accept `page` (1-indexed) and `page_size` (capped at 100) and return:

```json
{
  "items": [],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total_items": 0,
    "total_pages": 0
  }
}
```

## Module 0 Endpoints

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Service liveness + PostgreSQL readiness, revision & table count | Public |

## Module 2 Endpoints (Auth & Customer Accounts)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Create customer account, assign `customer` role, set HttpOnly cookies, merge guest cart | Public |
| `POST` | `/api/v1/auth/login` | Sign in (rate limited), set HttpOnly cookies, merge guest cart | Public |
| `POST` | `/api/v1/auth/logout` | Revoke current refresh session & clear cookies | Public/Cookie |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token & reissue access cookie (reuse revokes all user sessions) | Refresh Cookie |
| `POST` | `/api/v1/auth/verify-email` | Verify email with single-use expiring token | Public |
| `POST` | `/api/v1/auth/resend-verification` | Resend email verification link (rate limited) | Authenticated |
| `POST` | `/api/v1/auth/forgot-password` | Request single-use reset token (non-enumerating, rate limited) | Public |
| `POST` | `/api/v1/auth/reset-password` | Reset password with token & revoke all sessions | Public |
| `POST` | `/api/v1/auth/change-password` | Change password & rotate session cookies | Authenticated |
| `GET` | `/api/v1/users/me` | Fetch profile, roles & permissions | Authenticated |
| `PATCH` | `/api/v1/users/me` | Update first name, last name, phone | Authenticated |
| `GET` | `/api/v1/users/addresses` | List customer's saved addresses | Authenticated |
| `POST` | `/api/v1/users/addresses` | Create saved address (handles default shipping/billing exclusivity) | Authenticated |
| `PATCH` | `/api/v1/users/addresses/{id}` | Update owned address | Authenticated |
| `DELETE` | `/api/v1/users/addresses/{id}` | Delete owned address (promotes remaining default if needed) | Authenticated |

## Module 3 Endpoints (Homepage, Storefront, Cart, Wishlist & Admin Controls)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/storefront/chrome` | Announcement bar, nav categories, footer & social links | Public |
| `GET` | `/api/v1/storefront/homepage` | Ordered active homepage sections hydrated with live DB data | Public / Optional Auth |
| `GET` | `/api/v1/categories` | Active top-level categories with nested subcategories & live counts | Public |
| `GET` | `/api/v1/categories/{slug}` | Single category/subcategory detail, children & live filter facets | Public |
| `GET` | `/api/v1/collections` | Active featured collections with live counts | Public |
| `GET` | `/api/v1/products` | Filter by `category`, `subcategory` (parent-validated), `collection`, `q`, `size`, `color`, `product_type`, `min_price`, `max_price`, `sort_by`, `page`, `limit` | Public |
| `GET` | `/api/v1/products/{slug}` | Active product detail, gallery, variants & related items | Public |
| `POST` | `/api/v1/recently-viewed` | Record browsing history (`user_id` or `mc_visitor_id` cookie) | Public / Optional Auth |
| `GET` | `/api/v1/cart` | Fetch active guest or customer shopping bag | Public / Optional Auth |
| `POST` | `/api/v1/cart/items` | Add variant to bag (validates live stock) | Public / Optional Auth |
| `PATCH` | `/api/v1/cart/items/{id}` | Update bag item quantity (clamped to live stock) | Public / Optional Auth |
| `DELETE` | `/api/v1/cart/items/{id}` | Remove item from bag | Public / Optional Auth |
| `GET` | `/api/v1/wishlist` | Fetch signed-in customer's saved items | Authenticated |
| `POST` | `/api/v1/wishlist/toggle` | Add/remove product in customer's wishlist | Authenticated |
| `POST` | `/api/v1/newsletter/subscribe` | Idempotent, rate-limited newsletter subscription | Public |
| `POST` | `/api/v1/contact` | Persist customer support inquiry | Public |
| `GET` | `/api/v1/admin/homepage/sections` | List all homepage sections (active + inactive) | `content.write` |
| `PATCH` | `/api/v1/admin/homepage/sections/{id}` | Reorder, toggle, or edit homepage section config | `content.write` |
| `PATCH` | `/api/v1/admin/homepage/banners/{id}` | Edit banner copy, CTA label/URL, or status | `content.write` |
| `PATCH` | `/api/v1/admin/homepage/settings/{key}` | Update storefront announcement/footer/contact settings | `settings.write` |

## Module 5 Endpoints (Product Management, Reviews & Cloudinary Media)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/products/{slug}/reviews` | Approved reviews + viewer's own pending review | Public / Optional Auth |
| `POST` | `/api/v1/products/{slug}/reviews` | Submit customer review (verified purchase auto-detected) | Authenticated |
| `GET` | `/api/v1/recently-viewed` | Fetch customer/guest browsing history | Public / Optional Auth |
| `GET` | `/api/v1/admin/media/status` | Check Cloudinary credential readiness | `catalog.read` |
| `GET` | `/api/v1/admin/products` | List draft/active/archived products | `catalog.read` |
| `POST` | `/api/v1/admin/products` | Create product | `catalog.write` |
| `GET` | `/api/v1/admin/products/{id}` | Full admin product detail with images & variants | `catalog.read` |
| `PATCH` | `/api/v1/admin/products/{id}` | Update details, pricing, category, status, SEO | `catalog.write` |
| `DELETE` | `/api/v1/admin/products/{id}` | Safe soft-archive preserving historical orders | `catalog.write` |
| `POST` | `/api/v1/admin/products/{id}/variants` | Add size/color variant + initial stock | `catalog.write` |
| `PATCH` | `/api/v1/admin/products/{id}/variants/{vid}` | Update SKU, price override, or stock (logged) | `catalog.write` |
| `DELETE` | `/api/v1/admin/products/{id}/variants/{vid}` | Remove or deactivate variant safely | `catalog.write` |
| `POST` | `/api/v1/admin/products/{id}/images` | Multipart upload to Cloudinary via backend | `media.write` |
| `PATCH` | `/api/v1/admin/products/{id}/images/{iid}` | Set primary image, color link, sort order | `media.write` |
| `DELETE` | `/api/v1/admin/products/{id}/images/{iid}` | Remove image & destroy Cloudinary asset | `media.write` |
| `GET/POST/PATCH` | `/api/v1/admin/categories` | Manage categories & subcategories | `catalog.read`/`write` |
| `GET/POST` | `/api/v1/admin/sizes`, `/colors`, `/tags` | Manage catalog taxonomy | `catalog.read`/`write` |
| `PATCH` | `/api/v1/admin/reviews/{id}` | Approve/reject customer review | `reviews.moderate` |

## Module 6 Endpoints (Search, Filtering & Sorting)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/products` | Full discovery query (`q` by name/SKU/category/desc, `category`, `subcategory`, `size`, `color`, `product_type`, `fit`, `pattern`, `availability`, `min_price`, `max_price`, `sort_by`: `newest`/`price_asc`/`price_desc`/`popularity`/`best_selling`/`rating`, `page`, `limit`) | Public |
| `GET` | `/api/v1/search/suggestions` | Autocomplete products, SKUs, categories & popular terms | Public |
| `GET` | `/api/v1/search/recent` | Fetch recent searches for user or `mc_visitor_id` cookie | Public / Optional Auth |
| `POST` | `/api/v1/search/recent` | Record search query in history | Public / Optional Auth |
| `DELETE` | `/api/v1/search/recent` | Remove one (`?q=...`) or clear all recent searches | Public / Optional Auth |

## Module 7 Endpoints (Shopping Cart, Coupons & Wishlist)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/cart` | Recompute live prices, stock, coupon discount, shipping & total | Public / Optional Auth |
| `POST` | `/api/v1/cart/coupon` | Validate & apply promo code strictly on backend | Public / Optional Auth |
| `DELETE` | `/api/v1/cart/coupon` | Remove applied coupon | Public / Optional Auth |
| `POST` | `/api/v1/cart/validate` | Revalidate live prices, stock & coupon before checkout | Public / Optional Auth |
| `DELETE` | `/api/v1/wishlist/items/{id}` | Explicitly remove saved wishlist item | Authenticated |
| `POST` | `/api/v1/wishlist/items/{id}/move-to-cart` | Atomically validate stock, add to cart & remove from wishlist | Authenticated |

## Module 8 Endpoints (Checkout & Order Management)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/checkout/config` | Checkout feature flags (`guest_checkout`, `cod`, `stripe`, limits, shipping rules) | Public |
| `GET` | `/api/v1/checkout/serviceability` | Pincode serviceability check, ETA window, COD eligibility & shipping fee | Public / Optional Auth |
| `POST` | `/api/v1/checkout/orders` | Transactional order creation with idempotency, server pricing, coupon lock, stock reservation & snapshots (`pending_payment`/`confirmed`, never falsely `paid`) | Public / Optional Auth (flag-gated) |
| `GET` | `/api/v1/orders` | Paginated order history for signed-in customer | Authenticated |
| `GET` | `/api/v1/orders/{order_number}` | Order details, snapshots, payments & chronological status timeline | Owner / Guest `?token=` / `orders.read` |
| `POST` | `/api/v1/orders/{order_number}/cancel` | Cancel eligible order & atomically release reserved inventory | Owner / Guest `?token=` / `orders.read` |
| `POST` | `/api/v1/orders/{order_number}/payment-failed` | Record payment failure while keeping order `pending_payment` | Owner / Guest `?token=` |
| `PATCH` | `/api/v1/admin/orders/{order_id}/status` | Strict FSM order status transition with audit log | `orders.write` |

## Module 9 Endpoints (Stripe Payment Integration)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/payments/config` | Public-safe Stripe readiness, mode (`test`/`live`/`unconfigured`) & INR flag | Public |
| `POST` | `/api/v1/payments/stripe/session` | Create or reuse Stripe Checkout Session or PaymentIntent from DB order total | Owner / Guest `?token=` / Admin |
| `GET` | `/api/v1/payments/orders/{order_number}/verify` | Authoritative payment status check (DB + optional Stripe API cross-check) | Owner / Guest `?token=` |
| `POST` | `/api/v1/payments/orders/{order_number}/cancel-checkout` | Mark abandoned Stripe attempt cancelled so customer can retry | Owner / Guest `?token=` |
| `POST` | `/api/v1/webhooks/stripe` | Signature-verified, idempotent Stripe webhook handler (commits inventory once) | `Stripe-Signature` HMAC |
| `POST` | `/api/v1/admin/orders/{order_id}/refunds` | Full or partial Stripe/manual refund with balance guard & audit log | `refunds.write` |
| `GET` | `/api/v1/admin/payments` | Paginated payment records with Stripe references | `payments.read` |
| `GET` | `/api/v1/admin/payments/events` | Paginated webhook event audit log | `payments.read` |

## Module 10 Endpoints (Shiprocket Shipping Integration)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/shipping/config` | Public-safe Shiprocket readiness & pickup defaults | Public |
| `GET` | `/api/v1/shipping/serviceability` | Live courier serviceability/rates (or honest `standard_rules` fallback) | Public |
| `GET` | `/api/v1/orders/{order_number}/tracking` | Customer order tracking (courier, AWB, status, timeline) | Owner / Guest `?token=` / Admin |
| `POST` | `/api/v1/webhooks/shiprocket` | `x-api-key` authenticated, idempotent Shiprocket tracking webhook | `x-api-key` |
| `GET` | `/api/v1/admin/shipments/pickup-locations` | Fetch configured Shiprocket pickup addresses | `shipments.read` |
| `GET` | `/api/v1/admin/shipments` | List & filter all shipments | `shipments.read` |
| `GET` | `/api/v1/admin/shipments/events` | Shiprocket webhook audit log | `shipments.read` |
| `GET` | `/api/v1/admin/shipments/{id}` | Shipment detail with tracking events | `shipments.read` |
| `POST` | `/api/v1/admin/shipments` | Create forward shipment (prevents duplicates) | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/{id}/awb` | Assign courier & generate AWB | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/{id}/label` | Generate printable shipping label URL | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/{id}/pickup` | Request courier pickup | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/{id}/track` | Sync live tracking from Shiprocket API | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/{id}/failed-delivery` | Record NDR / failed delivery attempt | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/{id}/cancel` | Cancel shipment where supported | `shipments.write` |
| `POST` | `/api/v1/admin/shipments/returns` | Create reverse pickup/return shipment for delivered order | `shipments.write` |

## Module 11 Endpoints (Customer Account & Engagement)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/account/summary` | Customer dashboard counts (orders, wishlist, reviews, returns, alerts) | Authenticated |
| `GET` | `/api/v1/account/reviews` | List customer's own reviews with verified-purchase flag | Authenticated |
| `DELETE` | `/api/v1/account/reviews/{review_id}` | Delete customer's own review | Owner |
| `GET` | `/api/v1/account/returns` | List customer's own return requests & line items | Authenticated |
| `POST` | `/api/v1/account/returns` | Create return request for owned delivered order + notification | Owner |
| `GET` | `/api/v1/account/notifications` | Paginated notifications & unread count (`?unread_only=true`) | Authenticated |
| `PATCH` | `/api/v1/account/notifications/{id}/read` | Toggle notification read/unread status | Owner |
| `POST` | `/api/v1/account/notifications/read-all` | Mark all customer notifications read | Authenticated |

## Module 12 Endpoints (Complete Admin Dashboard)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/admin/analytics/dashboard` | Live PostgreSQL KPIs, 14d revenue trend, best sellers, low stock, recent orders & new customers | Any admin role |
| `GET/POST/PATCH/DELETE` | `/api/v1/admin/collections` | Collections CRUD & archive | `catalog.read`/`write` |
| `GET/POST` | `/api/v1/admin/inventory`, `/inventory/{vid}/adjust`, `/inventory/movements` | Stock levels, low-stock filter, row-locked adjustments & movements | `inventory.read`/`write` |
| `GET` | `/api/v1/admin/orders`, `/orders/{id}` | Search/filter/sort/paginated orders & detail | `orders.read` |
| `GET` | `/api/v1/admin/customers` | Customers & staff directory with order counts & spend | `customers.read` |
| `GET/POST/PATCH/DELETE` | `/api/v1/admin/coupons` | Coupon CRUD & deactivation | `coupons.write` |
| `GET/POST/DELETE` | `/api/v1/admin/banners` | Storefront banner management | `content.write` |
| `GET` | `/api/v1/admin/reviews` | Review moderation queue | `reviews.moderate` |
| `GET/PATCH` | `/api/v1/admin/returns` | Return request management + customer notification | `returns.write` |
| `GET` | `/api/v1/admin/refunds` | Refund history | `payments.read` |
| `GET/PATCH` | `/api/v1/admin/contact-messages` | Support inbox management | `support.write` |
| `GET/PATCH` | `/api/v1/admin/newsletter` | Newsletter subscriber management | `support.write` |
| `GET` | `/api/v1/admin/settings` | Site settings listing | `settings.write` |
| `GET` | `/api/v1/admin/activity-logs` | Admin audit log viewer | `audit.read` |
| `GET/PUT` | `/api/v1/admin/roles`, `/users/{id}/roles` | Staff roles, permissions matrix & role assignment | `roles.manage` |

## Module 13 Endpoints (Returns, Exchanges & Customer Support)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/support/faq` | Public FAQ synchronized with live `returns.policy` | Public |
| `GET` | `/api/v1/account/returns/policy` | Fetch configurable return/exchange policy | Authenticated |
| `GET` | `/api/v1/account/returns/eligible-orders` | Orders eligible under live policy window + exchange variants | Authenticated |
| `POST` | `/api/v1/account/returns/upload-image` | Upload supporting return/exchange evidence via Cloudinary | Authenticated |
| `GET` | `/api/v1/account/support-messages` | Customer's own submitted support inquiries & statuses | Authenticated |
| `PATCH` | `/api/v1/admin/returns/policy` | Update configurable return/exchange policy | `settings.write` |
| `PATCH` | `/api/v1/admin/returns/{id}` | Approve/reject, inspection status, restock on receipt, notes & email hook | `returns.write` |
| `POST` | `/api/v1/admin/returns/{id}/refund` | Initiate eligible refund after approval/inspection (prevents duplicates) | `refunds.write` |

## Module 14 Endpoints (Website Content, Policies & SEO)

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/content/pages/{key}` | Fetch public `page.*` / `policy.*` CMS content from `site_settings` | Public |
| `GET` | `/api/v1/seo/sitemap` | Active product, category & collection slugs for dynamic XML sitemap | Public |
