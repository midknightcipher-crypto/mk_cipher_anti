"use client";

import { FormEvent, useEffect, useState, useTransition } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight, Clock, Search, SlidersHorizontal, X } from "lucide-react";

import { FilterDrawer, type FilterValues } from "@/components/catalog/filter-drawer";
import { ProductCard } from "@/components/catalog/product-card";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import type {
  CategoryTree,
  ProductListResponse,
  RecentSearchItem,
  SearchSuggestionsResponse,
} from "@/types/storefront";

interface SearchDiscoveryViewProps {
  initialData: ProductListResponse;
  categories: CategoryTree[];
  initialQuery: string;
  initialSort: string;
  initialFilters: FilterValues;
}

const SORT_OPTIONS = [
  { value: "newest", label: "Newest First" },
  { value: "price_asc", label: "Price: Low to High" },
  { value: "price_desc", label: "Price: High to Low" },
  { value: "popularity", label: "Popularity" },
  { value: "best_selling", label: "Best Selling" },
  { value: "rating", label: "Customer Rating" },
] as const;

export function SearchDiscoveryView({
  initialData,
  categories,
  initialQuery,
  initialSort,
  initialFilters,
}: SearchDiscoveryViewProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isPending, startTransition] = useTransition();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [queryInput, setQueryInput] = useState(initialQuery);
  const [recentSearches, setRecentSearches] = useState<RecentSearchItem[]>([]);
  const [suggestions, setSuggestions] = useState<SearchSuggestionsResponse | null>(null);
  const [showSuggest, setShowSuggest] = useState(false);

  useEffect(() => {
    setQueryInput(initialQuery);
  }, [initialQuery]);

  // Load recent searches and persist current non-empty query
  useEffect(() => {
    let active = true;
    const syncHistory = async () => {
      if (initialQuery.trim()) {
        await apiFetch("/search/recent", {
          method: "POST",
          body: JSON.stringify({ query: initialQuery.trim() }),
          skipAuthRefresh: true,
        }).catch(() => undefined);
      }
      try {
        const list = await apiFetch<RecentSearchItem[]>("/search/recent?limit=8", {
          skipAuthRefresh: true,
        });
        if (active) setRecentSearches(list);
      } catch {
        if (active) setRecentSearches([]);
      }
    };
    void syncHistory();
    return () => {
      active = false;
    };
  }, [initialQuery]);

  // Live autocomplete while typing on /search
  useEffect(() => {
    const trimmed = queryInput.trim();
    if (!showSuggest) return;
    const timer = setTimeout(() => {
      void apiFetch<SearchSuggestionsResponse>(
        `/search/suggestions?q=${encodeURIComponent(trimmed)}&limit=5`,
        { skipAuthRefresh: true },
      )
        .then(setSuggestions)
        .catch(() => setSuggestions(null));
    }, 180);
    return () => clearTimeout(timer);
  }, [queryInput, showSuggest]);

  const navigateWithParams = (updates: Record<string, string | null>) => {
    const params = new URLSearchParams(searchParams.toString());
    Object.entries(updates).forEach(([key, val]) => {
      if (!val || val === "all") {
        params.delete(key);
      } else {
        params.set(key, val);
      }
    });
    const qs = params.toString();
    startTransition(() => {
      router.push(qs ? `/search?${qs}` : "/search", { scroll: false });
    });
  };

  const handleSubmitSearch = (e: FormEvent) => {
    e.preventDefault();
    setShowSuggest(false);
    navigateWithParams({ q: queryInput.trim() || null, page: null });
  };

  const handleClearSearch = () => {
    setQueryInput("");
    setShowSuggest(false);
    navigateWithParams({ q: null, page: null });
  };

  const handleApplyFilters = (vals: FilterValues) => {
    navigateWithParams({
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
    startTransition(() => {
      const q = initialQuery.trim();
      router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
    });
  };

  const handleClearAllIncludingSearch = () => {
    setQueryInput("");
    startTransition(() => {
      router.push("/search");
    });
  };

  const handleRemoveRecent = async (q: string) => {
    await apiFetch(`/search/recent?q=${encodeURIComponent(q)}`, {
      method: "DELETE",
      skipAuthRefresh: true,
    }).catch(() => undefined);
    setRecentSearches((prev) => prev.filter((item) => item.query !== q));
  };

  const handleClearRecentAll = async () => {
    await apiFetch("/search/recent", {
      method: "DELETE",
      skipAuthRefresh: true,
    }).catch(() => undefined);
    setRecentSearches([]);
  };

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

  return (
    <div className="container py-12 lg:py-16">
      <div className="mb-10 border-b border-hairline pb-8">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Product Discovery
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
          {initialQuery ? `Search: “${initialQuery}”` : "Search & Discover"}
        </h1>
        <p className="mt-2 text-sm text-stone">
          Search active garments by name, SKU, category, or description. Combine filters freely.
        </p>

        {/* Search bar with autocomplete & Clear Search */}
        <div className="relative mt-6 max-w-2xl">
          <form onSubmit={handleSubmitSearch} className="flex border border-obsidian bg-white">
            <div className="flex flex-1 items-center px-4">
              <Search className="mr-3 h-4 w-4 shrink-0 text-stone" />
              <input
                type="search"
                value={queryInput}
                onFocus={() => setShowSuggest(true)}
                onBlur={() => setTimeout(() => setShowSuggest(false), 180)}
                onChange={(e) => {
                  setQueryInput(e.target.value);
                  setShowSuggest(true);
                }}
                placeholder="Search T-shirts, shirts, jeans, MC-TS-001, selvedge..."
                className="h-12 w-full bg-transparent text-sm text-obsidian placeholder:text-stone focus:outline-none"
              />
              {queryInput ? (
                <button
                  type="button"
                  onClick={handleClearSearch}
                  aria-label="Clear search"
                  className="ml-2 text-xs uppercase tracking-nav text-stone hover:text-obsidian"
                >
                  Clear
                </button>
              ) : null}
            </div>
            <Button type="submit" className="h-12 rounded-none px-7">
              Search
            </Button>
          </form>

          {showSuggest && suggestions && (suggestions.products.length > 0 || suggestions.categories.length > 0) ? (
            <div className="absolute inset-x-0 top-full z-20 border border-t-0 border-obsidian bg-white p-4 shadow-xl">
              {suggestions.categories.length > 0 ? (
                <div className="mb-3 flex flex-wrap gap-2">
                  {suggestions.categories.map((cat) => (
                    <Link
                      key={cat.id}
                      href={
                        cat.parent_slug
                          ? `/categories/${cat.parent_slug}?subcategory=${cat.slug}`
                          : `/categories/${cat.slug}`
                      }
                      className="border border-hairline px-2.5 py-1 text-[11px] text-obsidian hover:border-obsidian"
                    >
                      {cat.name}
                    </Link>
                  ))}
                </div>
              ) : null}
              {suggestions.products.length > 0 ? (
                <ul className="divide-y divide-hairline">
                  {suggestions.products.map((prod) => (
                    <li key={prod.id}>
                      <Link
                        href={`/products/${prod.slug}`}
                        className="flex items-center justify-between py-2 text-xs hover:text-stone"
                      >
                        <span className="font-medium text-obsidian">{prod.name}</span>
                        <span className="text-[11px] text-stone">
                          {prod.category_name}
                          {prod.sku_prefix ? ` · ${prod.sku_prefix}` : ""}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
        </div>

        {/* Recent Search History */}
        {recentSearches.length > 0 ? (
          <div className="mt-5 flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-nav text-stone">
              <Clock className="h-3 w-3" />
              Recent:
            </span>
            {recentSearches.map((item) => (
              <span
                key={item.id}
                className="inline-flex items-center gap-1.5 border border-hairline bg-white px-2.5 py-1 text-[11px] text-obsidian"
              >
                <button
                  type="button"
                  onClick={() => {
                    setQueryInput(item.query);
                    navigateWithParams({ q: item.query, page: null });
                  }}
                  className="hover:underline"
                >
                  {item.query}
                </button>
                <button
                  type="button"
                  aria-label={`Remove recent search ${item.query}`}
                  onClick={() => void handleRemoveRecent(item.query)}
                  className="text-stone hover:text-obsidian"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
            <button
              type="button"
              onClick={() => void handleClearRecentAll()}
              className="ml-1 text-[10px] uppercase tracking-nav text-stone underline hover:text-obsidian"
            >
              Clear History
            </button>
          </div>
        ) : null}
      </div>

      {/* Toolbar */}
      <div className="mb-6 flex flex-col justify-between gap-4 border-b border-hairline pb-5 sm:flex-row sm:items-center">
        <p className="text-xs font-medium uppercase tracking-nav text-obsidian">
          {initialData.meta.total_items}{" "}
          {initialData.meta.total_items === 1 ? "Product" : "Products"}
          {initialQuery ? ` for “${initialQuery}”` : ""}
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
              <span className="inline-flex h-4 min-w-4 items-center justify-center bg-obsidian px-1 text-[10px] text-white">
                {activeFilterCount}
              </span>
            ) : null}
          </Button>

          <div className="flex items-center gap-2">
            <label
              htmlFor="search-sort"
              className="hidden text-[11px] uppercase tracking-nav text-stone sm:inline"
            >
              Sort
            </label>
            <select
              id="search-sort"
              value={initialSort}
              onChange={(e) =>
                navigateWithParams({
                  sort_by: e.target.value === "newest" ? null : e.target.value,
                  page: null,
                })
              }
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

      {/* Active Filter Chips */}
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
                  sizes: initialFilters.sizes.filter((i) => i !== s),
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
                  colors: initialFilters.colors.filter((i) => i !== c),
                })
              }
              className="inline-flex items-center gap-1.5 border border-hairline bg-white px-3 py-1 text-[11px] capitalize text-obsidian hover:border-obsidian"
            >
              Color: {c.replace(/-/g, " ")}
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
                  fits: initialFilters.fits.filter((i) => i !== f),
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
                  patterns: initialFilters.patterns.filter((i) => i !== p),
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

      {/* Grid / Pending / No Results */}
      {isPending ? (
        <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div key={idx} className="space-y-3">
              <div className="aspect-[3/4] animate-pulse bg-neutral-200" />
              <div className="h-3 w-1/3 animate-pulse bg-neutral-200" />
              <div className="h-4 w-3/4 animate-pulse bg-neutral-200" />
            </div>
          ))}
        </div>
      ) : initialData.items.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-20 text-center">
          <p className="font-display text-3xl text-obsidian">No results found</p>
          <p className="mx-auto mt-2 max-w-md text-sm text-stone">
            {initialQuery
              ? `We couldn't find active products matching “${initialQuery}” with the selected filters.`
              : "No active products match your selected filters."}
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Button onClick={handleClearAllIncludingSearch}>Clear Search &amp; Filters</Button>
            <Link
              href={
                initialQuery
                  ? `/categories?from=search&q=${encodeURIComponent(initialQuery)}`
                  : "/categories?from=search"
              }
            >
              <Button variant="outline">Browse Categories</Button>
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
            {initialData.items.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>

          {initialData.meta.total_pages > 1 ? (
            <div className="mt-14 flex items-center justify-center gap-4 border-t border-hairline pt-8">
              <Button
                variant="outline"
                size="sm"
                disabled={initialData.meta.page <= 1}
                onClick={() =>
                  navigateWithParams({ page: String(initialData.meta.page - 1) })
                }
              >
                <ChevronLeft className="mr-1 h-4 w-4" />
                Previous
              </Button>
              <span className="text-xs uppercase tracking-nav text-stone">
                Page {initialData.meta.page} of {initialData.meta.total_pages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={initialData.meta.page >= initialData.meta.total_pages}
                onClick={() =>
                  navigateWithParams({ page: String(initialData.meta.page + 1) })
                }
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
        facets={initialData.facets}
        categories={categories}
        showCategoryFilters
        initialValues={initialFilters}
        onApply={handleApplyFilters}
        onClearAll={handleClearAllFilters}
      />
    </div>
  );
}
