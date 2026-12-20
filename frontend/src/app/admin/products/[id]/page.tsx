"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Archive, ExternalLink, Plus, Star, Trash2, Upload } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type {
  AdminCategory,
  AdminColor,
  AdminMediaStatus,
  AdminProductDetail,
  AdminSize,
  AdminTag,
} from "@/types/admin-catalog";

export default function AdminEditProductPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  const [product, setProduct] = useState<AdminProductDetail | null>(null);
  const [categories, setCategories] = useState<AdminCategory[]>([]);
  const [sizes, setSizes] = useState<AdminSize[]>([]);
  const [colors, setColors] = useState<AdminColor[]>([]);
  const [tags, setTags] = useState<AdminTag[]>([]);
  const [mediaStatus, setMediaStatus] = useState<AdminMediaStatus | null>(null);

  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Core edit state
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [skuPrefix, setSkuPrefix] = useState("");
  const [priceInr, setPriceInr] = useState("");
  const [compareInr, setCompareInr] = useState("");
  const [status, setStatus] = useState<"draft" | "active" | "archived">("draft");
  const [isFeatured, setIsFeatured] = useState(false);
  const [isNewArrival, setIsNewArrival] = useState(false);
  const [shortDesc, setShortDesc] = useState("");
  const [description, setDescription] = useState("");
  const [fabric, setFabric] = useState("");
  const [care, setCare] = useState("");
  const [fitType, setFitType] = useState("");
  const [modelInfo, setModelInfo] = useState("");
  const [seoTitle, setSeoTitle] = useState("");
  const [seoDesc, setSeoDesc] = useState("");
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [savingCore, setSavingCore] = useState(false);

  // New variant form
  const [varSizeId, setVarSizeId] = useState("");
  const [varColorId, setVarColorId] = useState("");
  const [varSku, setVarSku] = useState("");
  const [varStock, setVarStock] = useState("10");
  const [varPriceOverride, setVarPriceOverride] = useState("");
  const [addingVariant, setAddingVariant] = useState(false);

  // Image upload form
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadColorId, setUploadColorId] = useState("");
  const [uploadAlt, setUploadAlt] = useState("");
  const [uploading, setUploading] = useState(false);

  const hydrateForm = (p: AdminProductDetail) => {
    setProduct(p);
    setName(p.name);
    setSlug(p.slug);
    setCategoryId(p.category_id);
    setSkuPrefix(p.sku_prefix ?? "");
    setPriceInr(String(p.base_price_minor / 100));
    setCompareInr(p.compare_at_price_minor ? String(p.compare_at_price_minor / 100) : "");
    setStatus(p.status);
    setIsFeatured(p.is_featured);
    setIsNewArrival(p.is_new_arrival);
    setShortDesc(p.short_description ?? "");
    setDescription(p.description ?? "");
    setFabric(p.fabric_composition ?? "");
    setCare(p.care_instructions ?? "");
    setFitType(p.fit_type ?? "");
    setModelInfo(p.model_info ?? "");
    setSeoTitle(p.seo_title ?? "");
    setSeoDesc(p.seo_description ?? "");
    setSelectedTags(p.tag_ids);
  };

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [p, cats, szs, cols, tgs, mstat] = await Promise.all([
        apiFetch<AdminProductDetail>(`/admin/products/${id}`),
        apiFetch<AdminCategory[]>("/admin/categories"),
        apiFetch<AdminSize[]>("/admin/sizes"),
        apiFetch<AdminColor[]>("/admin/colors"),
        apiFetch<AdminTag[]>("/admin/tags"),
        apiFetch<AdminMediaStatus>("/admin/media/status"),
      ]);
      hydrateForm(p);
      setCategories(cats.filter((c) => c.is_active));
      setSizes(szs);
      setColors(cols);
      setTags(tgs);
      setMediaStatus(mstat);
      if (szs[0] && !varSizeId) setVarSizeId(szs[0].id);
      if (cols[0] && !varColorId) setVarColorId(cols[0].id);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load product.");
    } finally {
      setLoading(false);
    }
  }, [id, varColorId, varSizeId]);

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const handleSaveCore = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    const priceMinor = Math.round(Number(priceInr) * 100);
    const compareMinor = compareInr.trim() ? Math.round(Number(compareInr) * 100) : null;
    if (compareMinor !== null && compareMinor < priceMinor) {
      setError("Original price must be greater than or equal to current price.");
      return;
    }
    setSavingCore(true);
    try {
      const updated = await apiFetch<AdminProductDetail>(`/admin/products/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          name: name.trim(),
          slug: slug.trim(),
          category_id: categoryId,
          sku_prefix: skuPrefix.trim() || null,
          base_price_minor: priceMinor,
          compare_at_price_minor: compareMinor,
          clear_compare_at_price: compareMinor === null,
          status,
          is_featured: isFeatured,
          is_new_arrival: isNewArrival,
          short_description: shortDesc.trim() || null,
          description: description.trim() || null,
          fabric_composition: fabric.trim() || null,
          care_instructions: care.trim() || null,
          fit_type: fitType.trim() || null,
          model_info: modelInfo.trim() || null,
          seo_title: seoTitle.trim() || null,
          seo_description: seoDesc.trim() || null,
          tag_ids: selectedTags,
        }),
      });
      hydrateForm(updated);
      setMessage("Product details saved.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to save product.");
    } finally {
      setSavingCore(false);
    }
  };

  const handleArchive = async () => {
    if (!product) return;
    if (
      !window.confirm(
        `Archive "${product.name}"? Historical order records will remain intact.`,
      )
    ) {
      return;
    }
    try {
      await apiFetch(`/admin/products/${id}`, { method: "DELETE" });
      router.push("/admin/products");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not archive product.");
    }
  };

  const handleAddVariant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!varSku.trim()) {
      setError("Variant SKU is required.");
      return;
    }
    setAddingVariant(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<AdminProductDetail>(`/admin/products/${id}/variants`, {
        method: "POST",
        body: JSON.stringify({
          size_id: varSizeId,
          color_id: varColorId,
          sku: varSku.trim(),
          quantity_on_hand: Number(varStock) || 0,
          price_override_minor: varPriceOverride.trim()
            ? Math.round(Number(varPriceOverride) * 100)
            : null,
        }),
      });
      hydrateForm(updated);
      setVarSku("");
      setVarPriceOverride("");
      setMessage("Variant added.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not add variant.");
    } finally {
      setAddingVariant(false);
    }
  };

  const handleUpdateStock = async (variantId: string, nextStock: number) => {
    setError(null);
    try {
      const updated = await apiFetch<AdminProductDetail>(
        `/admin/products/${id}/variants/${variantId}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            quantity_on_hand: nextStock,
            stock_reason: "Updated from admin product editor",
          }),
        },
      );
      hydrateForm(updated);
      setMessage("Variant stock updated and logged.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update stock.");
    }
  };

  const handleRemoveVariant = async (variantId: string) => {
    setError(null);
    try {
      const updated = await apiFetch<AdminProductDetail>(
        `/admin/products/${id}/variants/${variantId}`,
        { method: "DELETE" },
      );
      hydrateForm(updated);
      setMessage("Variant updated.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not remove variant.");
    }
  };

  const handleUploadImage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) {
      setError("Please select an image file first.");
      return;
    }
    setUploading(true);
    setError(null);
    setMessage(null);
    try {
      const formData = new FormData();
      formData.append("file", uploadFile);
      if (uploadAlt.trim()) formData.append("alt_text", uploadAlt.trim());
      if (uploadColorId) formData.append("color_id", uploadColorId);
      const updated = await apiFetch<AdminProductDetail>(`/admin/products/${id}/images`, {
        method: "POST",
        body: formData,
      });
      hydrateForm(updated);
      setUploadFile(null);
      setUploadAlt("");
      setMessage("Image uploaded to Cloudinary and attached.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Image upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleSetPrimaryImage = async (imageId: string) => {
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<AdminProductDetail>(
        `/admin/products/${id}/images/${imageId}`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_primary: true }),
        },
      );
      hydrateForm(updated);
      setMessage("Primary image updated.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to set primary image.");
    }
  };

  const handleDeleteImage = async (imageId: string) => {
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<AdminProductDetail>(
        `/admin/products/${id}/images/${imageId}`,
        { method: "DELETE" },
      );
      hydrateForm(updated);
      setMessage("Image removed.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to delete image.");
    }
  };

  if (loading) {
    return <div className="h-96 animate-pulse bg-neutral-200" />;
  }

  if (!product) {
    return (
      <div className="border border-hairline bg-white p-12 text-center">
        <p className="text-sm text-destructive">{error ?? "Product not found."}</p>
        <Link href="/admin/products" className="mt-4 inline-block underline">
          Back to Products
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-10">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="font-display text-3xl text-obsidian">{product.name}</h2>
            <Badge variant={product.status === "active" ? "default" : "outline"}>
              {product.status}
            </Badge>
            {product.has_order_history ? (
              <Badge variant="outline">Has Order History</Badge>
            ) : null}
          </div>
          <p className="mt-1 text-xs text-stone">ID: {product.id}</p>
        </div>

        <div className="flex gap-2">
          {product.status === "active" ? (
            <Link href={`/products/${product.slug}`} target="_blank">
              <Button variant="outline" size="sm" className="gap-1.5">
                <ExternalLink className="h-3.5 w-3.5" />
                View Storefront
              </Button>
            </Link>
          ) : null}
          <Button variant="outline" size="sm" className="gap-1.5 text-destructive" onClick={handleArchive}>
            <Archive className="h-3.5 w-3.5" />
            Archive
          </Button>
        </div>
      </div>

      {message ? (
        <div className="border border-obsidian bg-white px-4 py-3 text-xs text-obsidian">
          {message}
        </div>
      ) : null}
      {error ? (
        <div className="border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          {error}
        </div>
      ) : null}

      {/* Core Details & SEO */}
      <form onSubmit={handleSaveCore} className="space-y-6 border border-hairline bg-white p-6 md:p-8">
        <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">
          Product Information, Pricing &amp; SEO
        </h3>
        <div className="grid gap-5 md:grid-cols-2">
          <div className="space-y-1.5">
            <Label>Name</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div className="space-y-1.5">
            <Label>Slug</Label>
            <Input value={slug} onChange={(e) => setSlug(e.target.value)} required />
          </div>
          <div className="space-y-1.5">
            <Label>Category</Label>
            <select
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
            <Label>SKU Prefix</Label>
            <Input value={skuPrefix} onChange={(e) => setSkuPrefix(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>Current Price (INR ₹)</Label>
            <Input type="number" min="0" value={priceInr} onChange={(e) => setPriceInr(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>Original Price (INR ₹)</Label>
            <Input type="number" min="0" value={compareInr} onChange={(e) => setCompareInr(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>Status</Label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as "draft" | "active" | "archived")}
              className="flex h-10 w-full border border-input bg-white px-3 text-sm"
            >
              <option value="draft">Draft</option>
              <option value="active">Active</option>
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
          <div className="space-y-1.5 md:col-span-2">
            <Label>Short Description</Label>
            <Input value={shortDesc} onChange={(e) => setShortDesc(e.target.value)} />
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <Label>Description</Label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="flex w-full border border-input bg-transparent px-3 py-2 text-sm"
            />
          </div>
          <div className="space-y-1.5">
            <Label>Fabric &amp; Material</Label>
            <Input value={fabric} onChange={(e) => setFabric(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>Fit Type</Label>
            <Input value={fitType} onChange={(e) => setFitType(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>Model Info</Label>
            <Input value={modelInfo} onChange={(e) => setModelInfo(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>Care Instructions</Label>
            <Input value={care} onChange={(e) => setCare(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>SEO Title</Label>
            <Input value={seoTitle} onChange={(e) => setSeoTitle(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>SEO Description</Label>
            <Input value={seoDesc} onChange={(e) => setSeoDesc(e.target.value)} />
          </div>
        </div>

        {tags.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {tags.map((t) => {
              const active = selectedTags.includes(t.id);
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() =>
                    setSelectedTags((prev) =>
                      active ? prev.filter((tid) => tid !== t.id) : [...prev, t.id],
                    )
                  }
                  className={`border px-3 py-1 text-xs ${
                    active ? "border-obsidian bg-obsidian text-white" : "border-hairline text-obsidian"
                  }`}
                >
                  {t.name}
                </button>
              );
            })}
          </div>
        ) : null}

        <Button type="submit" disabled={savingCore}>
          {savingCore ? "Saving..." : "Save Changes"}
        </Button>
      </form>

      {/* Cloudinary Media Uploads */}
      <section className="space-y-6 border border-hairline bg-white p-6 md:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline pb-4">
          <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">
            Product Images (Cloudinary)
          </h3>
          {mediaStatus ? (
            <Badge variant={mediaStatus.configured ? "default" : "outline"}>
              {mediaStatus.configured ? "Cloudinary Ready" : "Cloudinary Env Keys Pending"}
            </Badge>
          ) : null}
        </div>

        {!mediaStatus?.configured ? (
          <div className="border border-hairline bg-alabaster px-4 py-3 text-xs text-stone">
            Add <code>CLOUDINARY_CLOUD_NAME</code>, <code>CLOUDINARY_API_KEY</code>, and{" "}
            <code>CLOUDINARY_API_SECRET</code> to <code>backend/.env</code> to enable live backend
            image uploads. Existing attached images remain editable below.
          </div>
        ) : null}

        <form onSubmit={handleUploadImage} className="grid gap-4 sm:grid-cols-4 sm:items-end">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="img-file">Image File (JPEG, PNG, WebP, AVIF)</Label>
            <Input
              id="img-file"
              type="file"
              accept="image/jpeg,image/png,image/webp,image/avif"
              onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Link to Color (optional)</Label>
            <select
              value={uploadColorId}
              onChange={(e) => setUploadColorId(e.target.value)}
              className="flex h-10 w-full border border-input bg-white px-3 text-xs"
            >
              <option value="">All colors</option>
              {colors.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <Button type="submit" disabled={uploading} className="gap-1.5">
            <Upload className="h-3.5 w-3.5" />
            {uploading ? "Uploading..." : "Upload Image"}
          </Button>
        </form>

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-5">
          {product.images.map((img) => (
            <div key={img.id} className="border border-hairline p-2">
              <div className="relative aspect-[3/4] overflow-hidden bg-[#EFEFEB]">
                <Image
                  src={img.secure_url}
                  alt={img.alt_text ?? product.name}
                  fill
                  sizes="180px"
                  className="object-cover"
                />
                {img.is_primary ? (
                  <span className="absolute left-2 top-2 bg-obsidian px-2 py-0.5 text-[9px] uppercase tracking-nav text-white">
                    Primary
                  </span>
                ) : null}
              </div>
              <p className="mt-2 truncate text-[10px] text-stone">
                {img.color_name ? `Color: ${img.color_name}` : "All colors"}
              </p>
              <div className="mt-2 flex gap-1.5">
                {!img.is_primary ? (
                  <button
                    type="button"
                    onClick={() => void handleSetPrimaryImage(img.id)}
                    className="flex flex-1 items-center justify-center gap-1 border border-hairline py-1 text-[10px] hover:border-obsidian"
                  >
                    <Star className="h-3 w-3" />
                    Primary
                  </button>
                ) : null}
                <button
                  type="button"
                  onClick={() => void handleDeleteImage(img.id)}
                  className="inline-flex h-7 w-7 items-center justify-center border border-hairline text-stone hover:border-destructive hover:text-destructive"
                  aria-label="Delete image"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Variant & Stock Management */}
      <section className="space-y-6 border border-hairline bg-white p-6 md:p-8">
        <h3 className="border-b border-hairline pb-4 text-xs font-medium uppercase tracking-nav text-obsidian">
          Variants &amp; Inventory ({product.variants.length})
        </h3>

        <form onSubmit={handleAddVariant} className="grid gap-3 sm:grid-cols-6 sm:items-end">
          <div className="space-y-1">
            <Label className="text-[11px]">Size</Label>
            <select
              value={varSizeId}
              onChange={(e) => setVarSizeId(e.target.value)}
              className="flex h-10 w-full border border-input bg-white px-2 text-xs"
            >
              {sizes.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label className="text-[11px]">Color</Label>
            <select
              value={varColorId}
              onChange={(e) => setVarColorId(e.target.value)}
              className="flex h-10 w-full border border-input bg-white px-2 text-xs"
            >
              {colors.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label className="text-[11px]">SKU</Label>
            <Input value={varSku} onChange={(e) => setVarSku(e.target.value)} placeholder="MC-TS-NEW-L" />
          </div>
          <div className="space-y-1">
            <Label className="text-[11px]">Stock</Label>
            <Input type="number" min="0" value={varStock} onChange={(e) => setVarStock(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label className="text-[11px]">Price Override (₹)</Label>
            <Input type="number" min="0" value={varPriceOverride} onChange={(e) => setVarPriceOverride(e.target.value)} placeholder="Optional" />
          </div>
          <Button type="submit" disabled={addingVariant} className="gap-1">
            <Plus className="h-3.5 w-3.5" />
            Add
          </Button>
        </form>

        <div className="overflow-x-auto border border-hairline">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="border-b border-hairline bg-alabaster text-[10px] uppercase tracking-nav text-stone">
              <tr>
                <th className="px-3 py-2.5">SKU</th>
                <th className="px-3 py-2.5">Size</th>
                <th className="px-3 py-2.5">Color</th>
                <th className="px-3 py-2.5">Price</th>
                <th className="px-3 py-2.5">On Hand / Reserved</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-3 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {product.variants.map((v) => (
                <tr key={v.id}>
                  <td className="px-3 py-2.5 font-mono text-[11px]">{v.sku}</td>
                  <td className="px-3 py-2.5 font-medium">{v.size_code}</td>
                  <td className="px-3 py-2.5">
                    <span className="inline-flex items-center gap-1.5">
                      <span
                        className="h-3 w-3 rounded-full border border-black/15"
                        style={{ backgroundColor: v.color_hex }}
                      />
                      {v.color_name}
                    </span>
                  </td>
                  <td className="px-3 py-2.5">{formatMoney(v.effective_price_minor, product.currency)}</td>
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      <Input
                        type="number"
                        min={v.quantity_reserved}
                        defaultValue={v.quantity_on_hand}
                        className="h-8 w-20 text-xs"
                        onBlur={(e) => {
                          const val = Number(e.target.value);
                          if (!Number.isNaN(val) && val !== v.quantity_on_hand) {
                            void handleUpdateStock(v.id, val);
                          }
                        }}
                      />
                      <span className="text-[10px] text-stone">
                        ({v.quantity_reserved} resv.)
                      </span>
                    </div>
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge variant={v.is_active ? "default" : "outline"}>
                      {v.is_active ? "Active" : "Inactive"}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => void handleRemoveVariant(v.id)}
                      className="inline-flex h-7 w-7 items-center justify-center border border-hairline text-stone hover:border-destructive hover:text-destructive"
                      title="Remove or deactivate variant"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
