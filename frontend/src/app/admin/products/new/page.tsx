"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import type {
  AdminCategory,
  AdminProductDetail,
  AdminTag,
} from "@/types/admin-catalog";

export default function AdminNewProductPage() {
  const router = useRouter();
  const [categories, setCategories] = useState<AdminCategory[]>([]);
  const [tags, setTags] = useState<AdminTag[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [skuPrefix, setSkuPrefix] = useState("");
  const [priceInr, setPriceInr] = useState("1999");
  const [comparePriceInr, setComparePriceInr] = useState("");
  const [status, setStatus] = useState<"draft" | "active" | "archived">("draft");
  const [isFeatured, setIsFeatured] = useState(false);
  const [isNewArrival, setIsNewArrival] = useState(true);
  const [shortDesc, setShortDesc] = useState("");
  const [description, setDescription] = useState("");
  const [fabric, setFabric] = useState("");
  const [care, setCare] = useState("");
  const [fitType, setFitType] = useState("");
  const [seoTitle, setSeoTitle] = useState("");
  const [seoDesc, setSeoDesc] = useState("");
  const [selectedTags, setSelectedTags] = useState<string[]>([]);

  useEffect(() => {
    void (async () => {
      try {
        const [cats, tagList] = await Promise.all([
          apiFetch<AdminCategory[]>("/admin/categories"),
          apiFetch<AdminTag[]>("/admin/tags"),
        ]);
        const activeCats = cats.filter((c) => c.is_active);
        setCategories(activeCats);
        if (activeCats[0]) setCategoryId(activeCats[0].id);
        setTags(tagList);
      } catch (err) {
        setError(err instanceof ApiClientError ? err.message : "Failed to load categories.");
      }
    })();
  }, []);

  const handleNameChange = (val: string) => {
    setName(val);
    if (!slug) {
      setSlug(
        val
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/^-|-$/g, ""),
      );
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const priceMinor = Math.round(Number(priceInr) * 100);
    const compareMinor = comparePriceInr.trim()
      ? Math.round(Number(comparePriceInr) * 100)
      : null;

    if (!name.trim() || !slug.trim() || !categoryId) {
      setError("Name, slug, and category are required.");
      return;
    }
    if (Number.isNaN(priceMinor) || priceMinor < 0) {
      setError("Please enter a valid non-negative price.");
      return;
    }
    if (compareMinor !== null && compareMinor < priceMinor) {
      setError("Original price must be greater than or equal to current price.");
      return;
    }

    setSaving(true);
    try {
      const created = await apiFetch<AdminProductDetail>("/admin/products", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          slug: slug.trim(),
          category_id: categoryId,
          sku_prefix: skuPrefix.trim() || null,
          base_price_minor: priceMinor,
          compare_at_price_minor: compareMinor,
          status,
          is_featured: isFeatured,
          is_new_arrival: isNewArrival,
          short_description: shortDesc.trim() || null,
          description: description.trim() || null,
          fabric_composition: fabric.trim() || null,
          care_instructions: care.trim() || null,
          fit_type: fitType.trim() || null,
          seo_title: seoTitle.trim() || null,
          seo_description: seoDesc.trim() || null,
          tag_ids: selectedTags,
        }),
      });
      router.push(`/admin/products/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not create product.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-8 border border-hairline bg-white p-6 md:p-8">
      <div className="flex items-center justify-between border-b border-hairline pb-4">
        <h2 className="font-display text-2xl text-obsidian">Add New Product</h2>
        <Link href="/admin/products" className="text-xs uppercase tracking-nav text-stone hover:text-obsidian">
          Cancel
        </Link>
      </div>

      {error ? <p className="text-xs text-destructive">{error}</p> : null}

      <div className="grid gap-5 md:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="np-name">Product Name</Label>
          <Input id="np-name" value={name} onChange={(e) => handleNameChange(e.target.value)} required />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-slug">URL Slug</Label>
          <Input id="np-slug" value={slug} onChange={(e) => setSlug(e.target.value)} required />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-cat">Category / Subcategory</Label>
          <select
            id="np-cat"
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="flex h-10 w-full border border-input bg-white px-3 text-sm"
          >
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.parent_id ? `↳ ${c.name}` : c.name} ({c.slug})
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-sku">SKU Prefix</Label>
          <Input id="np-sku" value={skuPrefix} onChange={(e) => setSkuPrefix(e.target.value)} placeholder="MC-TS-101" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-price">Current Price (INR ₹)</Label>
          <Input id="np-price" type="number" min="0" value={priceInr} onChange={(e) => setPriceInr(e.target.value)} required />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-compare">Original Price (INR ₹, optional)</Label>
          <Input id="np-compare" type="number" min="0" value={comparePriceInr} onChange={(e) => setComparePriceInr(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-status">Status</Label>
          <select
            id="np-status"
            value={status}
            onChange={(e) => setStatus(e.target.value as "draft" | "active" | "archived")}
            className="flex h-10 w-full border border-input bg-white px-3 text-sm"
          >
            <option value="draft">Draft (hidden)</option>
            <option value="active">Active (storefront)</option>
            <option value="archived">Archived</option>
          </select>
        </div>
        <div className="flex items-end gap-6 pb-2 text-xs">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={isNewArrival} onChange={(e) => setIsNewArrival(e.target.checked)} />
            New Arrival
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={isFeatured} onChange={(e) => setIsFeatured(e.target.checked)} />
            Featured
          </label>
        </div>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="space-y-1.5 md:col-span-2">
          <Label htmlFor="np-short">Short Description</Label>
          <Input id="np-short" value={shortDesc} onChange={(e) => setShortDesc(e.target.value)} />
        </div>
        <div className="space-y-1.5 md:col-span-2">
          <Label htmlFor="np-desc">Full Description</Label>
          <textarea
            id="np-desc"
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="flex w-full border border-input bg-transparent px-3 py-2 text-sm"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-fabric">Fabric Composition</Label>
          <Input id="np-fabric" value={fabric} onChange={(e) => setFabric(e.target.value)} placeholder="100% Organic Cotton, 280 GSM" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-fit">Fit Type</Label>
          <Input id="np-fit" value={fitType} onChange={(e) => setFitType(e.target.value)} placeholder="Oversized Boxy Fit" />
        </div>
        <div className="space-y-1.5 md:col-span-2">
          <Label htmlFor="np-care">Care Instructions</Label>
          <Input id="np-care" value={care} onChange={(e) => setCare(e.target.value)} />
        </div>
      </div>

      {tags.length > 0 ? (
        <div className="space-y-2">
          <Label>Tags / Product Types</Label>
          <div className="flex flex-wrap gap-2">
            {tags.map((t) => {
              const checked = selectedTags.includes(t.id);
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() =>
                    setSelectedTags((prev) =>
                      checked ? prev.filter((id) => id !== t.id) : [...prev, t.id],
                    )
                  }
                  className={`border px-3 py-1.5 text-xs ${
                    checked ? "border-obsidian bg-obsidian text-white" : "border-hairline bg-white text-obsidian"
                  }`}
                >
                  {t.name}
                </button>
              );
            })}
          </div>
        </div>
      ) : null}

      <div className="grid gap-5 border-t border-hairline pt-6 md:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="np-seo-title">SEO Title</Label>
          <Input id="np-seo-title" value={seoTitle} onChange={(e) => setSeoTitle(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="np-seo-desc">SEO Description</Label>
          <Input id="np-seo-desc" value={seoDesc} onChange={(e) => setSeoDesc(e.target.value)} />
        </div>
      </div>

      <Button type="submit" size="lg" disabled={saving}>
        {saving ? "Creating..." : "Create Product & Manage Variants →"}
      </Button>
    </form>
  );
}
