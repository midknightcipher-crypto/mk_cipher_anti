"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight } from "lucide-react";

import { ProductCard } from "@/components/catalog/product-card";
import { Button } from "@/components/ui/button";
import type { ProductListResponse } from "@/types/storefront";

interface CatalogListingViewProps {
  title: string;
  description?: string | null;
  data: ProductListResponse;
  basePath: string;
  currentSort: string;
  searchQuery?: string;
}

const SORT_OPTIONS = [
  { value: "newest", label: "Newest" },
  { value: "best_selling", label: "Best Selling" },
  { value: "price_asc", label: "Price: Low to High" },
  { value: "price_desc", label: "Price: High to Low" },
] as const;

export function CatalogListingView({
  title,
  description,
  data,
  basePath,
  currentSort,
  searchQuery,
}: CatalogListingViewProps) {
  const router = useRouter();
  const searchParams = useSearchParams();

  const updateQuery = (updates: Record<string, string | null>) => {
    const params = new URLSearchParams(searchParams.toString());
    Object.entries(updates).forEach(([key, val]) => {
      if (val === null || val === "") {
        params.delete(key);
      } else {
        params.set(key, val);
      }
    });
    const qs = params.toString();
    router.push(qs ? `${basePath}?${qs}` : basePath);
  };

  return (
    <div className="container py-12 lg:py-16">
      <div className="mb-10 border-b border-hairline pb-8">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          MIDKNIGHT CIPHER
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          {title}
        </h1>
        {description ? (
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-stone">{description}</p>
        ) : null}

        <div className="mt-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <p className="text-xs uppercase tracking-nav text-stone">
            {data.meta.total_items} {data.meta.total_items === 1 ? "Product" : "Products"}
            {searchQuery ? ` matching “${searchQuery}”` : ""}
          </p>

          <div className="flex items-center gap-3">
            <label htmlFor="catalog-sort" className="text-[11px] uppercase tracking-nav text-stone">
              Sort
            </label>
            <select
              id="catalog-sort"
              value={currentSort}
              onChange={(e) => updateQuery({ sort: e.target.value, page: "1" })}
              className="border border-hairline bg-white px-3 py-2 text-xs text-obsidian focus:border-obsidian focus:outline-none"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {data.subcategories.length > 0 ? (
          <div className="mt-6 flex flex-wrap gap-2">
            {data.subcategories.map((sub) => (
              <Link
                key={sub.id}
                href={`/categories/${sub.slug}`}
                className="border border-hairline bg-white px-4 py-1.5 text-[11px] font-medium uppercase tracking-nav text-charcoal transition-colors hover:border-obsidian hover:text-obsidian"
              >
                {sub.name}
              </Link>
            ))}
          </div>
        ) : null}
      </div>

      {data.items.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-20 text-center">
          <p className="font-display text-3xl text-obsidian">No garments found</p>
          <p className="mx-auto mt-2 max-w-md text-sm text-stone">
            {searchQuery
              ? `We couldn't find active in-stock products matching “${searchQuery}”. Try another keyword or browse our categories.`
              : "No active in-stock garments match this selection right now."}
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link href="/collections/new-arrivals">
              <Button>View New Arrivals</Button>
            </Link>
            <Link href="/categories/t-shirts">
              <Button variant="outline">Shop T-Shirts</Button>
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
            {data.items.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>

          {data.meta.total_pages > 1 ? (
            <div className="mt-14 flex items-center justify-center gap-4 border-t border-hairline pt-8">
              <Button
                variant="outline"
                size="sm"
                disabled={data.meta.page <= 1}
                onClick={() => updateQuery({ page: String(data.meta.page - 1) })}
              >
                <ChevronLeft className="mr-1 h-4 w-4" />
                Previous
              </Button>
              <span className="text-xs uppercase tracking-nav text-stone">
                Page {data.meta.page} of {data.meta.total_pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={data.meta.page >= data.meta.total_pages}
                onClick={() => updateQuery({ page: String(data.meta.page + 1) })}
              >
                Next
                <ChevronRight className="ml-1 h-4 w-4" />
              </Button>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
