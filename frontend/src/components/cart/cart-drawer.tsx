"use client";

import { useEffect } from "react";
import Image from "next/image";
import Link from "next/link";
import { Minus, Plus, ShoppingBag, Trash2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/format";
import { useCartStore } from "@/stores/cart-store";

export function CartDrawer() {
  const { cart, isOpen, closeDrawer, loading, busyItemId, error, updateQuantity, removeItem, clearError } =
    useCartStore();

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeDrawer();
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [isOpen, closeDrawer]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label="Shopping bag"
    >
      <button
        type="button"
        aria-label="Close shopping bag"
        onClick={closeDrawer}
        className="absolute inset-0 bg-obsidian/45 backdrop-blur-[2px] transition-opacity"
      />

      <aside className="relative flex h-full w-full max-w-md flex-col border-l border-hairline bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-hairline px-6 py-5">
          <div className="flex items-center gap-2.5">
            <ShoppingBag className="h-4 w-4 text-obsidian" />
            <h2 className="text-xs font-medium uppercase tracking-nav text-obsidian">
              Shopping Bag ({cart.item_count})
            </h2>
          </div>
          <button
            type="button"
            onClick={closeDrawer}
            aria-label="Close shopping bag"
            className="inline-flex h-8 w-8 items-center justify-center text-obsidian transition-colors hover:bg-alabaster"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error ? (
          <div className="flex items-center justify-between border-b border-hairline bg-alabaster px-6 py-3 text-xs text-destructive">
            <span>{error}</span>
            <button type="button" onClick={clearError} className="underline">
              Dismiss
            </button>
          </div>
        ) : null}

        <div className="flex-1 overflow-y-auto px-6 py-6">
          {loading && cart.items.length === 0 ? (
            <div className="space-y-4">
              {[0, 1].map((idx) => (
                <div key={idx} className="flex gap-4 border-b border-hairline pb-4">
                  <div className="h-28 w-24 animate-pulse bg-secondary" />
                  <div className="flex-1 space-y-2 py-1">
                    <div className="h-3 w-3/4 animate-pulse bg-secondary" />
                    <div className="h-3 w-1/2 animate-pulse bg-secondary" />
                    <div className="h-3 w-1/4 animate-pulse bg-secondary" />
                  </div>
                </div>
              ))}
            </div>
          ) : cart.items.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <ShoppingBag className="mb-4 h-8 w-8 text-stone" strokeWidth={1.25} />
              <p className="font-display text-2xl text-obsidian">Your bag is empty</p>
              <p className="mt-2 max-w-xs text-sm text-stone">
                Explore our newest heavyweight T-shirts, tailored shirts, and raw selvedge denim.
              </p>
              <Link href="/collections/new-arrivals" onClick={closeDrawer} className="mt-6">
                <Button variant="outline">Shop New Arrivals</Button>
              </Link>
            </div>
          ) : (
            <ul className="divide-y divide-hairline">
              {cart.items.map((item) => {
                const isBusy = busyItemId === item.id;
                return (
                  <li key={item.id} className="flex gap-4 py-5 first:pt-0">
                    <Link
                      href={`/products/${item.product_slug}`}
                      onClick={closeDrawer}
                      className="relative h-28 w-24 shrink-0 overflow-hidden bg-alabaster"
                    >
                      {item.image_url ? (
                        <Image
                          src={item.image_url}
                          alt={item.product_name}
                          fill
                          sizes="96px"
                          className="object-cover"
                        />
                      ) : null}
                    </Link>

                    <div className="flex flex-1 flex-col justify-between">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <Link
                            href={`/products/${item.product_slug}`}
                            onClick={closeDrawer}
                            className="text-sm font-medium text-obsidian hover:underline"
                          >
                            {item.product_name}
                          </Link>
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void removeItem(item.id)}
                            aria-label={`Remove ${item.product_name}`}
                            className="text-stone transition-colors hover:text-obsidian disabled:opacity-40"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        <p className="mt-1 flex items-center gap-2 text-xs text-stone">
                          <span
                            className="inline-block h-2.5 w-2.5 border border-black/15"
                            style={{ backgroundColor: item.color_hex }}
                          />
                          <span>{item.color_name}</span>
                          <span>/</span>
                          <span>Size {item.size_code}</span>
                        </p>
                        {!item.is_available ? (
                          <p className="mt-1 text-xs text-destructive">
                            {item.unavailable_reason ?? `Only ${item.available_stock} left`}
                          </p>
                        ) : null}
                      </div>

                      <div className="mt-3 flex items-center justify-between">
                        <div className="inline-flex items-center border border-hairline">
                          <button
                            type="button"
                            disabled={isBusy || item.quantity <= 1}
                            onClick={() => void updateQuantity(item.id, item.quantity - 1)}
                            aria-label="Decrease quantity"
                            className="flex h-7 w-7 items-center justify-center text-obsidian transition-colors hover:bg-alabaster disabled:opacity-30"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                          <span className="w-8 text-center text-xs font-medium text-obsidian">
                            {item.quantity}
                          </span>
                          <button
                            type="button"
                            disabled={
                              isBusy ||
                              (!item.allow_backorder &&
                                item.quantity >= Math.min(20, item.available_stock))
                            }
                            onClick={() => void updateQuantity(item.id, item.quantity + 1)}
                            aria-label="Increase quantity"
                            className="flex h-7 w-7 items-center justify-center text-obsidian transition-colors hover:bg-alabaster disabled:opacity-30"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        </div>
                        <p className="text-sm font-medium text-obsidian">
                          {formatMoney(item.line_total_minor, cart.currency)}
                        </p>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {cart.items.length > 0 ? (
          <div className="space-y-3 border-t border-hairline bg-alabaster px-6 py-5">
            <div className="space-y-1.5 text-xs">
              <div className="flex justify-between">
                <span className="text-stone">Subtotal</span>
                <span className="text-obsidian">
                  {formatMoney(cart.subtotal_minor, cart.currency)}
                </span>
              </div>
              {cart.discount_minor > 0 ? (
                <div className="flex justify-between">
                  <span className="text-stone">
                    Discount ({cart.applied_coupon?.code})
                  </span>
                  <span className="font-medium text-obsidian">
                    −{formatMoney(cart.discount_minor, cart.currency)}
                  </span>
                </div>
              ) : null}
              <div className="flex justify-between">
                <span className="text-stone">Estimated Shipping</span>
                <span className="text-obsidian">
                  {cart.shipping_minor === 0
                    ? "Complimentary"
                    : formatMoney(cart.shipping_minor, cart.currency)}
                </span>
              </div>
              <div className="flex justify-between border-t border-hairline pt-2 text-sm font-medium">
                <span className="uppercase tracking-nav text-obsidian">Total</span>
                <span className="text-obsidian">
                  {formatMoney(cart.total_minor, cart.currency)}
                </span>
              </div>
            </div>

            <div className="grid gap-2 pt-1">
              <Link href="/checkout" onClick={closeDrawer}>
                <Button className="w-full">Proceed to Checkout</Button>
              </Link>
              <Link href="/cart" onClick={closeDrawer}>
                <Button variant="outline" className="w-full">
                  View Bag &amp; Apply Coupon
                </Button>
              </Link>
            </div>
          </div>
        ) : null}
      </aside>
    </div>
  );
}
