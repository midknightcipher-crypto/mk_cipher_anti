"use client";

import { useEffect } from "react";
import Image from "next/image";
import Link from "next/link";
import { AlertCircle, Heart, ShoppingBag, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/format";
import { useWishlistStore } from "@/stores/wishlist-store";

export default function AccountWishlistPage() {
  const { data, loading, busyItemId, notice, error, fetchWishlist, removeItem, moveToCart, clearNotice } =
    useWishlistStore();

  useEffect(() => {
    void fetchWishlist();
  }, [fetchWishlist]);

  if (loading) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="aspect-[3/4] animate-pulse bg-neutral-200" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border border-hairline bg-white p-6">
        <div>
          <h2 className="font-display text-3xl font-normal text-obsidian">
            My Wishlist ({data.count})
          </h2>
          <p className="mt-1 text-sm text-stone">Saved pieces persisted to your account.</p>
        </div>
        <Link href="/categories" className="text-xs uppercase tracking-nav text-obsidian underline">
          Explore Catalog
        </Link>
      </div>

      {notice ? (
        <div className="flex items-center justify-between border border-obsidian bg-white px-4 py-3 text-xs text-obsidian">
          <span>{notice}</span>
          <button type="button" onClick={clearNotice} className="underline">
            Dismiss
          </button>
        </div>
      ) : null}
      {error ? (
        <div className="flex items-center gap-2 border border-destructive/40 bg-white px-4 py-3 text-xs text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      ) : null}

      {data.items.length === 0 ? (
        <div className="border border-hairline bg-white p-12 text-center">
          <Heart className="mx-auto mb-3 h-8 w-8 text-stone" strokeWidth={1.3} />
          <p className="font-display text-2xl text-obsidian">Your wishlist is empty</p>
          <p className="mt-2 text-sm text-stone">
            Tap the heart icon on any piece to save it here.
          </p>
          <Link href="/categories" className="mt-5 inline-block">
            <Button variant="outline">Browse Collection</Button>
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((item) => {
            const busy = busyItemId === item.id;
            const prod = item.product;
            return (
              <div key={item.id} className="flex flex-col border border-hairline bg-white">
                <Link
                  href={`/products/${prod.slug}`}
                  className="relative aspect-[3/4] overflow-hidden bg-[#EFEFEB]"
                >
                  {prod.primary_image_url ? (
                    <Image
                      src={prod.primary_image_url}
                      alt={prod.name}
                      fill
                      sizes="(max-width: 768px) 100vw, 33vw"
                      className="object-cover"
                    />
                  ) : null}
                </Link>
                <div className="flex flex-1 flex-col justify-between p-4 text-xs">
                  <div>
                    <Link
                      href={`/products/${prod.slug}`}
                      className="font-medium text-obsidian hover:underline"
                    >
                      {prod.name}
                    </Link>
                    <p className="mt-1 text-stone">
                      {formatMoney(prod.base_price_minor, prod.currency)}
                    </p>
                    {!item.is_available ? (
                      <p className="mt-1 text-[11px] text-destructive">Currently unavailable</p>
                    ) : null}
                  </div>
                  <div className="mt-4 flex gap-2">
                    <Button
                      size="sm"
                      disabled={busy || !item.is_available}
                      onClick={() => void moveToCart(item.id, item.variant_id)}
                      className="flex-1 gap-1.5"
                    >
                      <ShoppingBag className="h-3.5 w-3.5" />
                      Move to Bag
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busy}
                      onClick={() => void removeItem(item.id)}
                      aria-label={`Remove ${prod.name}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
