import { Suspense } from "react";

import type { FilterValues } from "@/components/catalog/filter-drawer";
import { SearchDiscoveryView } from "@/components/catalog/search-discovery-view";
import { fetchCategoriesTreeServer, fetchProductsServer } from "@/lib/storefront-api";

export const dynamic = "force-dynamic";

interface SearchPageProps {
  searchParams: Promise<{
    q?: string;
    category?: string;
    subcategory?: string;
    size?: string;
    color?: string;
    product_type?: string;
    fit?: string;
    pattern?: string;
    availability?: string;
    min_price?: string;
    max_price?: string;
    sort_by?: string;
    sort?: string;
    page?: string;
    limit?: string;
  }>;
}

function splitCsv(raw?: string): string[] {
  if (!raw) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default async function SearchPage({ searchParams }: SearchPageProps) {
  const sp = await searchParams;
  const query = (sp.q ?? "").trim();
  const sortBy = sp.sort_by ?? sp.sort ?? "newest";
  const page = Math.max(1, Number(sp.page ?? "1") || 1);
  const limit = Math.min(48, Math.max(1, Number(sp.limit ?? "12") || 12));

  const initialFilters: FilterValues = {
    category: (sp.category ?? "").trim(),
    subcategory: (sp.subcategory ?? "").trim(),
    sizes: splitCsv(sp.size).map((s) => s.toUpperCase()),
    colors: splitCsv(sp.color).map((c) => c.toLowerCase()),
    productTypes: splitCsv(sp.product_type).map((t) => t.toLowerCase()),
    fits: splitCsv(sp.fit),
    patterns: splitCsv(sp.pattern),
    availability: (sp.availability ?? "in_stock").trim() || "in_stock",
    minPrice: (sp.min_price ?? "").trim(),
    maxPrice: (sp.max_price ?? "").trim(),
  };

  const [{ data: fetched }, categories] = await Promise.all([
    fetchProductsServer({
      q: query || undefined,
      category: initialFilters.category || undefined,
      subcategory: initialFilters.subcategory || undefined,
      size: initialFilters.sizes.join(",") || undefined,
      color: initialFilters.colors.join(",") || undefined,
      productType: initialFilters.productTypes.join(",") || undefined,
      fit: initialFilters.fits.join(",") || undefined,
      pattern: initialFilters.patterns.join(",") || undefined,
      availability: initialFilters.availability,
      minPrice: initialFilters.minPrice || undefined,
      maxPrice: initialFilters.maxPrice || undefined,
      sortBy,
      page,
      limit,
    }),
    fetchCategoriesTreeServer(),
  ]);

  const data = fetched ?? {
    items: [],
    meta: { page: 1, page_size: limit, total_items: 0, total_pages: 0 },
    category: null,
    active_subcategory: null,
    collection: null,
    query: query || null,
    subcategories: [],
    facets: {
      sizes: [],
      colors: [],
      product_types: [],
      fits: [],
      patterns: [],
      availability: { in_stock: 0, out_of_stock: 0, all: 0 },
      price_range: { min_minor: 0, max_minor: 0 },
    },
    applied_filters: {
      category: initialFilters.category || null,
      subcategory: initialFilters.subcategory || null,
      sizes: initialFilters.sizes,
      colors: initialFilters.colors,
      product_types: initialFilters.productTypes,
      fits: initialFilters.fits,
      patterns: initialFilters.patterns,
      availability: initialFilters.availability,
      min_price: null,
      max_price: null,
      sort_by: sortBy,
    },
  };

  return (
    <Suspense
      fallback={<div className="container py-20 text-sm text-stone">Loading search...</div>}
    >
      <SearchDiscoveryView
        initialData={data}
        categories={categories}
        initialQuery={query}
        initialSort={sortBy}
        initialFilters={initialFilters}
      />
    </Suspense>
  );
}
