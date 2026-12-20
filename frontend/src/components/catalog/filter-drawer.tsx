"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatMoney } from "@/lib/format";
import type { CatalogFacets, CategoryTree } from "@/types/storefront";

export interface FilterValues {
  category?: string;
  subcategory?: string;
  sizes: string[];
  colors: string[];
  productTypes: string[];
  fits: string[];
  patterns: string[];
  availability: string;
  minPrice: string;
  maxPrice: string;
}

interface FilterDrawerProps {
  open: boolean;
  onClose: () => void;
  facets: CatalogFacets;
  categories?: CategoryTree[];
  showCategoryFilters?: boolean;
  initialValues: FilterValues;
  onApply: (values: FilterValues) => void;
  onClearAll: () => void;
}

const PRICE_PRESETS = [
  { label: "Under ₹2,000", min: "", max: "2000" },
  { label: "₹2,000 – ₹4,000", min: "2000", max: "4000" },
  { label: "₹4,000+", min: "4000", max: "" },
] as const;

export function FilterDrawer({
  open,
  onClose,
  facets,
  categories = [],
  showCategoryFilters = false,
  initialValues,
  onApply,
  onClearAll,
}: FilterDrawerProps) {
  const [draft, setDraft] = useState<FilterValues>(initialValues);
  const [priceError, setPriceError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setDraft(initialValues);
      setPriceError(null);
      document.body.style.overflow = "hidden";
      const onKeyDown = (e: KeyboardEvent) => {
        if (e.key === "Escape") onClose();
      };
      window.addEventListener("keydown", onKeyDown);
      return () => {
        document.body.style.overflow = "";
        window.removeEventListener("keydown", onKeyDown);
      };
    }
  }, [open, initialValues, onClose]);

  if (!open) return null;

  const toggleInList = (
    key: "sizes" | "colors" | "productTypes" | "fits" | "patterns",
    value: string,
  ) => {
    setDraft((prev) => {
      const exists = prev[key].includes(value);
      return {
        ...prev,
        [key]: exists ? prev[key].filter((item) => item !== value) : [...prev[key], value],
      };
    });
  };

  const selectedParentCat = categories.find((c) => c.slug === draft.category);

  const handleApply = () => {
    const minVal = draft.minPrice.trim() ? Number(draft.minPrice) : null;
    const maxVal = draft.maxPrice.trim() ? Number(draft.maxPrice) : null;
    if (minVal !== null && Number.isNaN(minVal)) {
      setPriceError("Minimum price must be a valid number.");
      return;
    }
    if (maxVal !== null && Number.isNaN(maxVal)) {
      setPriceError("Maximum price must be a valid number.");
      return;
    }
    if (minVal !== null && minVal < 0) {
      setPriceError("Minimum price cannot be negative.");
      return;
    }
    if (maxVal !== null && maxVal < 0) {
      setPriceError("Maximum price cannot be negative.");
      return;
    }
    if (minVal !== null && maxVal !== null && minVal > maxVal) {
      setPriceError("Minimum price cannot exceed maximum price.");
      return;
    }
    setPriceError(null);
    onApply(draft);
    onClose();
  };

  const handleClear = () => {
    const empty: FilterValues = {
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
    setDraft(empty);
    setPriceError(null);
    onClearAll();
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label="Filter products"
    >
      <button
        type="button"
        onClick={onClose}
        aria-label="Close filters"
        className="absolute inset-0 bg-obsidian/45 backdrop-blur-[2px]"
      />

      <aside className="relative flex h-full w-full max-w-md flex-col border-l border-hairline bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-hairline px-6 py-5">
          <div>
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              Filters
            </h2>
            <p className="mt-0.5 text-[11px] text-stone">
              Refine by category, price, size, color, fit, pattern, or stock
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close filter drawer"
            className="inline-flex h-8 w-8 items-center justify-center text-obsidian transition-colors hover:bg-alabaster"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 divide-y divide-hairline overflow-y-auto px-6 py-2">
          {/* Category & Subcategory (used on /search) */}
          {showCategoryFilters && categories.length > 0 ? (
            <section className="space-y-3 py-5">
              <h3 className="text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Category
              </h3>
              <div className="grid gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="filter-category" className="text-[11px] text-stone">
                    Main Category
                  </Label>
                  <select
                    id="filter-category"
                    value={draft.category ?? ""}
                    onChange={(e) =>
                      setDraft((prev) => ({
                        ...prev,
                        category: e.target.value,
                        subcategory: "",
                      }))
                    }
                    className="h-10 w-full border border-hairline bg-white px-3 text-xs text-obsidian focus:border-obsidian focus:outline-none"
                  >
                    <option value="">All Categories</option>
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.slug}>
                        {cat.name} ({cat.product_count})
                      </option>
                    ))}
                  </select>
                </div>

                {selectedParentCat && selectedParentCat.subcategories.length > 0 ? (
                  <div className="space-y-1.5">
                    <Label htmlFor="filter-subcategory" className="text-[11px] text-stone">
                      Subcategory
                    </Label>
                    <select
                      id="filter-subcategory"
                      value={draft.subcategory ?? ""}
                      onChange={(e) =>
                        setDraft((prev) => ({
                          ...prev,
                          subcategory: e.target.value,
                        }))
                      }
                      className="h-10 w-full border border-hairline bg-white px-3 text-xs text-obsidian focus:border-obsidian focus:outline-none"
                    >
                      <option value="">All {selectedParentCat.name}</option>
                      {selectedParentCat.subcategories.map((sub) => (
                        <option key={sub.id} value={sub.slug}>
                          {sub.name} ({sub.product_count})
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}
              </div>
            </section>
          ) : null}

          {/* Availability */}
          <section className="py-5">
            <h3 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
              Availability
            </h3>
            <div className="grid grid-cols-3 gap-2">
              {[
                { value: "in_stock", label: "In Stock", count: facets.availability?.in_stock },
                { value: "all", label: "All Active", count: facets.availability?.all },
                { value: "out_of_stock", label: "Out of Stock", count: facets.availability?.out_of_stock },
              ].map((opt) => {
                const selected = draft.availability === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setDraft((prev) => ({ ...prev, availability: opt.value }))}
                    className={`border px-2 py-2 text-center text-[11px] transition-colors ${
                      selected
                        ? "border-obsidian bg-obsidian text-white"
                        : "border-hairline bg-white text-obsidian hover:border-obsidian"
                    }`}
                  >
                    <span className="block font-medium">{opt.label}</span>
                    {opt.count !== undefined ? (
                      <span className={`text-[10px] ${selected ? "text-neutral-300" : "text-stone"}`}>
                        ({opt.count})
                      </span>
                    ) : null}
                  </button>
                );
              })}
            </div>
          </section>

          {/* Price Range */}
          <section className="py-5">
            <div className="mb-3 flex items-baseline justify-between">
              <h3 className="text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Price Range (INR)
              </h3>
              {facets.price_range.max_minor > 0 ? (
                <span className="text-[11px] text-stone">
                  {formatMoney(facets.price_range.min_minor)} –{" "}
                  {formatMoney(facets.price_range.max_minor)}
                </span>
              ) : null}
            </div>

            <div className="mb-3 flex flex-wrap gap-2">
              {PRICE_PRESETS.map((preset) => {
                const active =
                  draft.minPrice === preset.min && draft.maxPrice === preset.max;
                return (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() =>
                      setDraft((prev) => ({
                        ...prev,
                        minPrice: preset.min,
                        maxPrice: preset.max,
                      }))
                    }
                    className={`border px-3 py-1.5 text-[11px] transition-colors ${
                      active
                        ? "border-obsidian bg-obsidian text-white"
                        : "border-hairline bg-white text-charcoal hover:border-obsidian"
                    }`}
                  >
                    {preset.label}
                  </button>
                );
              })}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="filter-min-price" className="text-[11px] text-stone">
                  Min (₹)
                </Label>
                <Input
                  id="filter-min-price"
                  type="number"
                  min={0}
                  placeholder="0"
                  value={draft.minPrice}
                  onChange={(e) =>
                    setDraft((prev) => ({ ...prev, minPrice: e.target.value }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="filter-max-price" className="text-[11px] text-stone">
                  Max (₹)
                </Label>
                <Input
                  id="filter-max-price"
                  type="number"
                  min={0}
                  placeholder="10000"
                  value={draft.maxPrice}
                  onChange={(e) =>
                    setDraft((prev) => ({ ...prev, maxPrice: e.target.value }))
                  }
                />
              </div>
            </div>
            {priceError ? <p className="mt-2 text-xs text-destructive">{priceError}</p> : null}
          </section>

          {/* Size Filter */}
          {facets.sizes.length > 0 ? (
            <section className="py-5">
              <h3 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Size
              </h3>
              <div className="grid grid-cols-3 gap-2">
                {facets.sizes.map((size) => {
                  const selected = draft.sizes.includes(size.code);
                  return (
                    <button
                      key={size.code}
                      type="button"
                      onClick={() => toggleInList("sizes", size.code)}
                      className={`flex items-center justify-between border px-3 py-2.5 text-xs transition-colors ${
                        selected
                          ? "border-obsidian bg-obsidian text-white"
                          : "border-hairline bg-white text-obsidian hover:border-obsidian"
                      }`}
                    >
                      <span className="font-medium uppercase">{size.code}</span>
                      <span className={`text-[10px] ${selected ? "text-neutral-300" : "text-stone"}`}>
                        {size.count}
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>
          ) : null}

          {/* Color Filter */}
          {facets.colors.length > 0 ? (
            <section className="py-5">
              <h3 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Color
              </h3>
              <div className="grid grid-cols-2 gap-2">
                {facets.colors.map((color) => {
                  const selected = draft.colors.includes(color.slug);
                  return (
                    <button
                      key={color.slug}
                      type="button"
                      onClick={() => toggleInList("colors", color.slug)}
                      className={`flex items-center justify-between border px-3 py-2 text-left text-xs transition-colors ${
                        selected
                          ? "border-obsidian bg-obsidian text-white"
                          : "border-hairline bg-white text-obsidian hover:border-obsidian"
                      }`}
                    >
                      <span className="flex items-center gap-2 truncate">
                        <span
                          className="h-3.5 w-3.5 shrink-0 rounded-full border border-black/20"
                          style={{ backgroundColor: color.hex_code }}
                        />
                        <span className="truncate">{color.name}</span>
                      </span>
                      <span className={`ml-1 text-[10px] ${selected ? "text-neutral-300" : "text-stone"}`}>
                        {color.count}
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>
          ) : null}

          {/* Fit Filter */}
          {facets.fits && facets.fits.length > 0 ? (
            <section className="py-5">
              <h3 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Fit
              </h3>
              <div className="flex flex-wrap gap-2">
                {facets.fits.map((fit) => {
                  const selected = draft.fits.includes(fit.value);
                  return (
                    <button
                      key={fit.value}
                      type="button"
                      onClick={() => toggleInList("fits", fit.value)}
                      className={`inline-flex items-center gap-1.5 border px-3 py-2 text-xs transition-colors ${
                        selected
                          ? "border-obsidian bg-obsidian text-white"
                          : "border-hairline bg-white text-obsidian hover:border-obsidian"
                      }`}
                    >
                      <span>{fit.value}</span>
                      <span className={`text-[10px] ${selected ? "text-neutral-300" : "text-stone"}`}>
                        ({fit.count})
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>
          ) : null}

          {/* Pattern Filter */}
          {facets.patterns && facets.patterns.length > 0 ? (
            <section className="py-5">
              <h3 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Pattern
              </h3>
              <div className="flex flex-wrap gap-2">
                {facets.patterns.map((pat) => {
                  const selected = draft.patterns.includes(pat.value);
                  return (
                    <button
                      key={pat.value}
                      type="button"
                      onClick={() => toggleInList("patterns", pat.value)}
                      className={`inline-flex items-center gap-1.5 border px-3 py-2 text-xs transition-colors ${
                        selected
                          ? "border-obsidian bg-obsidian text-white"
                          : "border-hairline bg-white text-obsidian hover:border-obsidian"
                      }`}
                    >
                      <span>{pat.value}</span>
                      <span className={`text-[10px] ${selected ? "text-neutral-300" : "text-stone"}`}>
                        ({pat.count})
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>
          ) : null}

          {/* Product Type Filter */}
          {facets.product_types.length > 0 ? (
            <section className="py-5">
              <h3 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                Product Type
              </h3>
              <div className="flex flex-wrap gap-2">
                {facets.product_types.map((pt) => {
                  const selected = draft.productTypes.includes(pt.slug);
                  return (
                    <button
                      key={pt.slug}
                      type="button"
                      onClick={() => toggleInList("productTypes", pt.slug)}
                      className={`inline-flex items-center gap-1.5 border px-3.5 py-2 text-xs transition-colors ${
                        selected
                          ? "border-obsidian bg-obsidian text-white"
                          : "border-hairline bg-white text-obsidian hover:border-obsidian"
                      }`}
                    >
                      <span>{pt.name}</span>
                      <span className={`text-[10px] ${selected ? "text-neutral-300" : "text-stone"}`}>
                        ({pt.count})
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>
          ) : null}
        </div>

        <div className="flex items-center gap-3 border-t border-hairline bg-alabaster px-6 py-4">
          <Button variant="outline" className="flex-1" onClick={handleClear}>
            Clear All
          </Button>
          <Button className="flex-1" onClick={handleApply}>
            Apply Filters
          </Button>
        </div>
      </aside>
    </div>
  );
}
