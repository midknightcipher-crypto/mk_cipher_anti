"use client";

import { useEffect, useState, useTransition } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight, SlidersHorizontal, X } from "lucide-react";

import { FilterDrawer, type FilterValues } from "@/components/catalog/filter-drawer";
import { ProductCard } from "@/components/catalog/product-card";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import type { CategoryTree, ProductCard as ProductCardType, ProductListResponse } from "@/types/storefront";

interface CategoryBrowserProps {
  parentCategories: CategoryTree[];
  categorySlug: string;
  initialData: ProductListResponse;
  initialSubcategory: string;
  initialSort: string;
  initialFilters: FilterValues;
  showCounts?: boolean;
}

const SORT_OPTIONS = [
  { value: "newest", label: "Newest First" },
  { value: "price_asc", label: "Price: Low to High" },
  { value: "price_desc", label: "Price: High to Low" },
  { value: "popularity", label: "Popularity" },
  { value: "best_selling", label: "Best Selling" },
  { value: "rating", label: "Customer Rating" },
] as const;

export function CategoryBrowser({
  parentCategories,
  categorySlug,
  initialData,
  initialSubcategory,
  initialSort,
  initialFilters,
  showCounts = false,
}: CategoryBrowserProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isPending, startTransition] = useTransition();
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Support "Load More" smoothly while staying synced on navigation/filter changes
  const [items, setItems] = useState<ProductCardType[]>(initialData.items);
  const [loadedPage, setLoadedPage] = useState<number>(initialData.meta.page);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null);

  useEffect(() => {
    setItems(initialData.items);
    setLoadedPage(initialData.meta.page);
    setLoadMoreError(null);
  }, [initialData]);

  const category = initialData.category;
  const activeSub = initialData.active_subcategory;
  const selectedSubSlug = initialSubcategory || "all";

  const activeFilterCount =
    initialFilters.sizes.length +
    initialFilters.colors.length +
    initialFilters.productTypes.length +
    initialFilters.fits.length +
    initialFilters.patterns.length +
    (initialFilters.availability && initialFilters.availability !== "in_stock" ? 1 : 0) +
    (initialFilters.minPrice ? 1 : 0) +
    (initialFilters.maxPrice ? 1 : 0);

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
      router.push(qs ? `/categories/${categorySlug}?${qs}` : `/categories/${categorySlug}`, {
        scroll: false,
      });
    });
  };

  const handleSelectSubcategory = (slug: string) => {
    navigateWithParams({
      subcategory: slug === "all" ? null : slug,
      page: null,
    });
  };

  const handleSortChange = (sortBy: string) => {
    navigateWithParams({
      sort_by: sortBy === "newest" ? null : sortBy,
      page: null,
    });
  };

  const handleApplyFilters = (vals: FilterValues) => {
    navigateWithParams({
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
    navigateWithParams({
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

  const handleClearEverything = () => {
    startTransition(() => {
      router.push(`/categories/${categorySlug}`);
    });
  };

  const handleLoadMore = async () => {
    const nextPage = loadedPage + 1;
    setLoadingMore(true);
    setLoadMoreError(null);
    try {
      const qs = new URLSearchParams();
      qs.set("category", categorySlug);
      if (selectedSubSlug !== "all") qs.set("subcategory", selectedSubSlug);
      if (initialFilters.sizes.length) qs.set("size", initialFilters.sizes.join(","));
      if (initialFilters.colors.length) qs.set("color", initialFilters.colors.join(","));
      if (initialFilters.productTypes.length) {
        qs.set("product_type", initialFilters.productTypes.join(","));
      }
      if (initialFilters.fits.length) qs.set("fit", initialFilters.fits.join(","));
      if (initialFilters.patterns.length) qs.set("pattern", initialFilters.patterns.join(","));
      if (initialFilters.availability && initialFilters.availability !== "in_stock") {
        qs.set("availability", initialFilters.availability);
      }
      if (initialFilters.minPrice) qs.set("min_price", initialFilters.minPrice);
      if (initialFilters.maxPrice) qs.set("max_price", initialFilters.maxPrice);
      qs.set("sort_by", initialSort);
      qs.set("page", String(nextPage));
      qs.set("limit", String(initialData.meta.page_size));

      const more = await apiFetch<ProductListResponse>(`/products?${qs.toString()}`, {
        skipAuthRefresh: true,
      });
      setItems((prev) => {
        const seen = new Set(prev.map((p) => p.id));
        const unique = more.items.filter((p) => !seen.has(p.id));
        return [...prev, ...unique];
      });
      setLoadedPage(nextPage);
    } catch {
      setLoadMoreError("Could not load additional products. Please try again.");
    } finally {
      setLoadingMore(false);
    }
  };

  const bannerImage = activeSub?.image_url ?? category?.image_url ?? "/images/hero-banner.jpg";
  const displayTitle = activeSub ? `${activeSub.name} ${category?.name ?? ""}` : category?.name ?? "Category";
  const displayDesc = activeSub?.description ?? category?.description;

  return (
    <div>
      {/* Main Category Switcher (dynamic from PostgreSQL) */}
      {parentCategories.length > 0 ? (
        <div className="border-b border-hairline bg-white">
          <div className="container flex items-center gap-6 overflow-x-auto py-3">
            {parentCategories.map((pc) => {
              const isCurrent = pc.slug === categorySlug;
              return (
                <Link
                  key={pc.id}
                  href={`/categories/${pc.slug}`}
                  className={`shrink-0 border-b-2 pb-1 text-[11px] font-medium uppercase tracking-nav transition-colors ${
                    isCurrent
                      ? "border-obsidian text-obsidian"
                      : "border-transparent text-stone hover:text-obsidian"
                  }`}
                >
                  {pc.name}
                  {showCounts ? (
                    <span className="ml-1.5 text-[10px] text-stone/70">({pc.product_count})</span>
                  ) : null}
                </Link>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Editorial Category Banner */}
      <section className="relative min-h-[260px] overflow-hidden bg-obsidian sm:min-h-[320px]">
        <Image
          src={bannerImage}
          alt={displayTitle}
          fill
          priority
          sizes="100vw"
          className="object-cover object-center opacity-55"
        />
        <div
          className="absolute inset-0 bg-gradient-to-r from-obsidian/85 via-obsidian/55 to-obsidian/25"
          aria-hidden="true"
        />
        <div className="container relative flex min-h-[260px] flex-col justify-end py-10 text-white sm:min-h-[320px] sm:py-14">
          <nav
            aria-label="Breadcrumb"
            className="mb-4 flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-nav text-neutral-300"
          >
            <Link href="/" className="hover:text-white">
              Home
            </Link>
            <span>/</span>
            <Link href="/categories" className="hover:text-white">
              Categories
            </Link>
            {category ? (
              <>
                <span>/</span>
                <button
                  type="button"
                  onClick={() => handleSelectSubcategory("all")}
                  className="uppercase hover:text-white"
                >
                  {category.name}
                </button>
              </>
            ) : null}
            {activeSub ? (
              <>
                <span>/</span>
                <span className="text-white">{activeSub.name}</span>
              </>
            ) : null}
          </nav>

          <h1 className="font-display text-4xl font-normal sm:text-5xl lg:text-6xl">
            {displayTitle}
          </h1>
          {displayDesc ? (
            <p className="mt-2.5 max-w-2xl text-sm leading-relaxed text-neutral-200 sm:text-base">
              {displayDesc}
            </p>
          ) : null}
        </div>
      </section>

      {/* Circular Subcategory Navigation Strip */}
      {initialData.subcategories.length > 0 ? (
        <section className="border-b border-hairline bg-white">
          <div className="container py-7">
            <div className="flex items-start gap-5 overflow-x-auto pb-2 sm:gap-7">
              {/* "All" default option */}
              <button
                type="button"
                onClick={() => handleSelectSubcategory("all")}
                aria-pressed={selectedSubSlug === "all"}
                className="group flex w-20 shrink-0 flex-col items-center gap-2 text-center sm:w-24"
              >
                <div
                  className={`relative h-16 w-16 overflow-hidden rounded-full border-2 p-0.5 transition-all sm:h-20 sm:w-20 ${
                    selectedSubSlug === "all"
                      ? "border-obsidian"
                      : "border-hairline group-hover:border-stone"
                  }`}
                >
                  <div className="relative flex h-full w-full items-center justify-center overflow-hidden rounded-full bg-obsidian text-white">
                    {category?.image_url ? (
                      <>
                        <Image
                          src={category.image_url}
                          alt={`All ${category.name}`}
                          fill
                          sizes="80px"
                          className="object-cover opacity-50"
                        />
                        <span className="relative text-[10px] font-medium uppercase tracking-nav">
                          All
                        </span>
                      </>
                    ) : (
                      <span className="text-[10px] font-medium uppercase tracking-nav">All</span>
                    )}
                  </div>
                </div>
                <span
                  className={`text-[11px] font-medium leading-tight ${
                    selectedSubSlug === "all" ? "text-obsidian underline underline-offset-4" : "text-stone group-hover:text-obsidian"
                  }`}
                >
                  All
                </span>
                {showCounts ? (
                  <span className="text-[10px] text-stone/70">
                    {category?.product_count ?? initialData.meta.total_items}
                  </span>
                ) : null}
              </button>

              {initialData.subcategories.map((sub) => {
                const isSelected = selectedSubSlug === sub.slug;
                return (
                  <button
                    key={sub.id}
                    type="button"
                    onClick={() => handleSelectSubcategory(sub.slug)}
                    aria-pressed={isSelected}
                    className="group flex w-20 shrink-0 flex-col items-center gap-2 text-center sm:w-24"
                  >
                    <div
                      className={`relative h-16 w-16 overflow-hidden rounded-full border-2 p-0.5 transition-all sm:h-20 sm:w-20 ${
                        isSelected
                          ? "border-obsidian"
                          : "border-hairline group-hover:border-stone"
                      }`}
                    >
                      <div className="relative h-full w-full overflow-hidden rounded-full bg-[#EFEFEB]">
                        {sub.image_url ? (
                          <Image
                            src={sub.image_url}
                            alt={sub.name}
                            fill
                            sizes="80px"
                            className="object-cover transition-transform duration-500 group-hover:scale-105"
                          />
                        ) : (
                          <div className="flex h-full w-full items-center justify-center text-[10px] text-stone">
                            {sub.name.slice(0, 2).toUpperCase()}
                          </div>
                        )}
                      </div>
                    </div>
                    <span
                      className={`text-[11px] font-medium leading-tight ${
                        isSelected
                          ? "text-obsidian underline underline-offset-4"
                          : "text-stone group-hover:text-obsidian"
                      }`}
                    >
                      {sub.name}
                    </span>
                    {showCounts ? (
                      <span className="text-[10px] text-stone/70">{sub.product_count}</span>
                    ) : null}
                  </button>
                );
              })}
            </div>
          </div>
        </section>
      ) : null}

      {/* Toolbar: Product Count, Active Filter Chips, Filter Drawer Trigger, Sort */}
      <div className="container py-8 lg:py-12">
        <div className="mb-6 flex flex-col justify-between gap-4 border-b border-hairline pb-5 sm:flex-row sm:items-center">
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-xs font-medium uppercase tracking-nav text-obsidian">
              {initialData.meta.total_items}{" "}
              {initialData.meta.total_items === 1 ? "Product" : "Products"}
            </p>
            {activeSub ? (
              <span className="inline-flex items-center gap-1.5 border border-obsidian bg-obsidian px-2.5 py-1 text-[10px] uppercase tracking-nav text-white">
                {activeSub.name}
                <button
                  type="button"
                  aria-label={`Remove ${activeSub.name} filter`}
                  onClick={() => handleSelectSubcategory("all")}
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ) : null}
          </div>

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
                htmlFor="category-sort"
                className="hidden text-[11px] uppercase tracking-nav text-stone sm:inline"
              >
                Sort
              </label>
              <select
                id="category-sort"
                value={initialSort}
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

        {/* Removable active filter chips */}
        {activeFilterCount > 0 ? (
          <div className="mb-8 flex flex-wrap items-center gap-2">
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
                onClick={() =>
                  handleApplyFilters({
                    ...initialFilters,
                    availability: "in_stock",
                  })
                }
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
                  handleApplyFilters({
                    ...initialFilters,
                    minPrice: "",
                    maxPrice: "",
                  })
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

        {/* Product Grid / Pending Skeleton / Empty State */}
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
        ) : items.length === 0 ? (
          <div className="border border-hairline bg-white px-6 py-20 text-center">
            <p className="font-display text-3xl text-obsidian">No matching garments</p>
            <p className="mx-auto mt-2 max-w-md text-sm text-stone">
              No active in-stock products match your current subcategory and filter selection.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              {activeFilterCount > 0 || activeSub ? (
                <Button onClick={handleClearEverything}>Clear All Filters</Button>
              ) : (
                <Link href="/collections/all">
                  <Button>Browse All Essentials</Button>
                </Link>
              )}
            </div>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
              {items.map((product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>

            {loadMoreError ? (
              <p className="mt-6 text-center text-xs text-destructive">{loadMoreError}</p>
            ) : null}

            {/* Load More + Page Navigation */}
            <div className="mt-14 flex flex-col items-center gap-5 border-t border-hairline pt-8">
              <p className="text-[11px] uppercase tracking-nav text-stone">
                Showing {items.length} of {initialData.meta.total_items} products
              </p>

              {loadedPage < initialData.meta.total_pages ? (
                <Button
                  variant="outline"
                  size="lg"
                  disabled={loadingMore}
                  onClick={handleLoadMore}
                  className="min-w-52"
                >
                  {loadingMore ? "Loading..." : "Load More Products"}
                </Button>
              ) : null}

              {initialData.meta.total_pages > 1 ? (
                <div className="flex items-center gap-3">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={initialData.meta.page <= 1}
                    onClick={() =>
                      navigateWithParams({ page: String(initialData.meta.page - 1) })
                    }
                  >
                    <ChevronLeft className="mr-1 h-4 w-4" />
                    Prev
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
            </div>
          </>
        )}
      </div>

      <FilterDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        facets={initialData.facets}
        initialValues={initialFilters}
        onApply={handleApplyFilters}
        onClearAll={handleClearAllFilters}
      />
    </div>
  );
}
