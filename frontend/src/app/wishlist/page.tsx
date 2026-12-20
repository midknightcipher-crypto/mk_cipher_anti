"use client";

import { useEffect } from "react";
import Image from "next/image";
import Link from "next/link";
import { AlertCircle, Heart, ShoppingBag, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/format";
import { useAuthStore } from "@/stores/auth-store";
import { useWishlistStore } from "@/stores/wishlist-store";

export default function WishlistPage() {
  const { user, initialized } = useAuthStore();
  const { data, loading, busyItemId, notice, error, fetchWishlist, removeItem, moveToCart, clearNotice } =
    useWishlistStore();

  useEffect(() => {
    if (user) {
      void fetchWishlist();
    }
  }, [user, fetchWishlist]);

  if (!initialized || (user && loading)) {
    return (
      <div className="container py-16">
        <div className="h-10 w-52 animate-pulse bg-neutral-200" />
        <div className="mt-8 grid grid-cols-2 gap-6 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="aspect-[3/4] animate-pulse bg-neutral-200" />
          ))}
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="container flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
        <Heart className="mb-4 h-9 w-9 text-stone" strokeWidth={1.25} />
        <h1 className="font-display text-4xl font-normal text-obsidian">Your Wishlist</h1>
        <p className="mt-3 max-w-md text-sm text-stone">
          Sign in to save your favorite T-shirts, shirts, and jeans across every device.
        </p>
        <div className="mt-8 flex gap-3">
          <Link href="/login?next=/wishlist">
            <Button>Sign In</Button>
          </Link>
          <Link href="/register">
            <Button variant="outline">Create Account</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container py-12 lg:py-16">
      <div className="mb-10 flex flex-col justify-between gap-4 border-b border-hairline pb-6 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-nav text-stone">Saved Pieces</p>
          <h1 className="mt-2 font-display text-4xl font-normal text-obsidian sm:text-5xl">
            Wishlist ({data.count})
          </h1>
        </div>
        <Link
          href="/categories"
          className="text-[11px] font-medium uppercase tracking-nav text-obsidian underline underline-offset-4 hover:opacity-65"
        >
          Continue Shopping
        </Link>
      </div>

      {notice ? (
        <div className="mb-6 flex items-center justify-between border border-obsidian bg-white px-4 py-3 text-xs text-obsidian">
          <span>{notice}</span>
          <button type="button" onClick={clearNotice} className="underline">
            Dismiss
          </button>
        </div>
      ) : null}

      {error ? (
        <div className="mb-6 flex items-center justify-between border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </span>
          <button type="button" onClick={clearNotice} className="underline">
            Dismiss
          </button>
        </div>
      ) : null}

      {data.items.length === 0 ? (
        <div className="border border-hairline bg-white px-6 py-20 text-center">
          <Heart className="mx-auto mb-4 h-8 w-8 text-stone" strokeWidth={1.25} />
          <p className="font-display text-3xl text-obsidian">Nothing saved yet</p>
          <p className="mx-auto mt-2 max-w-md text-sm text-stone">
            Tap the heart icon on any garment to keep it in your private edit.
          </p>
          <Link href="/collections/new-arrivals" className="mt-6 inline-block">
            <Button>Explore New Arrivals</Button>
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {data.items.map((item) => {
            const busy = busyItemId === item.id;
            const prod = item.product;
            return (
              <article
                key={item.id}
                className="flex flex-col border border-hairline bg-white"
              >
                <div className="relative aspect-[3/4] overflow-hidden bg-[#EFEFEB]">
                  <Link href={`/products/${prod.slug}`} className="block h-full w-full">
                    {prod.primary_image_url ? (
                      <Image
                        src={prod.primary_image_url}
                        alt={prod.name}
                        fill
                        sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 25vw"
                        className={`object-cover ${!item.is_available ? "opacity-55 grayscale" : ""}`}
                      />
                    ) : null}
                  </Link>
                  {!item.is_available ? (
                    <span className="absolute left-3 top-3 bg-obsidian px-2 py-0.5 text-[10px] font-medium uppercase tracking-nav text-white">
                      Unavailable
                    </span>
                  ) : null}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void removeItem(item.id)}
                    aria-label={`Remove ${prod.name} from wishlist`}
                    className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center bg-white/95 text-obsidian transition-colors hover:text-destructive disabled:opacity-40"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>

                <div className="flex flex-1 flex-col justify-between space-y-4 p-4">
                  <div className="space-y-1">
                    <p className="text-[10px] uppercase tracking-nav text-stone">
                      {prod.category_name}
                    </p>
                    <Link
                      href={`/products/${prod.slug}`}
                      className="block text-sm font-medium text-obsidian hover:underline"
                    >
                      {prod.name}
                    </Link>
                    <p className="text-sm font-medium text-obsidian">
                      {formatMoney(prod.base_price_minor, prod.currency)}
                    </p>
                    {item.selected_color_name || item.selected_size_code ? (
                      <p className="text-[11px] text-stone">
                        {[item.selected_color_name, item.selected_size_code]
                          .filter(Boolean)
                          .join(" / ")}
                      </p>
                    ) : null}
                    {!item.is_available ? (
                      <p className="pt-1 text-xs text-destructive">
                        {item.unavailable_reason ?? "Currently unavailable"}
                      </p>
                    ) : (
                      <p className="pt-1 text-[11px] text-stone">
                        {item.available_stock} in stock
                      </p>
                    )}
                  </div>

                  <div className="space-y-2">
                    <Button
                      size="sm"
                      className="w-full gap-1.5"
                      disabled={busy || !item.is_available}
                      onClick={() => void moveToCart(item.id, item.variant_id)}
                    >
                      <ShoppingBag className="h-3.5 w-3.5" />
                      {item.is_available ? "Move to Cart" : "Out of Stock"}
                    </Button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void removeItem(item.id)}
                      className="w-full py-1 text-[11px] uppercase tracking-nav text-stone hover:text-destructive"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
