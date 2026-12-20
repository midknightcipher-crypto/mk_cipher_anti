"use client";

import { FormEvent, useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight, Minus, Plus, ShoppingBag, Tag, Trash2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatMoney } from "@/lib/format";
import { useCartStore } from "@/stores/cart-store";

export default function CartPage() {
  const router = useRouter();
  const {
    cart,
    loading,
    busyItemId,
    couponBusy,
    error,
    couponError,
    fetchCart,
    updateQuantity,
    removeItem,
    applyCoupon,
    removeCoupon,
    validateForCheckout,
    clearError,
    clearCouponError,
  } = useCartStore();

  const [couponInput, setCouponInput] = useState("");
  const [couponSuccess, setCouponSuccess] = useState<string | null>(null);
  const [checkoutIssues, setCheckoutIssues] = useState<string[]>([]);
  const [checkingOut, setCheckingOut] = useState(false);

  useEffect(() => {
    void fetchCart();
  }, [fetchCart]);

  const handleApplyCoupon = async (e: FormEvent) => {
    e.preventDefault();
    setCouponSuccess(null);
    clearCouponError();
    const code = couponInput.trim().toUpperCase();
    if (!code) return;
    const ok = await applyCoupon(code);
    if (ok) {
      setCouponInput("");
      setCouponSuccess(`Coupon ${code} applied.`);
    }
  };

  const handleRemoveCoupon = async () => {
    setCouponSuccess(null);
    clearCouponError();
    await removeCoupon();
  };

  const handleProceedToCheckout = async () => {
    setCheckingOut(true);
    setCheckoutIssues([]);
    clearError();
    const validation = await validateForCheckout();
    setCheckingOut(false);
    if (!validation) return;
    if (!validation.valid) {
      setCheckoutIssues(validation.errors);
      return;
    }
    router.push("/checkout");
  };

  const freeShipProgress =
    cart.free_shipping_threshold_minor > 0
      ? Math.min(
          100,
          Math.round(
            ((cart.free_shipping_threshold_minor - cart.free_shipping_remaining_minor) /
              cart.free_shipping_threshold_minor) *
              100,
          ),
        )
      : 100;

  return (
    <div className="container py-12 lg:py-16">
      <div className="mb-10 flex flex-col justify-between gap-4 border-b border-hairline pb-6 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
            MIDKNIGHT CIPHER
          </p>
          <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
            Shopping Bag ({cart.item_count})
          </h1>
        </div>
        <Link
          href="/categories"
          className="text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 hover:opacity-65"
        >
          Continue Shopping
        </Link>
      </div>

      {/* Live backend warnings / errors */}
      {error ? (
        <div className="mb-6 flex items-center justify-between border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </span>
          <button type="button" onClick={clearError} className="underline">
            Dismiss
          </button>
        </div>
      ) : null}

      {checkoutIssues.length > 0 ? (
        <div className="mb-6 space-y-1 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <p className="font-medium uppercase tracking-nav">
            Please resolve these items before checkout:
          </p>
          <ul className="list-inside list-disc space-y-0.5">
            {checkoutIssues.map((msg, idx) => (
              <li key={idx}>{msg}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {cart.warnings.length > 0 && checkoutIssues.length === 0 ? (
        <div className="mb-6 space-y-1 border border-obsidian/25 bg-white px-4 py-3 text-xs text-obsidian">
          {cart.warnings.map((w, idx) => (
            <p key={idx} className="flex items-center gap-2">
              <AlertCircle className="h-3.5 w-3.5 shrink-0 text-stone" />
              {w}
            </p>
          ))}
        </div>
      ) : null}

      {loading && cart.items.length === 0 ? (
        <div className="space-y-4">
          {[0, 1].map((i) => (
            <div key={i} className="h-32 animate-pulse bg-neutral-200" />
          ))}
        </div>
      ) : cart.items.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-20 text-center">
          <ShoppingBag className="mx-auto mb-4 h-9 w-9 text-stone" strokeWidth={1.25} />
          <p className="font-display text-3xl text-obsidian">Your shopping bag is empty</p>
          <p className="mx-auto mt-2 max-w-md text-sm text-stone">
            Explore T-shirts, shirts, and jeans to start building your monochrome wardrobe.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link href="/collections/new-arrivals">
              <Button>Shop New Arrivals</Button>
            </Link>
            <Link href="/categories">
              <Button variant="outline">Browse Categories</Button>
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid gap-10 lg:grid-cols-12">
          {/* Bag Line Items */}
          <div className="space-y-6 lg:col-span-8">
            {/* Free shipping progress banner */}
            <div className="border border-hairline bg-white p-4">
              <div className="flex items-center justify-between text-xs">
                {cart.free_shipping_remaining_minor === 0 ? (
                  <span className="font-medium text-obsidian">
                    You qualify for complimentary express shipping.
                  </span>
                ) : (
                  <span className="text-charcoal">
                    Add{" "}
                    <strong className="font-medium text-obsidian">
                      {formatMoney(cart.free_shipping_remaining_minor, cart.currency)}
                    </strong>{" "}
                    more for complimentary express shipping.
                  </span>
                )}
                <span className="text-[10px] uppercase tracking-nav text-stone">
                  {freeShipProgress}%
                </span>
              </div>
              <div className="mt-2.5 h-1 w-full bg-secondary">
                <div
                  className="h-full bg-obsidian transition-all duration-500"
                  style={{ width: `${freeShipProgress}%` }}
                />
              </div>
            </div>

            <div className="divide-y divide-hairline border-y border-hairline bg-white">
              {cart.items.map((item) => {
                const busy = busyItemId === item.id;
                const maxQty = item.allow_backorder
                  ? 20
                  : Math.max(1, Math.min(20, item.available_stock));
                return (
                  <div key={item.id} className="flex flex-col gap-5 p-5 sm:flex-row">
                    <Link
                      href={`/products/${item.product_slug}`}
                      className="relative h-40 w-32 shrink-0 overflow-hidden bg-[#EFEFEB]"
                    >
                      {item.image_url ? (
                        <Image
                          src={item.image_url}
                          alt={item.product_name}
                          fill
                          sizes="128px"
                          className="object-cover"
                        />
                      ) : null}
                    </Link>

                    <div className="flex flex-1 flex-col justify-between gap-4">
                      <div className="flex items-start justify-between gap-4">
                        <div className="space-y-1.5">
                          <Link
                            href={`/products/${item.product_slug}`}
                            className="text-base font-medium text-obsidian hover:underline"
                          >
                            {item.product_name}
                          </Link>
                          <p className="flex flex-wrap items-center gap-2 text-xs text-stone">
                            <span
                              className="inline-block h-2.5 w-2.5 rounded-full border border-black/15"
                              style={{ backgroundColor: item.color_hex }}
                            />
                            <span>{item.color_name}</span>
                            <span>/</span>
                            <span>Size {item.size_code}</span>
                            <span>/</span>
                            <span>SKU {item.sku}</span>
                          </p>
                          <div className="flex flex-wrap items-baseline gap-2 pt-0.5 text-sm">
                            <span className="font-medium text-obsidian">
                              {formatMoney(item.unit_price_minor, cart.currency)}
                            </span>
                            {item.compare_at_price_minor &&
                            item.compare_at_price_minor > item.unit_price_minor ? (
                              <span className="text-xs text-stone line-through">
                                {formatMoney(item.compare_at_price_minor, cart.currency)}
                              </span>
                            ) : null}
                            {item.price_changed && item.previous_unit_price_minor !== null ? (
                              <span className="bg-alabaster px-2 py-0.5 text-[10px] text-obsidian">
                                Price updated from{" "}
                                {formatMoney(item.previous_unit_price_minor ?? 0, cart.currency)}
                              </span>
                            ) : null}
                          </div>

                          <p
                            className={`text-xs ${
                              item.is_available ? "text-stone" : "font-medium text-destructive"
                            }`}
                          >
                            {item.is_available
                              ? `${item.available_stock} in stock`
                              : item.unavailable_reason ?? "Unavailable"}
                          </p>
                        </div>

                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void removeItem(item.id)}
                          className="inline-flex items-center gap-1 text-xs text-stone transition-colors hover:text-destructive disabled:opacity-40"
                          aria-label={`Remove ${item.product_name}`}
                        >
                          <Trash2 className="h-4 w-4" />
                          <span className="hidden sm:inline">Remove</span>
                        </button>
                      </div>

                      <div className="flex items-center justify-between border-t border-hairline/70 pt-3">
                        <div className="inline-flex items-center border border-hairline bg-white">
                          <button
                            type="button"
                            disabled={busy || item.quantity <= 1}
                            onClick={() => void updateQuantity(item.id, item.quantity - 1)}
                            className="flex h-9 w-9 items-center justify-center hover:bg-alabaster disabled:opacity-35"
                            aria-label="Decrease quantity"
                          >
                            <Minus className="h-3.5 w-3.5" />
                          </button>
                          <span className="w-10 text-center text-xs font-medium">
                            {item.quantity}
                          </span>
                          <button
                            type="button"
                            disabled={busy || (!item.allow_backorder && item.quantity >= maxQty)}
                            onClick={() => void updateQuantity(item.id, item.quantity + 1)}
                            className="flex h-9 w-9 items-center justify-center hover:bg-alabaster disabled:opacity-35"
                            aria-label="Increase quantity"
                          >
                            <Plus className="h-3.5 w-3.5" />
                          </button>
                        </div>

                        <div className="text-right">
                          <p className="text-[10px] uppercase tracking-nav text-stone">
                            Item Subtotal
                          </p>
                          <p className="text-base font-medium text-obsidian">
                            {formatMoney(item.line_total_minor, cart.currency)}
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Order Summary + Coupon Form */}
          <aside className="h-fit space-y-6 border border-hairline bg-white p-6 lg:col-span-4">
            <h2 className="border-b border-hairline pb-4 text-xs font-medium uppercase tracking-nav text-obsidian">
              Order Summary
            </h2>

            {/* Coupon Input */}
            <div className="space-y-3 border-b border-hairline pb-5">
              <p className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-nav text-obsidian">
                <Tag className="h-3.5 w-3.5" />
                Promotional Code
              </p>

              {cart.applied_coupon ? (
                <div className="flex items-center justify-between border border-obsidian bg-alabaster px-3 py-2.5 text-xs">
                  <div>
                    <p className="font-medium uppercase tracking-nav text-obsidian">
                      {cart.applied_coupon.code}
                    </p>
                    <p className="text-[11px] text-stone">{cart.applied_coupon.title}</p>
                  </div>
                  <button
                    type="button"
                    disabled={couponBusy}
                    onClick={() => void handleRemoveCoupon()}
                    aria-label="Remove coupon"
                    className="inline-flex h-7 w-7 items-center justify-center text-stone hover:text-obsidian"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              ) : (
                <form onSubmit={handleApplyCoupon} className="flex gap-2">
                  <Input
                    value={couponInput}
                    onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                    placeholder="e.g. CIPHER10"
                    aria-label="Coupon code"
                    className="h-10 uppercase"
                  />
                  <Button
                    type="submit"
                    variant="outline"
                    disabled={couponBusy || !couponInput.trim()}
                  >
                    {couponBusy ? "..." : "Apply"}
                  </Button>
                </form>
              )}

              {couponError ? (
                <p className="text-xs text-destructive" role="alert">
                  {couponError}
                </p>
              ) : null}
              {cart.coupon_warning ? (
                <p className="text-xs text-destructive">{cart.coupon_warning}</p>
              ) : null}
              {couponSuccess ? <p className="text-xs text-obsidian">{couponSuccess}</p> : null}
            </div>

            {/* Totals calculated strictly by FastAPI */}
            <div className="space-y-3 text-sm">
              <div className="flex justify-between">
                <span className="text-stone">Order Subtotal</span>
                <span className="font-medium text-obsidian">
                  {formatMoney(cart.subtotal_minor, cart.currency)}
                </span>
              </div>

              <div className="flex justify-between">
                <span className="text-stone">Discount</span>
                <span className={cart.discount_minor > 0 ? "font-medium text-obsidian" : "text-stone"}>
                  {cart.discount_minor > 0
                    ? `−${formatMoney(cart.discount_minor, cart.currency)}`
                    : "—"}
                </span>
              </div>

              <div className="flex justify-between">
                <span className="text-stone">Shipping Estimate</span>
                <span className="text-obsidian">
                  {cart.shipping_minor === 0
                    ? "Complimentary"
                    : formatMoney(cart.shipping_minor, cart.currency)}
                </span>
              </div>

              <div className="flex justify-between border-t border-obsidian pt-4 text-base font-medium">
                <span className="uppercase tracking-nav text-obsidian">Total Amount</span>
                <span className="text-obsidian">
                  {formatMoney(cart.total_minor, cart.currency)}
                </span>
              </div>
              <p className="text-[11px] text-stone">
                All prices, discounts, and shipping estimates are verified live on our server.
              </p>
            </div>

            <div className="space-y-2.5 pt-2">
              <Button
                className="w-full"
                size="lg"
                disabled={!cart.can_checkout || checkingOut}
                onClick={handleProceedToCheckout}
              >
                {checkingOut ? "Validating Bag..." : "Proceed to Checkout"}
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
              <Link href="/categories" className="block">
                <Button variant="outline" className="w-full">
                  Continue Shopping
                </Button>
              </Link>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
