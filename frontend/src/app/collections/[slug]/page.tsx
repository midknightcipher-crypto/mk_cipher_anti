import { Suspense } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";

import { CatalogListingView } from "@/components/catalog/catalog-listing-view";
import type { FilterValues } from "@/components/catalog/filter-drawer";
import { Button } from "@/components/ui/button";
import { fetchCategoriesTreeServer, fetchProductsServer } from "@/lib/storefront-api";

export const dynamic = "force-dynamic";

const COLLECTION_EYEBROWS: Record<string, string> = {
  "new-arrivals": "New Season",
  featured: "Curated Edit",
  "best-sellers": "Most Requested",
  trending: "Trending",
  all: "Archive",
};

interface CollectionPageProps {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{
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
    sort?: string;
    sort_by?: string;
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

export default async function CollectionPage({ params, searchParams }: CollectionPageProps) {
  const { slug } = await params;
  const sp = await searchParams;
  const sort = sp.sort_by ?? sp.sort ?? (slug === "best-sellers" ? "best_selling" : "newest");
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

  const [{ data, error }, categories] = await Promise.all([
    fetchProductsServer({
      collection: slug,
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
      sortBy: sort,
      page,
      limit,
    }),
    fetchCategoriesTreeServer(),
  ]);

  if (error) {
    return (
      <div className="container flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Invalid Filter Selection
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          {COLLECTION_EYEBROWS[slug] ?? "Collection"}
        </h1>
        <p className="mt-3 max-w-md text-sm text-stone">{error}</p>
        <div className="mt-6 flex gap-3">
          <Link href={`/collections/${slug}`}>
            <Button>Reset Filters</Button>
          </Link>
          <Link href="/categories">
            <Button variant="outline">Browse Categories</Button>
          </Link>
        </div>
      </div>
    );
  }

  if (!data || !data.collection) {
    notFound();
  }

  const eyebrow = COLLECTION_EYEBROWS[slug] ?? "Collection";
  const cleanedDescription = data.collection.description
    ?.replace(/\badded to MIDKNIGHT CIPHER\b\.?/i, "fresh from the studio.")
    .replace(/\bMIDKNIGHT CIPHER\b/gi, "")
    .replace(/\s{2,}/g, " ")
    .trim();

  return (
    <Suspense
      fallback={<div className="container py-20 text-sm text-stone">Loading collection...</div>}
    >
      <CatalogListingView
        eyebrow={eyebrow}
        title={data.collection.name}
        description={cleanedDescription || data.collection.description}
        data={data}
        basePath={`/collections/${slug}`}
        currentSort={sort}
        categories={categories}
        initialFilters={initialFilters}
      />
    </Suspense>
  );
}
