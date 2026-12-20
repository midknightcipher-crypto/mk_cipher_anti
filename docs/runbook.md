# Local Development Runbook

## Prerequisites

- Node.js 22+ and npm 10+
- Python 3.13+ (with `uv` or `pip`)
- PostgreSQL 17 (either local service or Docker Compose)

## 1. Database Setup

### Option A: Docker Compose (PostgreSQL 17)
```powershell
cd database
docker compose up -d
```

### Option B: Local PostgreSQL 17
Ensure the local PostgreSQL 17 service is running and create the database:
```powershell
& "C:\Program Files\PostgreSQL\17\bin\createdb.exe" -U postgres midknight_cipher
```

## 2. Backend Setup

```powershell
cd backend
Copy-Item .env.example .env
# Edit .env with your PostgreSQL password/DATABASE_URL
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Apply initial idempotent seed data (after `alembic upgrade head`):
```powershell
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres -d midknight_cipher -f ..\database\seed.sql
```

Re-export `database/schema.sql` after schema changes:
```powershell
python scripts\export_schema.py
```

Run backend tests & lint:
```powershell
pytest
ruff check app tests scripts
```

## 3. Frontend Setup

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Verify frontend build:
```powershell
npm run typecheck
npm run lint
npm run build
```

## 4. Health Verification

- Backend API health: `http://localhost:8000/api/v1/health`
- FastAPI OpenAPI docs: `http://localhost:8000/docs`
- Frontend storefront shell: `http://localhost:3000`

## 5. Production Deployment Checklist

1. **Database:** Provision managed PostgreSQL 17 with automated daily backups and SSL; run `alembic upgrade head` (expect `0010_cms_pages_and_policies` / 52 tables) and apply `database/seed.sql` once.
2. **Backend (FastAPI):** Deploy via `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2` (or Gunicorn with Uvicorn workers) behind HTTPS. Set `ENVIRONMENT=production`, `DEBUG=false`, `COOKIE_SECURE=true`, strong `JWT_SECRET_KEY`, exact `CORS_ORIGINS`, `FRONTEND_URL`, and live `STRIPE_*`, `SHIPROCKET_*`, `CLOUDINARY_*` variables.
3. **Frontend (Next.js):** Set `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SITE_URL`, and `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` (`pk_live_...` only). Run `npm run build && npm run start` (or deploy to Vercel).
4. **Webhooks:** Register `https://<api>/api/v1/webhooks/stripe` and `https://<api>/api/v1/webhooks/shiprocket` (with matching `x-api-key`).
5. **Legal & Ops:** Update all 5 `policy.*` records in Admin Settings from `draft_for_review` to counsel-approved `final` copy. Create a dedicated `super_admin` account and revoke any test accounts.
6. **Multi-replica Scaling:** Replace process-local rate limiter with Redis if running multiple API instances.
