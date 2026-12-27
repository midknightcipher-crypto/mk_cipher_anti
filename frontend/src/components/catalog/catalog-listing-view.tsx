"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight, SlidersHorizontal, X } from "lucide-react";

import { FilterDrawer, type FilterValues } from "@/components/catalog/filter-drawer";
import { ProductCard } from "@/components/catalog/product-card";
import { Button } from "@/components/ui/button";
import type { CategoryTree, ProductListResponse } from "@/types/storefront";

interface CatalogListingViewProps {
  eyebrow?: string;
  title: string;
  description?: string | null;
  data: ProductListResponse;
  basePath: string;
  currentSort: string;
  searchQuery?: string;
  categories?: CategoryTree[];
  initialFilters?: FilterValues;
}

const EMPTY_FILTERS: FilterValues = {
  category: "",
  subcategory: "",
  sizes: [],
  colors: [],
  productTypes: [],
  fits: [],
  patterns: [],
  availability: "in_stock",
  minPrice: "",
  maxPrice: "",
};

const SORT_OPTIONS = [
  { value: "newest", label: "Newest First" },
  { value: "price_asc", label: "Price: Low to High" },
  { value: "price_desc", label: "Price: High to Low" },
  { value: "popularity", label: "Popularity" },
  { value: "best_selling", label: "Best Selling" },
  { value: "rating", label: "Customer Rating" },
] as const;

