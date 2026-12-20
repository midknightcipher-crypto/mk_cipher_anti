# Module 14 – Website Content, SEO and Policies

**Status:** Complete & verified against live PostgreSQL 17 (`0010_cms_pages_and_policies`, 52 tables)

## Deliverables

### Database & Admin-Editable Content
- **`backend/alembic/versions/0010_cms_pages_and_policies.py`** (applied live)
  - Seeded public admin-editable records in `site_settings` (editable via `PATCH /api/v1/admin/homepage/settings/{setting_key}` with `settings.write`):
    - `page.about` (About Us copy & SEO metadata)
    - `page.size_guide` (Measurements in inches for T-Shirts, Shirts, and Jeans)
    - `policy.shipping`, `policy.returns`, `policy.privacy`, `policy.terms`, `policy.cancellation` — all explicitly marked `review_status: "draft_for_review"` so no placeholder legal claims are presented as final.

### Backend APIs (`backend/app/api/v1/endpoints/storefront.py`)
- `GET /api/v1/content/pages/{setting_key}` — Serves only `page.*` / `policy.*` public records (rejects other `site_settings` keys with `404`).
- `GET /api/v1/seo/sitemap` — Returns live active products, categories, and collections with `updated_at` timestamps for dynamic XML sitemap generation.

### Frontend Public Pages & SEO
1. **About Us** (`/about`) — DB-backed copy, Open Graph, canonical URL.
2. **Contact Us** (`/contact`) — Contact form, FAQ link, support status tracker, metadata layout.
3. **FAQ** (`/faq`) — Policy-synced Q&A, metadata layout.
4. **Size Guide** (`/size-guide`) — DB-backed measurement tables for T-Shirts, Shirts, and Jeans.
5. **Shipping Policy** (`/policies/shipping`) — DB-backed with draft-for-review banner.
6. **Return & Refund Policy** (`/policies/returns`) — DB-backed with draft-for-review banner.
7. **Privacy Policy** (`/policies/privacy`) — DB-backed with draft-for-review banner.
8. **Terms & Conditions** (`/policies/terms`) — DB-backed with draft-for-review banner.
9. **Cancellation Policy** (`/policies/cancellation`) — DB-backed with draft-for-review banner.
10. **Track Order** (`/track-order`) — Public lookup supporting signed-in customers and guest access tokens.
- **Technical SEO & Accessibility:**
  - `frontend/src/app/layout.tsx` — Open Graph defaults, Twitter Card, canonical URL, skip-to-content link, and global `Organization` JSON-LD.
  - `frontend/src/app/robots.ts` — Blocks `/admin`, `/account`, `/checkout`, `/orders`, `/api`; links `/sitemap.xml`.
  - `frontend/src/app/sitemap.ts` — Dynamic XML sitemap combining public pages + live PostgreSQL products, categories, and collections.
  - `frontend/src/app/products/[slug]/page.tsx` — Dynamic product SEO, Open Graph image, canonical URL, and `Product` JSON-LD (`Offer`, INR price, stock availability).
  - `frontend/src/app/categories/[slug]/page.tsx` — Dynamic category SEO, Open Graph, and canonical URL.
  - `frontend/src/app/not-found.tsx` & `frontend/src/app/error.tsx` — Branded editorial 404 and runtime error recovery pages.

### Verification Results
- **Backend Ruff:** `ruff check app tests scripts` & `ruff format --check` → `All checks passed!`
- **Backend Pytest (live PostgreSQL 17):** `test_content_seo_integration.py` → `2 passed in 0.64s`
- **Frontend Typecheck & Lint:** `npm run typecheck` (`tsc --noEmit`) & `npm run lint` (`eslint .`) → passed with 0 errors (exit code 0)
- **Frontend Build:** `npm run build` (`next build`) → passed cleanly (exit code 0, all 60 routes built including `/robots.txt`, `/sitemap.xml`, `/size-guide`, `/track-order`, `/policies/[slug]`, `/about`, `/contact`, and `/faq`)
