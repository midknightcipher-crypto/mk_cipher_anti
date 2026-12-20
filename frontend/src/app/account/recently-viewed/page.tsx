"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Clock } from "lucide-react";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import { formatMoney } from "@/lib/format";
import type { ProductCard as ProductCardType } from "@/types/storefront";

export default function RecentlyViewedAccountPage() {
  const [items, setItems] = useState<ProductCardType[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void apiFetch<ProductCardType[]>("/recently-viewed?limit=12")
      .then(setItems)
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="aspect-[3/4] animate-pulse bg-neutral-200" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="border border-hairline bg-white p-6">
        <h2 className="font-display text-3xl font-normal text-obsidian">Recently Viewed</h2>
        <p className="mt-1 text-sm text-stone">
          Pieces you have browsed recently across your MIDKNIGHT CIPHER sessions.
        </p>
      </div>

      {items.length === 0 ? (
        <div className="border border-hairline bg-white p-12 text-center">
          <Clock className="mx-auto mb-3 h-8 w-8 text-stone" strokeWidth={1.3} />
          <p className="font-display text-2xl text-obsidian">No browsing history yet</p>
          <p className="mt-2 text-sm text-stone">
            Products you view will appear here automatically.
          </p>
          <Link href="/categories" className="mt-5 inline-block">
            <Button variant="outline">Browse Catalog</Button>
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-5 lg:grid-cols-3">
          {items.map((prod) => (
            <Link
              key={prod.id}
              href={`/products/${prod.slug}`}
              className="group flex flex-col border border-hairline bg-white transition-colors hover:border-obsidian"
            >
              <div className="relative aspect-[3/4] overflow-hidden bg-[#EFEFEB]">
                {prod.primary_image_url ? (
                  <Image
                    src={prod.primary_image_url}
                    alt={prod.name}
                    fill
                    sizes="(max-width: 768px) 50vw, 33vw"
                    className="object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                  />
                ) : null}
              </div>
              <div className="p-4 text-xs">
                <p className="font-medium text-obsidian">{prod.name}</p>
                <p className="mt-1 text-stone">
                  {formatMoney(prod.base_price_minor, prod.currency)}
                </p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
