import { Suspense } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { CategoryBrowser } from "@/components/catalog/category-browser";
import type { FilterValues } from "@/components/catalog/filter-drawer";
import { Button } from "@/components/ui/button";
import {
  fetchCategoriesTreeServer,
  fetchCategoryDetailResult,
  fetchProductsServer,
} from "@/lib/storefront-api";
import { SITE_CONFIG } from "@/lib/constants";

export const dynamic = "force-dynamic";

interface CategoryPageProps {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{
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

export async function generateMetadata({ params }: CategoryPageProps): Promise<Metadata> {
  const { slug } = await params;
  const { data: detail, notFound: isMissing } = await fetchCategoryDetailResult(slug);
  if (!detail) {
    return { title: isMissing ? "Category Not Found" : "Catalog Temporarily Unavailable" };
  }
  const title = detail.seo_title ?? detail.name;
  const description = detail.seo_description ?? detail.description ?? SITE_CONFIG.tagline;
  return {
    title,
    description,
    alternates: { canonical: `/categories/${detail.slug}` },
    openGraph: {
      type: "website",
      title: `${title} | ${SITE_CONFIG.name}`,
      description,
      url: `${SITE_CONFIG.siteUrl}/categories/${detail.slug}`,
    },
  };
}

function splitCsv(raw?: string): string[] {
  if (!raw) return [];
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default async function CategoryPage({ params, searchParams }: CategoryPageProps) {
  const { slug } = await params;
  const sp = await searchParams;

  const [categoryResult, parentCategories] = await Promise.all([
    fetchCategoryDetailResult(slug),
    fetchCategoriesTreeServer(),
  ]);

  if (categoryResult.notFound) {
    notFound();
  }

  if (categoryResult.error || !categoryResult.data) {
    return (
      <div className="container flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Catalog Unavailable
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          Unable to load this category right now
        </h1>
        <p className="mt-3 max-w-md text-sm text-stone">
          {categoryResult.error ?? "Please try again in a moment."}
        </p>
        <div className="mt-6 flex gap-3">
          <Link href={`/categories/${slug}`}>
            <Button>Retry</Button>
          </Link>
          <Link href="/status">
            <Button variant="outline">Check Status</Button>
          </Link>
        </div>
      </div>
    );
  }

  const categoryDetail = categoryResult.data;

  // If user visits a subcategory slug directly (e.g. /categories/v-neck),
  // redirect cleanly to /categories/t-shirts?subcategory=v-neck so the parent
  // subcategory navigation and URL stay canonical.
  if (categoryDetail.parent_slug && !sp.subcategory) {
    const forward = new URLSearchParams();
    forward.set("subcategory", categoryDetail.slug);
    if (sp.size) forward.set("size", sp.size);
    if (sp.color) forward.set("color", sp.color);
    if (sp.product_type) forward.set("product_type", sp.product_type);
    if (sp.min_price) forward.set("min_price", sp.min_price);
    if (sp.max_price) forward.set("max_price", sp.max_price);
    if (sp.sort_by ?? sp.sort) forward.set("sort_by", String(sp.sort_by ?? sp.sort));
    redirect(`/categories/${categoryDetail.parent_slug}?${forward.toString()}`);
  }

  const subcategory = (sp.subcategory ?? "").trim();
  const sortBy = sp.sort_by ?? sp.sort ?? "newest";
  const page = Math.max(1, Number(sp.page ?? "1") || 1);
  const limit = Math.min(48, Math.max(1, Number(sp.limit ?? "12") || 12));

  const initialFilters: FilterValues = {
    sizes: splitCsv(sp.size).map((s) => s.toUpperCase()),
    colors: splitCsv(sp.color).map((c) => c.toLowerCase()),
    productTypes: splitCsv(sp.product_type).map((t) => t.toLowerCase()),
    fits: splitCsv(sp.fit),
    patterns: splitCsv(sp.pattern),
    availability: (sp.availability ?? "in_stock").trim() || "in_stock",
    minPrice: (sp.min_price ?? "").trim(),
    maxPrice: (sp.max_price ?? "").trim(),
  };

  const { data, error } = await fetchProductsServer({
    category: slug,
    subcategory: subcategory && subcategory.toLowerCase() !== "all" ? subcategory : undefined,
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
  });

  if (error || !data || !data.category) {
    return (
      <div className="container flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Invalid Filter Selection
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          {categoryDetail.name}
        </h1>
        <p className="mt-3 max-w-md text-sm text-stone">
          {error ?? "Could not load products for the selected filters."}
        </p>
        <div className="mt-6 flex gap-3">
          <Link href={`/categories/${categoryDetail.slug}`}>
            <Button>Reset to All {categoryDetail.name}</Button>
          </Link>
          <Link href="/categories">
            <Button variant="outline">Browse Categories</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <Suspense
      fallback={<div className="container py-20 text-sm text-stone">Loading category...</div>}
    >
      <CategoryBrowser
        parentCategories={parentCategories}
        categorySlug={slug}
        initialData={data}
        initialSubcategory={subcategory}
        initialSort={sortBy}
        initialFilters={initialFilters}
      />
    </Suspense>
  );
}
