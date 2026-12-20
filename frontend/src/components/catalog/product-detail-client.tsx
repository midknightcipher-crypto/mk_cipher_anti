"use client";

import { useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Check,
  Heart,
  Minus,
  Plus,
  Ruler,
  ShoppingBag,
  Star,
  X,
} from "lucide-react";

import { ProductCard } from "@/components/catalog/product-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError, apiFetch } from "@/lib/api-client";
import { discountPercent, formatMoney } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useCartStore } from "@/stores/cart-store";
import { useWishlistStore } from "@/stores/wishlist-store";
import type {
  ProductCard as ProductCardType,
  ProductDetail,
  ProductReviewsResponse,
} from "@/types/storefront";

const SIZE_GUIDE_TOPS = [
  { size: "XS", chest: '36"', length: '26.5"', shoulder: '17.5"' },
  { size: "S", chest: '38"', length: '27.5"', shoulder: '18.5"' },
  { size: "M", chest: '40"', length: '28.5"', shoulder: '19.5"' },
  { size: "L", chest: '42"', length: '29.5"', shoulder: '20.5"' },
  { size: "XL", chest: '44"', length: '30.5"', shoulder: '21.5"' },
  { size: "XXL", chest: '46"', length: '31.5"', shoulder: '22.5"' },
];

const SIZE_GUIDE_JEANS = [
  { size: "S", waist: '28–29"', hip: '38"', inseam: '30.5"' },
  { size: "M", waist: '30–31"', hip: '40"', inseam: '31.0"' },
  { size: "L", waist: '32–33"', hip: '42"', inseam: '31.5"' },
  { size: "XL", waist: '34–35"', hip: '44"', inseam: '32.0"' },
  { size: "XXL", waist: '36–37"', hip: '46"', inseam: '32.0"' },
];

