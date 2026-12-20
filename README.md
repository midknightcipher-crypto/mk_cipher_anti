# MIDKNIGHT CIPHER

Production-oriented men's fashion e-commerce platform built with a separated architecture:

- **`/frontend`** — Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui conventions, React Hook Form, Zod, Zustand
- **`/backend`** — FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL 17
- **`/database`** — PostgreSQL Docker Compose option, schema notes, and idempotent seed scripts
- **`/docs`** — Architecture, API conventions, module completion reports, and runbook

## Current Status

- **Module 0: Foundation & Tooling** — Complete
- **Module 1: Project Setup & 48-Table Database Foundation** — Complete & migrated live on PostgreSQL 17 (idempotent seed verified)
- **Module 2: Authentication & Customer Accounts** — Complete & verified against live PostgreSQL 17
- **Module 3: MIDKNIGHT CIPHER Homepage** — Complete & verified against live PostgreSQL 17 (50 tables, 14-section storefront, live cart/wishlist/search/PDP/newsletter/admin toggles)
- **Module 4: Dynamic Category & Subcategory System** — Complete & verified against live PostgreSQL 17 (3 parent categories, 15 canonical subcategories, live facets, filter drawer, Load More)
- **Module 5: Product Management & Product Details** — Complete & verified against live PostgreSQL 17 (color-aware PDP gallery, size guide, reviews, Buy Now/Cart page, admin CRUD, Cloudinary signed upload adapter)
- **Module 6: Search, Filtering & Sorting** — Complete & verified against live PostgreSQL 17 (51 tables, `pg_trgm` indexes, SKU/name/category/desc search, autocomplete, recent searches, fit/pattern/availability filters, 6 sort modes)
- **Module 7: Shopping Cart & Wishlist** — Complete & verified against live PostgreSQL 17 (zero-trust backend pricing, coupon engine, shipping estimate, guest merge with stock clamping, wishlist move-to-cart & unavailable handling)
- **Module 8: Checkout & Order Management** — Complete & verified against live PostgreSQL 17 (transactional stock reservation, idempotency, pincode serviceability, honest pending/failed payment states, immutable snapshots, cancel & stock release, My Orders & timeline, strict admin FSM)
- **Module 9: Stripe Payment Integration** — Complete & verified against live PostgreSQL 17 (Checkout Sessions & PaymentIntents, INR gating, HMAC-SHA256 webhook verification, idempotent event processing, atomic stock commit, full/partial refunds, success/failure/cancel/retry UI)
- **Module 10: Shiprocket Shipping Integration** — Complete & verified against live PostgreSQL 17 (52 tables, `shipment_webhook_events`, token cache & retries, courier serviceability, shipment/AWB/label/pickup/tracking/NDR/cancel/return APIs, idempotent webhook, admin & customer tracking UI)
- **Module 11: Customer Account & Engagement** — Complete & verified against live PostgreSQL 17 (all 12 account views: dashboard summary, orders, details, track order, wishlist, addresses, profile, security, recently viewed, verified reviews, return requests, notifications)
- **Module 12: Complete Admin Dashboard** — Complete & verified against live PostgreSQL 17 (6 RBAC roles, real SQL analytics dashboard, all 24 admin modules, activity logs, CRUD across catalog/inventory/orders/payments/shipments/customers/coupons/content/reviews/returns/support/settings/roles)
- **Module 13: Returns, Exchanges & Customer Support** — Complete & verified against live PostgreSQL 17 (configurable `returns.policy`, exchange variant picker, image evidence upload, inspection & restock workflow, duplicate-safe refunds, dynamic FAQ & support inquiry tracker)
- **Module 14: Website Content, SEO & Policies** — Complete & verified against live PostgreSQL 17 (admin-editable About, Size Guide & 5 draft-for-review legal policies, public Track Order, dynamic `sitemap.xml`/`robots.txt`, Open Graph, canonical URLs, JSON-LD, 404/error pages)
- **Module 15: Complete Application Testing & Production Readiness** — Complete (44/44 pytest, Ruff 0 errors, TypeScript/ESLint 0 errors, CORS & security headers hardened, full button/route audit, honest staging-ready verdict pending live Stripe/Shiprocket/Cloudinary/SMTP credentials & legal review)

## Documentation

- [Architecture](docs/architecture.md)
- [API Conventions](docs/api.md)
- [Local Runbook](docs/runbook.md)
- [Database Schema Notes](database/schema-notes.md)
- [Module 0 Report](docs/modules/module-0-foundation.md)
- [Module 1 Report](docs/modules/module-1-setup-and-database.md)
- [Module 2 Report](docs/modules/module-2-auth-and-accounts.md)
- [Module 3 Report](docs/modules/module-3-homepage.md)
- [Module 4 Report](docs/modules/module-4-categories.md)
- [Module 5 Report](docs/modules/module-5-products.md)
- [Module 6 Report](docs/modules/module-6-search-filtering.md)
- [Module 7 Report](docs/modules/module-7-cart-wishlist.md)
- [Module 8 Report](docs/modules/module-8-checkout-orders.md)
- [Module 9 Report](docs/modules/module-9-stripe-payments.md)
- [Module 10 Report](docs/modules/module-10-shiprocket-shipping.md)
- [Module 11 Report](docs/modules/module-11-customer-account.md)
- [Module 12 Report](docs/modules/module-12-admin-dashboard.md)
- [Module 13 Report](docs/modules/module-13-returns-support.md)
- [Module 14 Report](docs/modules/module-14-content-seo-policies.md)
- [Module 15 Audit & Readiness Report](docs/modules/module-15-audit-and-readiness.md)
- [Complete Website Button & Functionality Audit](docs/modules/complete-button-and-functionality-audit.md)
