# Architecture Overview

## Repository Separation

- `/frontend` — Next.js App Router (Server Components first, Client Components for interactive UI islands). Consumes backend HTTP APIs only; never holds server secrets or business rules.
- `/backend` — FastAPI service with strict layered separation:
  - `app/api/v1/` — Thin HTTP routers, dependency injection, serialization
  - `app/services/` — Business logic, validation invariants, transaction orchestration
  - `app/repositories/` — Pure SQLAlchemy 2.0 queries and locking
  - `app/models/` — SQLAlchemy 2.0 ORM definitions
  - `app/schemas/` — Pydantic v2 DTOs
  - `app/integrations/` — External service adapters (Stripe, Shiprocket, Cloudinary)
  - `app/core/` — Settings, logging, exception handling, request correlation IDs
- `/database` — Optional PostgreSQL 17 Docker Compose config, schema notes, and idempotent seed scripts.
- `/docs` — Architecture, API specification, runbooks, and per-module verification logs.

## Security & Production Invariants

1. Zero trust on frontend prices, discounts, stock quantities, or payment statuses.
2. Atomic stock reservation/decrement with `SELECT ... FOR UPDATE` in checkout transactions.
3. Payment status updated strictly from signature-verified Stripe webhooks recorded idempotently.
4. Secrets strictly isolated to `backend/.env`; frontend exposes only `NEXT_PUBLIC_*` variables.
5. Role-based authorization enforced server-side on every protected endpoint.
