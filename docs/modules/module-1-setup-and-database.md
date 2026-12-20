# Module 1: Project Setup and Database Foundation — Report

## Scope Delivered

### 1. Frontend (`/frontend`)
- Verified Next.js 15 App Router, TypeScript (`strict`), Tailwind CSS, shadcn/ui conventions, ESLint (fixed `.next/` ignore rule in `eslint.config.mjs`), responsive monochrome layout, and centralized API client (`src/lib/api-client.ts`).
- Enhanced `/status` diagnostics card (`health-status-card.tsx`) to display PostgreSQL latency, applied Alembic revision, and migrated table count from `GET /api/v1/health`.

### 2. Backend (`/backend`)
- Complete FastAPI scaffold (`app/main.py`, `app/core/config.py`, `app/core/exceptions.py`, `app/core/logging.py`, `app/api/v1/`, CORS, `X-Request-ID` tracing, SQLAlchemy 2.0 session & base mixins).
- Enriched `GET /api/v1/health` (`health_repository.py`, `health_service.py`, `schemas/health.py`) to inspect `alembic_version` and `information_schema.tables` count in addition to `SELECT 1` latency.

### 3. Database — Complete 48-Table Foundation
- **SQLAlchemy 2.0 ORM Models** (`backend/app/models/`):
  - `auth.py` (9 tables)
  - `media.py` (1 table)
  - `catalog.py` (12 tables)
  - `inventory.py` (1 table)
  - `shopping.py` (4 tables)
  - `coupons.py` (2 tables)
  - `orders.py` (9 tables)
  - `returns_reviews.py` (4 tables)
  - `content_ops.py` (6 tables)
  - `__init__.py` (registry exporting all 48 models)
- **Immutable Alembic Migration:** `backend/alembic/versions/0002_full_48_table_schema.py` (upgrade creates all 48 tables + indexes in topological FK order; downgrade drops all 48 in reverse order).
- **SQL Exports:**
  - [database/schema.sql](../../database/schema.sql) — deterministic PostgreSQL 17 DDL (48 tables + all constraints & indexes).
  - [database/seed.sql](../../database/seed.sql) — idempotent seed for roles (`super_admin`, `admin`, `staff`, `customer`), 20 permissions + role mappings, departments (`men` active, future placeholders inactive), Men's categories & subcategories (`T-Shirts`, `Shirts`, `Jeans` + 9 subcategories), sizes (`XS`, `S`, `M`, `L`, `XL`, `XXL`), 11 monochrome/neutral colors, default site settings, and 6 homepage sections.
- **Schema Export Tool:** `backend/scripts/export_schema.py`.
- **Audit Summary:** Documented in [database/schema-notes.md](../../database/schema-notes.md).

## Verification Results

| Check | Command | Result |
| --- | --- | --- |
| Backend unit & schema tests | `pytest` | **Passed** (12/12 tests in 0.68s) |
| Backend lint & formatting | `ruff check app tests scripts` | **Passed** (0 errors) |
| Alembic head | `alembic heads` | **Passed** (`0002_full_48_table_schema (head)`) |
| Alembic offline upgrade SQL | `alembic upgrade head --sql` | **Passed** (49 `CREATE TABLE` statements = 48 domain tables + `alembic_version`) |
| Identifier lengths | `test_postgres_identifier_length_limit` | **Passed** (all strictly ≤ 63 bytes) |
| Frontend typecheck | `npm run typecheck` | **Passed** (0 errors) |
| Frontend lint | `npm run lint` | **Passed** (0 errors, 0 warnings after adding `.next/**` ignore) |
| Live PostgreSQL migration & seed | `alembic upgrade head` + `psql -f database/seed.sql` | **Blocked on credentials** — local PostgreSQL 17.6 is accepting connections on `localhost:5432`, awaiting your `DATABASE_URL` password in `backend/.env` and `midknight_cipher` DB creation |

## Gate Before Customer-Facing Modules
Per instructions, **no customer-facing module will begin** until you configure `backend/.env` and we verify live execution of:
1. `alembic upgrade head` (creates all 48 tables + `alembic_version`)
2. `psql -U postgres -d midknight_cipher -f database/seed.sql` (run twice to verify idempotency)
3. `GET /api/v1/health` returning `status: "ok"`, `table_count: 48`, and `alembic_revision: "0002_full_48_table_schema"`