export function ProductDetailClient({ product }: { product: ProductDetail }) {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const { addItem, loading: cartBusy, error: cartError, closeDrawer } = useCartStore();
  const { hasProduct, toggleProduct, busyProductId } = useWishlistStore();

  const colors = useMemo(() => {
    const map = new Map<string, ProductDetail["variants"][number]["color"]>();
    product.variants.forEach((v) => map.set(v.color.slug, v.color));
    return Array.from(map.values());
  }, [product.variants]);

  const initialVariant =
    product.variants.find((v) => v.in_stock) ?? product.variants[0] ?? null;
  const [selectedColorSlug, setSelectedColorSlug] = useState<string>(
    initialVariant?.color.slug ?? "",
  );
  const [selectedSizeCode, setSelectedSizeCode] = useState<string>(
    initialVariant?.size.code ?? "",
  );
  const [quantity, setQuantity] = useState<number>(1);
  const [selectedImageIdx, setSelectedImageIdx] = useState(0);
  const [addedFeedback, setAddedFeedback] = useState(false);
  const [buyingNow, setBuyingNow] = useState(false);
  const [sizeGuideOpen, setSizeGuideOpen] = useState(false);
  const [recentlyViewed, setRecentlyViewed] = useState<ProductCardType[]>([]);

  // Reviews state
  const [reviewsData, setReviewsData] = useState<ProductReviewsResponse>({
    summary: product.review_summary ?? {
      average_rating: 0,
      total_reviews: 0,
      rating_counts: { "5": 0, "4": 0, "3": 0, "2": 0, "1": 0 },
    },
    items: product.reviews ?? [],
  });
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState("");
  const [reviewBody, setReviewBody] = useState("");
  const [reviewBusy, setReviewBusy] = useState(false);
  const [reviewFeedback, setReviewFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Filter images to color-specific images when present; otherwise show all product images
  const galleryImages = useMemo(() => {
    const colorMatched = product.images.filter(
      (img) => img.color_slug && img.color_slug === selectedColorSlug,
    );
    if (colorMatched.length > 0) {
      const generic = product.images.filter((img) => !img.color_slug);
      return [...colorMatched, ...generic];
    }
    return product.images;
  }, [product.images, selectedColorSlug]);

  useEffect(() => {
    setSelectedImageIdx(0);
  }, [selectedColorSlug]);

  // Allow Escape key to dismiss Size Guide modal and lock background scroll
  useEffect(() => {
    if (!sizeGuideOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSizeGuideOpen(false);
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [sizeGuideOpen]);

  // Record view and load recently viewed list excluding this product
  useEffect(() => {
    let active = true;
    const syncRecentlyViewed = async () => {
      try {
        await apiFetch("/recently-viewed", {
          method: "POST",
          body: JSON.stringify({ product_id: product.id }),
          skipAuthRefresh: true,
        });
      } catch {
        // non-blocking
      }
      try {
        const list = await apiFetch<ProductCardType[]>(
          `/recently-viewed?limit=4&exclude_slug=${encodeURIComponent(product.slug)}`,
          { skipAuthRefresh: true },
        );
        if (active) setRecentlyViewed(list);
      } catch {
        // non-blocking
      }
    };
    void syncRecentlyViewed();
    return () => {
      active = false;
    };
  }, [product.id, product.slug]);

  const variantsForColor = useMemo(
    () => product.variants.filter((v) => v.color.slug === selectedColorSlug),
    [product.variants, selectedColorSlug],
  );

  const activeVariant = useMemo(
    () =>
      variantsForColor.find((v) => v.size.code === selectedSizeCode) ??
      variantsForColor[0] ??
      null,
    [variantsForColor, selectedSizeCode],
  );

  // Clamp quantity to live available stock whenever variant changes
  useEffect(() => {
    if (!activeVariant) {
      setQuantity(1);
      return;
    }
    const maxAllowed = activeVariant.allow_backorder
      ? 20
      : Math.max(1, Math.min(20, activeVariant.available_stock));
    setQuantity((q) => Math.min(Math.max(1, q), maxAllowed));
  }, [activeVariant]);

  const displayPrice = activeVariant?.price_minor ?? product.base_price_minor;
  const displayCompare =
    activeVariant?.compare_at_price_minor ?? product.compare_at_price_minor;
  const discount = discountPercent(displayPrice, displayCompare);
  const wishlisted = hasProduct(product.id);
  const mainImage = galleryImages[selectedImageIdx] ?? galleryImages[0] ?? null;
  const isJeans =
    product.category.slug.includes("fit") ||
    product.category.slug === "jeans" ||
    product.parent_category?.slug === "jeans";

  const maxQuantity = activeVariant
    ? activeVariant.allow_backorder
      ? 20
      : Math.max(1, Math.min(20, activeVariant.available_stock))
    : 1;

  const handleAddToBag = async () => {
    if (!activeVariant || !activeVariant.in_stock) return;
    const ok = await addItem(activeVariant.id, quantity);
    if (ok) {
      setAddedFeedback(true);
      setTimeout(() => setAddedFeedback(false), 1800);
    }
  };

  const handleBuyNow = async () => {
    if (!activeVariant || !activeVariant.in_stock) return;
    setBuyingNow(true);
    const ok = await addItem(activeVariant.id, quantity);
    setBuyingNow(false);
    if (ok) {
      closeDrawer();
      router.push("/cart?buy_now=1");
    }
  };

  const handleWishlist = async () => {
    const outcome = await toggleProduct(product.id, activeVariant?.id ?? null);
    if (outcome === "auth_required") {
      router.push(`/login?next=${encodeURIComponent(`/products/${product.slug}`)}`);
    }
  };

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      router.push(`/login?next=${encodeURIComponent(`/products/${product.slug}#reviews`)}`);
      return;
    }
    if (reviewBody.trim().length < 10) {
      setReviewFeedback({
        type: "error",
        text: "Please write at least 10 characters for your review.",
      });
      return;
    }
    setReviewBusy(true);
    setReviewFeedback(null);
    try {
      const updated = await apiFetch<ProductReviewsResponse>(
        `/products/${encodeURIComponent(product.slug)}/reviews`,
        {
          method: "POST",
          body: JSON.stringify({
            rating: reviewRating,
            title: reviewTitle.trim() || null,
            body: reviewBody.trim(),
          }),
        },
      );
      setReviewsData(updated);
      setReviewTitle("");
      setReviewBody("");
      setReviewFeedback({
        type: "success",
        text: "Thank you — your review was submitted and is pending moderation.",
      });
    } catch (err) {
      setReviewFeedback({
        type: "error",
        text: err instanceof ApiClientError ? err.message : "Could not submit review.",
      });
    } finally {
      setReviewBusy(false);
    }
  };

  const specRows = useMemo(() => {
    const rows: Array<{ label: string; value: string }> = [];
    if (product.sku_prefix) rows.push({ label: "Style Code", value: product.sku_prefix });
    if (activeVariant) rows.push({ label: "Selected SKU", value: activeVariant.sku });
    if (product.fit_type) rows.push({ label: "Fit", value: product.fit_type });
    if (product.fabric_composition) {
      rows.push({ label: "Fabric", value: product.fabric_composition });
    }
    if (product.model_info) rows.push({ label: "Model", value: product.model_info });
    if (product.specifications) {
      Object.entries(product.specifications).forEach(([key, val]) => {
        if (val !== null && val !== undefined && String(val).trim()) {
          rows.push({
            label: key.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase()),
            value: String(val),
          });
        }
      });
    }
    return rows;
  }, [product, activeVariant]);

  return (
    <div className="container py-10 lg:py-16">
      <nav
        aria-label="Breadcrumb"
        className="mb-8 flex flex-wrap items-center gap-2 text-[11px] uppercase tracking-nav text-stone"
      >
        <Link href="/" className="hover:text-obsidian">
          Home
        </Link>
        <span>/</span>
        {product.parent_category ? (
          <>
            <Link href={`/categories/${product.parent_category.slug}`} className="hover:text-obsidian">
              {product.parent_category.name}
            </Link>
            <span>/</span>
            <Link
              href={`/categories/${product.parent_category.slug}?subcategory=${product.category.slug}`}
              className="hover:text-obsidian"
            >
              {product.category.name}
            </Link>
          </>
        ) : (
          <Link href={`/categories/${product.category.slug}`} className="hover:text-obsidian">
            {product.category.name}
          </Link>
        )}
        <span>/</span>
        <span className="text-obsidian">{product.name}</span>
      </nav>

      <div className="grid gap-10 lg:grid-cols-12 lg:gap-14">
        {/* Image Gallery */}
        <div className="space-y-4 lg:col-span-7">
          <div className="relative aspect-[3/4] w-full overflow-hidden bg-[#EFEFEB]">
            {mainImage ? (
              <Image
                src={mainImage.secure_url}
                alt={mainImage.alt_text ?? product.name}
                fill
                priority
                sizes="(max-width: 1024px) 100vw, 58vw"
                className="object-cover"
              />
            ) : (
              <div className="flex h-full items-center justify-center text-xs uppercase tracking-nav text-stone">
                No image available
              </div>
            )}
            {discount ? (
              <span className="absolute left-4 top-4 bg-obsidian px-2.5 py-1 text-[10px] font-medium uppercase tracking-nav text-white">
                -{discount}% Off
              </span>
            ) : null}
          </div>

          {galleryImages.length > 1 ? (
            <div className="grid grid-cols-4 gap-3 sm:grid-cols-5">
              {galleryImages.map((img, idx) => (
                <button
                  key={`${img.id}-${idx}`}
                  type="button"
                  onClick={() => setSelectedImageIdx(idx)}
                  aria-label={`View product image ${idx + 1}`}
                  className={`relative aspect-[3/4] overflow-hidden border bg-[#EFEFEB] transition-colors ${
                    idx === selectedImageIdx
                      ? "border-obsidian"
                      : "border-transparent hover:border-stone"
                  }`}
                >
                  <Image
                    src={img.secure_url}
                    alt={img.alt_text ?? product.name}
                    fill
                    sizes="15vw"
                    className="object-cover"
                  />
                </button>
              ))}
            </div>
          ) : null}
        </div>

        {/* Product Details & Purchase Controls */}
        <div className="space-y-6 lg:col-span-5">
          <div className="space-y-2 border-b border-hairline pb-6">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
                {product.category.name}
              </p>
              {reviewsData.summary.total_reviews > 0 ? (
                <a
                  href="#reviews"
                  className="inline-flex items-center gap-1 text-xs text-obsidian hover:underline"
                >
                  <Star className="h-3.5 w-3.5 fill-obsidian text-obsidian" />
                  <span>{reviewsData.summary.average_rating.toFixed(1)}</span>
                  <span className="text-stone">({reviewsData.summary.total_reviews})</span>
                </a>
              ) : null}
            </div>

            <h1 className="font-display text-4xl font-normal text-obsidian sm:text-5xl">
              {product.name}
            </h1>

            <div className="flex flex-wrap items-baseline gap-3 pt-1">
              <span className="text-2xl font-medium text-obsidian">
                {formatMoney(displayPrice, product.currency)}
              </span>
              {displayCompare && displayCompare > displayPrice ? (
                <>
                  <span className="text-sm text-stone line-through">
                    {formatMoney(displayCompare, product.currency)}
                  </span>
                  {discount ? (
                    <span className="bg-obsidian px-2 py-0.5 text-[10px] font-medium uppercase tracking-nav text-white">
                      Save {discount}%
                    </span>
                  ) : null}
                </>
              ) : null}
            </div>
            <p className="text-[11px] text-stone">Inclusive of all applicable taxes.</p>
          </div>

          {product.short_description ? (
            <p className="text-sm leading-relaxed text-charcoal">{product.short_description}</p>
          ) : null}

          {/* Color Selector */}
          {colors.length > 0 ? (
            <div className="space-y-2.5">
              <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
                Color:{" "}
                <span className="text-obsidian">
                  {colors.find((c) => c.slug === selectedColorSlug)?.name}
                </span>
              </p>
              <div className="flex flex-wrap gap-2.5">
                {colors.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => {
                      setSelectedColorSlug(c.slug);
                      const firstMatch =
                        product.variants.find(
                          (v) => v.color.slug === c.slug && v.size.code === selectedSizeCode,
                        ) ?? product.variants.find((v) => v.color.slug === c.slug && v.in_stock);
                      if (firstMatch) setSelectedSizeCode(firstMatch.size.code);
                    }}
                    title={c.name}
                    aria-label={`Select color ${c.name}`}
                    aria-pressed={c.slug === selectedColorSlug}
                    className={`flex h-9 w-9 items-center justify-center border p-0.5 transition-colors ${
                      c.slug === selectedColorSlug
                        ? "border-obsidian"
                        : "border-hairline hover:border-stone"
                    }`}
                  >
                    <span
                      className="h-full w-full border border-black/10"
                      style={{ backgroundColor: c.hex_code }}
                    />
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          {/* Size Selector + Size Guide */}
          {variantsForColor.length > 0 ? (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between text-[11px] uppercase tracking-nav">
                <span className="font-medium text-stone">
                  Size: <span className="text-obsidian">{activeVariant?.size.code}</span>
                </span>
                <button
                  type="button"
                  onClick={() => setSizeGuideOpen(true)}
                  className="inline-flex items-center gap-1.5 text-obsidian underline underline-offset-4 hover:opacity-70"
                >
                  <Ruler className="h-3.5 w-3.5" />
                  Size Guide
                </button>
              </div>

              <div className="grid grid-cols-5 gap-2">
                {variantsForColor.map((v) => {
                  const selected = activeVariant?.id === v.id;
                  return (
                    <button
                      key={v.id}
                      type="button"
                      disabled={!v.in_stock}
                      onClick={() => setSelectedSizeCode(v.size.code)}
                      aria-pressed={selected}
                      className={`h-11 border text-xs font-medium uppercase tracking-nav transition-colors ${
                        selected
                          ? "border-obsidian bg-obsidian text-white"
                          : v.in_stock
                            ? "border-hairline bg-white text-obsidian hover:border-obsidian"
                            : "cursor-not-allowed border-hairline bg-alabaster text-stone/50 line-through"
                      }`}
                    >
                      {v.size.code}
                    </button>
                  );
                })}
              </div>

              {activeVariant ? (
                <div className="flex items-center justify-between pt-1 text-xs">
                  <span
                    className={
                      !activeVariant.in_stock
                        ? "font-medium text-destructive"
                        : activeVariant.low_stock
                          ? "font-medium text-obsidian"
                          : "text-stone"
                    }
                  >
                    {!activeVariant.in_stock
                      ? "Out of stock — select another size or color"
                      : activeVariant.low_stock
                        ? `Low stock — only ${activeVariant.available_stock} left`
                        : `${activeVariant.available_stock} in stock — ready to ship`}
                  </span>
                  <span className="text-[10px] uppercase tracking-nav text-stone">
                    SKU: {activeVariant.sku}
                  </span>
                </div>
              ) : null}
            </div>
          ) : null}

          {/* Quantity Selector */}
          <div className="flex items-center gap-4">
            <span className="text-[11px] font-medium uppercase tracking-nav text-stone">
              Quantity
            </span>
            <div className="inline-flex items-center border border-hairline bg-white">
              <button
                type="button"
                disabled={quantity <= 1 || !activeVariant?.in_stock}
                onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                aria-label="Decrease quantity"
                className="flex h-10 w-10 items-center justify-center text-obsidian transition-colors hover:bg-alabaster disabled:opacity-35"
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="w-10 text-center text-xs font-medium text-obsidian">
                {quantity}
              </span>
              <button
                type="button"
                disabled={quantity >= maxQuantity || !activeVariant?.in_stock}
                onClick={() => setQuantity((q) => Math.min(maxQuantity, q + 1))}
                aria-label="Increase quantity"
                className="flex h-10 w-10 items-center justify-center text-obsidian transition-colors hover:bg-alabaster disabled:opacity-35"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {cartError ? <p className="text-xs text-destructive">{cartError}</p> : null}

          {/* Actions: Add to Cart, Buy Now, Wishlist */}
          <div className="space-y-3 pt-1">
            <div className="flex gap-3">
              <Button
                size="lg"
                className="flex-1"
                disabled={!activeVariant?.in_stock || cartBusy || buyingNow}
                onClick={handleAddToBag}
              >
                {addedFeedback ? (
                  <>
                    <Check className="mr-2 h-4 w-4" />
                    Added to Bag
                  </>
                ) : (
                  <>
                    <ShoppingBag className="mr-2 h-4 w-4" />
                    {activeVariant?.in_stock ? "Add to Cart" : "Out of Stock"}
                  </>
                )}
              </Button>
              <Button
                variant="outline"
                size="lg"
                disabled={busyProductId === product.id}
                onClick={handleWishlist}
                aria-label={wishlisted ? "Remove from wishlist" : "Add to wishlist"}
                aria-pressed={wishlisted}
                className="px-4"
              >
                <Heart
                  className="h-4 w-4"
                  strokeWidth={1.6}
                  fill={wishlisted ? "#0A0A0A" : "none"}
                />
              </Button>
            </div>

            <Button
              variant="outline"
              size="lg"
              className="w-full border-obsidian text-obsidian hover:bg-obsidian hover:text-white"
              disabled={!activeVariant?.in_stock || cartBusy || buyingNow}
              onClick={handleBuyNow}
            >
              {buyingNow ? "Preparing Bag..." : "Buy Now"}
            </Button>
          </div>

          {/* Product Details, Specs, Fabric & Care */}
          <div className="divide-y divide-hairline border-t border-hairline text-sm">
            {product.description ? (
              <div className="py-5">
                <h2 className="text-[11px] font-medium uppercase tracking-nav text-obsidian">
                  Description
                </h2>
                <p className="mt-2 leading-relaxed text-stone">{product.description}</p>
              </div>
            ) : null}

            {specRows.length > 0 ? (
              <div className="py-5">
                <h2 className="mb-3 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                  Specifications
                </h2>
                <dl className="space-y-2 text-xs">
                  {specRows.map((row) => (
                    <div key={row.label} className="flex justify-between gap-4 border-b border-hairline/60 pb-2">
                      <dt className="text-stone">{row.label}</dt>
                      <dd className="text-right font-medium text-obsidian">{row.value}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ) : null}

            {product.fabric_composition ? (
              <div className="py-5">
                <h2 className="text-[11px] font-medium uppercase tracking-nav text-obsidian">
                  Fabric &amp; Material
                </h2>
                <p className="mt-2 text-stone">{product.fabric_composition}</p>
              </div>
            ) : null}

            {product.care_instructions ? (
              <div className="py-5">
                <h2 className="text-[11px] font-medium uppercase tracking-nav text-obsidian">
                  Care Instructions
                </h2>
                <p className="mt-2 text-stone">{product.care_instructions}</p>
              </div>
            ) : null}
          </div>
        </div>
      </div>

      {/* Customer Reviews */}
      <section id="reviews" className="mt-20 border-t border-hairline pt-16">
        <div className="grid gap-12 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-4">
            <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
              Verified Feedback
            </p>
            <h2 className="font-display text-3xl font-normal text-obsidian sm:text-4xl">
              Customer Reviews
            </h2>
            <div className="flex items-center gap-3">
              <span className="font-display text-4xl text-obsidian">
                {reviewsData.summary.total_reviews > 0
                  ? reviewsData.summary.average_rating.toFixed(1)
                  : "—"}
              </span>
              <div>
                <div className="flex gap-0.5">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <Star
                      key={star}
                      className="h-4 w-4 text-obsidian"
                      fill={
                        star <= Math.round(reviewsData.summary.average_rating)
                          ? "#0A0A0A"
                          : "none"
                      }
                    />
                  ))}
                </div>
                <p className="mt-1 text-xs text-stone">
                  {reviewsData.summary.total_reviews} approved{" "}
                  {reviewsData.summary.total_reviews === 1 ? "review" : "reviews"}
                </p>
              </div>
            </div>

            <form
              onSubmit={handleSubmitReview}
              className="mt-6 space-y-4 border border-hairline bg-white p-6"
            >
              <h3 className="text-xs font-medium uppercase tracking-nav text-obsidian">
                Write a Review
              </h3>
              <div className="space-y-1.5">
                <Label className="text-[11px] text-stone">Rating</Label>
                <div className="flex gap-1">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      type="button"
                      onClick={() => setReviewRating(star)}
                      aria-label={`Rate ${star} stars`}
                      className="p-1"
                    >
                      <Star
                        className="h-5 w-5 text-obsidian"
                        fill={star <= reviewRating ? "#0A0A0A" : "none"}
                      />
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="review-title">Title (Optional)</Label>
                <Input
                  id="review-title"
                  value={reviewTitle}
                  onChange={(e) => setReviewTitle(e.target.value)}
                  placeholder="Fit, weight, and finish"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="review-body">Your Review</Label>
                <textarea
                  id="review-body"
                  rows={3}
                  value={reviewBody}
                  onChange={(e) => setReviewBody(e.target.value)}
                  placeholder="Share your thoughts on sizing, fabric quality, and feel..."
                  className="flex w-full border border-input bg-transparent px-3 py-2 text-sm text-obsidian focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                />
              </div>
              {reviewFeedback ? (
                <p
                  className={`text-xs ${
                    reviewFeedback.type === "success" ? "text-obsidian" : "text-destructive"
                  }`}
                >
                  {reviewFeedback.text}
                </p>
              ) : null}
              <Button type="submit" disabled={reviewBusy} className="w-full">
                {user
                  ? reviewBusy
                    ? "Submitting..."
                    : "Submit Review"
                  : "Sign In to Review"}
              </Button>
            </form>
          </div>

          <div className="lg:col-span-8">
            {reviewsData.items.length === 0 ? (
              <div className="border border-hairline bg-white px-6 py-16 text-center">
                <p className="font-display text-2xl text-obsidian">No reviews yet</p>
                <p className="mt-2 text-sm text-stone">
                  Be the first customer to review the {product.name}.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-hairline border-t border-hairline">
                {reviewsData.items.map((rev) => (
                  <article key={rev.id} className="space-y-2 py-6">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-3">
                        <div className="flex gap-0.5">
                          {[1, 2, 3, 4, 5].map((star) => (
                            <Star
                              key={star}
                              className="h-3.5 w-3.5 text-obsidian"
                              fill={star <= rev.rating ? "#0A0A0A" : "none"}
                            />
                          ))}
                        </div>
                        <span className="text-xs font-medium text-obsidian">{rev.author_name}</span>
                        {rev.is_verified_purchase ? (
                          <span className="border border-hairline px-2 py-0.5 text-[10px] uppercase tracking-nav text-stone">
                            Verified Purchase
                          </span>
                        ) : null}
                        {rev.status === "pending" ? (
                          <span className="bg-alabaster px-2 py-0.5 text-[10px] uppercase tracking-nav text-stone">
                            Pending Moderation
                          </span>
                        ) : null}
                      </div>
                      <time className="text-[11px] text-stone">
                        {new Date(rev.created_at).toLocaleDateString("en-IN")}
                      </time>
                    </div>
                    {rev.title ? (
                      <h4 className="text-sm font-medium text-obsidian">{rev.title}</h4>
                    ) : null}
                    <p className="text-sm leading-relaxed text-stone">{rev.body}</p>
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Related Products */}
      {product.related_products.length > 0 ? (
        <section className="mt-20 border-t border-hairline pt-16">
          <h2 className="mb-8 font-display text-3xl font-normal text-obsidian">
            Related Products
          </h2>
          <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
            {product.related_products.map((rel) => (
              <ProductCard key={rel.id} product={rel} />
            ))}
          </div>
        </section>
      ) : null}

      {/* Recently Viewed Products */}
      {recentlyViewed.length > 0 ? (
        <section className="mt-20 border-t border-hairline pt-16">
          <h2 className="mb-8 font-display text-3xl font-normal text-obsidian">
            Recently Viewed
          </h2>
          <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">
            {recentlyViewed.map((item) => (
              <ProductCard key={item.id} product={item} />
            ))}
          </div>
        </section>
      ) : null}

      {/* Size Guide Modal */}
      {sizeGuideOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Size Guide"
        >
          <button
            type="button"
            aria-label="Dismiss size guide"
            onClick={() => setSizeGuideOpen(false)}
            className="absolute inset-0 bg-obsidian/50 backdrop-blur-[2px]"
          />
          <div className="relative w-full max-w-xl border border-hairline bg-white p-6 shadow-2xl sm:p-8">
            <div className="mb-6 flex items-center justify-between border-b border-hairline pb-4">
              <div>
                <h3 className="font-display text-2xl text-obsidian">Size Guide</h3>
                <p className="text-xs text-stone">
                  Measurements in inches — {isJeans ? "Denim" : "Tops"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSizeGuideOpen(false)}
                className="inline-flex h-8 w-8 items-center justify-center hover:bg-alabaster"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-obsidian text-[11px] uppercase tracking-nav text-obsidian">
                    <th className="py-2.5">Size</th>
                    {isJeans ? (
                      <>
                        <th className="py-2.5">Waist</th>
                        <th className="py-2.5">Hip</th>
                        <th className="py-2.5">Inseam</th>
                      </>
                    ) : (
                      <>
                        <th className="py-2.5">Chest</th>
                        <th className="py-2.5">Length</th>
                        <th className="py-2.5">Shoulder</th>
                      </>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline text-charcoal">
                  {isJeans
                    ? SIZE_GUIDE_JEANS.map((row) => (
                        <tr key={row.size}>
                          <td className="py-2.5 font-medium">{row.size}</td>
                          <td className="py-2.5">{row.waist}</td>
                          <td className="py-2.5">{row.hip}</td>
                          <td className="py-2.5">{row.inseam}</td>
                        </tr>
                      ))
                    : SIZE_GUIDE_TOPS.map((row) => (
                        <tr key={row.size}>
                          <td className="py-2.5 font-medium">{row.size}</td>
                          <td className="py-2.5">{row.chest}</td>
                          <td className="py-2.5">{row.length}</td>
                          <td className="py-2.5">{row.shoulder}</td>
                        </tr>
                      ))}
                </tbody>
              </table>
            </div>
            <p className="mt-4 text-[11px] text-stone">
              Measurements represent standard garment specs with &plusmn;0.5&Prime; manufacturing tolerance.
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}