export function CatalogListingView({
  eyebrow = "Collection",
  title,
  description,
  data,
  basePath,
  currentSort,
  searchQuery,
  categories = [],
  initialFilters = EMPTY_FILTERS,
}: CatalogListingViewProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isPending, startTransition] = useTransition();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const activeFilterCount =
    (initialFilters.category ? 1 : 0) +
    (initialFilters.subcategory ? 1 : 0) +
    initialFilters.sizes.length +
    initialFilters.colors.length +
    initialFilters.productTypes.length +
    initialFilters.fits.length +
    initialFilters.patterns.length +
    (initialFilters.availability && initialFilters.availability !== "in_stock" ? 1 : 0) +
    (initialFilters.minPrice ? 1 : 0) +
    (initialFilters.maxPrice ? 1 : 0);

  const updateQuery = (updates: Record<string, string | null>) => {
    const params = new URLSearchParams(searchParams.toString());
    Object.entries(updates).forEach(([key, val]) => {
      if (val === null || val === "" || val === "all") {
        params.delete(key);
      } else {
        params.set(key, val);
      }
    });
    const qs = params.toString();
    startTransition(() => {
      router.push(qs ? `${basePath}?${qs}` : basePath, { scroll: false });
    });
  };

  const handleSortChange = (sortBy: string) => {
    updateQuery({
      sort: null,
      sort_by: sortBy === "newest" ? null : sortBy,
      page: null,
    });
  };

  const handleApplyFilters = (vals: FilterValues) => {
    updateQuery({
      category: vals.category || null,
      subcategory: vals.subcategory || null,
      size: vals.sizes.length ? vals.sizes.join(",") : null,
      color: vals.colors.length ? vals.colors.join(",") : null,
      product_type: vals.productTypes.length ? vals.productTypes.join(",") : null,
      fit: vals.fits.length ? vals.fits.join(",") : null,
      pattern: vals.patterns.length ? vals.patterns.join(",") : null,
      availability:
        vals.availability && vals.availability !== "in_stock" ? vals.availability : null,
      min_price: vals.minPrice.trim() || null,
      max_price: vals.maxPrice.trim() || null,
      page: null,
    });
  };

  const handleClearAllFilters = () => {
    updateQuery({
      category: null,
      subcategory: null,
      size: null,
      color: null,
      product_type: null,
      fit: null,
      pattern: null,
      availability: null,
      min_price: null,
      max_price: null,
      page: null,
    });
  };

  return (
    <div className="container py-12 lg:py-16">
      <div className="mb-10 border-b border-hairline pb-8">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          {eyebrow}
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          {title}
        </h1>
        {description ? (
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-stone">{description}</p>
        ) : null}

        <div className="mt-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <p className="text-xs font-medium uppercase tracking-nav text-obsidian">
            {data.meta.total_items} {data.meta.total_items === 1 ? "Product" : "Products"}
            {searchQuery ? ` matching “${searchQuery}”` : ""}
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setDrawerOpen(true)}
              className="gap-2"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Filters
              {activeFilterCount > 0 ? (
                <span className="ml-0.5 inline-flex h-4 min-w-4 items-center justify-center bg-obsidian px-1 text-[10px] text-white">
                  {activeFilterCount}
                </span>
              ) : null}
            </Button>

            <div className="flex items-center gap-2">
              <label
                htmlFor="catalog-sort"
                className="hidden text-[11px] uppercase tracking-nav text-stone sm:inline"
              >
                Sort
              </label>
              <select
                id="catalog-sort"
                value={currentSort}
                onChange={(e) => handleSortChange(e.target.value)}
                className="h-9 border border-hairline bg-white px-3 text-xs text-obsidian focus:border-obsidian focus:outline-none"
              >
                {SORT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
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

      {/* Removable active filter chips */}
      {activeFilterCount > 0 ? (
        <div className="mb-8 flex flex-wrap items-center gap-2">
          {initialFilters.category ? (
            <button
              type="button"
              onClick={() =>
                handleApplyFilters({ ...initialFilters, category: "", subcategory: "" })
              }
              className="inline-flex items-center gap-1.5 border border-obsidian bg-obsidian px-3 py-1 text-[11px] capitalize text-white"
            >
              Category: {initialFilters.category.replace(/-/g, " ")}
              <X className="h-3 w-3" />
            </button>
          ) : null}
          {initialFilters.subcategory ? (
            <button
              type="button"
              onClick={() => handleApplyFilters({ ...initialFilters, subcategory: "" })}
              className="inline-flex items-center gap-1.5 border border-obsidian bg-obsidian px-3 py-1 text-[11px] capitalize text-white"
            >
              Subcategory: {initialFilters.subcategory.replace(/-/g, " ")}
              <X className="h-3 w-3" />
            </button>
          ) : null}
          {initialFilters.sizes.map((s) => (
            <button
              key={`size-${s}`}
              type="button"
              onClick={() =>
                handleApplyFilters({
                  ...initialFilters,
                  sizes: initialFilters.sizes.filter((item) => item !== s),
                })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] text-obsidian hover:border-obsidian"
            >
              Size: {s}
              <X className="h-3 w-3" />
            </button>
          ))}
          {initialFilters.colors.map((c) => (
            <button
              key={`color-${c}`}
              type="button"
              onClick={() =>
                handleApplyFilters({
                  ...initialFilters,
                  colors: initialFilters.colors.filter((item) => item !== c),
                })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] capitalize text-obsidian hover:border-obsidian"
            >
              Color: {c.replace(/-/g, " ")}
              <X className="h-3 w-3" />
            </button>
          ))}
          {initialFilters.productTypes.map((pt) => (
            <button
              key={`pt-${pt}`}
              type="button"
              onClick={() =>
                handleApplyFilters({
                  ...initialFilters,
                  productTypes: initialFilters.productTypes.filter((item) => item !== pt),
                })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] capitalize text-obsidian hover:border-obsidian"
            >
              Type: {pt.replace(/-/g, " ")}
              <X className="h-3 w-3" />
            </button>
          ))}
          {initialFilters.fits.map((f) => (
            <button
              key={`fit-${f}`}
              type="button"
              onClick={() =>
                handleApplyFilters({
                  ...initialFilters,
                  fits: initialFilters.fits.filter((item) => item !== f),
                })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] text-obsidian hover:border-obsidian"
            >
              Fit: {f}
              <X className="h-3 w-3" />
            </button>
          ))}
          {initialFilters.patterns.map((p) => (
            <button
              key={`pat-${p}`}
              type="button"
              onClick={() =>
                handleApplyFilters({
                  ...initialFilters,
                  patterns: initialFilters.patterns.filter((item) => item !== p),
                })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] text-obsidian hover:border-obsidian"
            >
              Pattern: {p}
              <X className="h-3 w-3" />
            </button>
          ))}
          {initialFilters.availability && initialFilters.availability !== "in_stock" ? (
            <button
              type="button"
              onClick={() => handleApplyFilters({ ...initialFilters, availability: "in_stock" })}
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] capitalize text-obsidian hover:border-obsidian"
            >
              Stock: {initialFilters.availability.replace(/_/g, " ")}
              <X className="h-3 w-3" />
            </button>
          ) : null}
          {initialFilters.minPrice || initialFilters.maxPrice ? (
            <button
              type="button"
              onClick={() =>
                handleApplyFilters({ ...initialFilters, minPrice: "", maxPrice: "" })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] text-obsidian hover:border-obsidian"
            >
              Price: ₹{initialFilters.minPrice || "0"} – ₹{initialFilters.maxPrice || "Any"}
              <X className="h-3 w-3" />
            </button>
          ) : null}
          <button
            type="button"
            onClick={handleClearAllFilters}
            className="ml-1 text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 hover:opacity-65"
          >
            Clear All
          </button>
        </div>
      ) : null}

      {isPending ? (
        <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="space-y-3">
              <div className="aspect-[3/4] animate-pulse bg-neutral-200" />
              <div className="h-3 w-1/3 animate-pulse bg-neutral-200" />
              <div className="h-4 w-3/4 animate-pulse bg-neutral-200" />
            </div>
          ))}
        </div>
      ) : data.items.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-20 text-center">
          <p className="font-display text-3xl text-obsidian">No matching garments</p>
          <p className="mx-auto mt-2 max-w-md text-sm text-stone">
            {searchQuery
              ? `We couldn't find active in-stock products matching “${searchQuery}”. Try another keyword or browse our categories.`
              : activeFilterCount > 0
                ? "No active products match your current filter selection."
                : "No active in-stock garments match this selection right now."}
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            {activeFilterCount > 0 ? (
              <Button onClick={handleClearAllFilters}>Clear All Filters</Button>
            ) : (
              <Link href="/collections/new-arrivals">
                <Button>View New Arrivals</Button>
              </Link>
            )}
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

      <FilterDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        facets={data.facets}
        categories={categories}
        showCategoryFilters={categories.length > 0}
        initialValues={initialFilters}
        onApply={handleApplyFilters}
        onClearAll={handleClearAllFilters}
      />
    </div>
  );
}
