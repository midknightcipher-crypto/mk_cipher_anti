"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Heart } from "lucide-react";

import { discountPercent, formatMoney } from "@/lib/format";
import { useWishlistStore } from "@/stores/wishlist-store";
import type { ProductCard as ProductCardType } from "@/types/storefront";

interface ProductCardProps {
  product: ProductCardType;
}

export function ProductCard({ product }: ProductCardProps) {
  const router = useRouter();
  const { hasProduct, toggleProduct, busyProductId } = useWishlistStore();
  const wishlisted = hasProduct(product.id);
  const busy = busyProductId === product.id;
  const discount = discountPercent(product.base_price_minor, product.compare_at_price_minor);

  const handleWishlist = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const outcome = await toggleProduct(product.id, product.default_variant_id);
    if (outcome === "auth_required") {
      router.push(`/login?next=${encodeURIComponent(`/products/${product.slug}`)}`);
    }
  };

  return (
    <article className="group flex flex-col">
      <div className="relative aspect-[3/4] w-full overflow-hidden bg-[#EFEFEB]">
        <Link href={`/products/${product.slug}`} className="block h-full w-full">
          {product.primary_image_url ? (
            <>
              <Image
                src={product.primary_image_url}
                alt={product.primary_image_alt ?? product.name}
                fill
                sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 25vw"
                className="object-cover transition-all duration-700 ease-out group-hover:scale-[1.03]"
              />
              {product.secondary_image_url ? (
                <Image
                  src={product.secondary_image_url}
                  alt={product.name}
                  fill
                  sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 25vw"
                  className="object-cover opacity-0 transition-opacity duration-500 ease-out group-hover:opacity-100"
                />
              ) : null}
            </>
          ) : (
            <div className="flex h-full w-full items-center justify-center text-[11px] uppercase tracking-nav text-stone">
              {product.category_name}
            </div>
          )}
        </Link>

        <div className="pointer-events-none absolute left-3 top-3 flex flex-col gap-1.5">
          {product.is_new_arrival ? (
            <span className="bg-white/95 px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.14em] text-obsidian">
              New
            </span>
          ) : null}
          {discount ? (
            <span className="bg-obsidian px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.14em] text-white">
              -{discount}%
            </span>
          ) : null}
        </div>

        <button
          type="button"
          onClick={handleWishlist}
          disabled={busy}
          aria-label={wishlisted ? `Remove ${product.name} from wishlist` : `Save ${product.name} to wishlist`}
          aria-pressed={wishlisted}
          className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center bg-white/90 text-obsidian backdrop-blur-sm transition-all hover:bg-white disabled:opacity-50"
        >
          <Heart
            className="h-4 w-4"
            strokeWidth={1.6}
            fill={wishlisted ? "#0A0A0A" : "none"}
          />
        </button>
      </div>

      <div className="mt-3.5 flex flex-1 flex-col gap-1">
        <p className="text-[10px] uppercase tracking-[0.14em] text-stone">
          {product.category_name}
        </p>
        <Link
          href={`/products/${product.slug}`}
          className="text-sm font-medium text-obsidian transition-colors hover:text-stone"
        >
          {product.name}
        </Link>

        <div className="mt-0.5 flex items-baseline gap-2 text-sm">
          <span className="font-medium text-obsidian">
            {formatMoney(product.base_price_minor, product.currency)}
          </span>
          {product.compare_at_price_minor && product.compare_at_price_minor > product.base_price_minor ? (
            <span className="text-xs text-stone line-through">
              {formatMoney(product.compare_at_price_minor, product.currency)}
            </span>
          ) : null}
        </div>

        {product.colors.length > 0 ? (
          <div className="mt-1.5 flex items-center gap-1.5" aria-label="Available colors">
            {product.colors.slice(0, 5).map((c) => (
              <span
                key={c.id}
                title={c.name}
                className="h-2.5 w-2.5 rounded-full border border-black/15"
                style={{ backgroundColor: c.hex_code }}
              />
            ))}
          </div>
        ) : null}
      </div>
    </article>
  );
}
