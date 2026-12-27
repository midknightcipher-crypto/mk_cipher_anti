import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ProductDetailClient } from "@/components/catalog/product-detail-client";
import { Button } from "@/components/ui/button";
import { SITE_CONFIG } from "@/lib/constants";
import { fetchProductDetailResult } from "@/lib/storefront-api";

export const dynamic = "force-dynamic";

interface ProductPageProps {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({ params }: ProductPageProps): Promise<Metadata> {
  const { slug } = await params;
  const { data: product, notFound: isMissing } = await fetchProductDetailResult(slug);
  if (!product) {
    return { title: isMissing ? "Product Not Found" : "Product Temporarily Unavailable" };
  }
  const title = product.seo_title ?? product.name;
  const description = product.seo_description ?? product.short_description ?? SITE_CONFIG.tagline;
  const primaryImage = product.images[0]?.secure_url;
  return {
    title,
    description,
    alternates: { canonical: `/products/${product.slug}` },
    openGraph: {
      type: "website",
      title: `${title} | ${SITE_CONFIG.name}`,
      description,
      url: `${SITE_CONFIG.siteUrl}/products/${product.slug}`,
      images: primaryImage ? [{ url: primaryImage, alt: product.name }] : undefined,
    },
  };
}

export default async function ProductDetailPage({ params }: ProductPageProps) {
  const { slug } = await params;
  const { data: product, notFound: isMissing, error } = await fetchProductDetailResult(slug);

  if (isMissing) {
    notFound();
  }

  if (error || !product) {
    return (
      <div className="container flex min-h-[60vh] flex-col items-center justify-center py-20 text-center">
        <p className="text-[11px] font-medium uppercase tracking-nav text-stone">
          Product Unavailable
        </p>
        <h1 className="mt-2 font-display text-4xl font-normal text-obsidian">
          Unable to load this piece right now
        </h1>
        <p className="mt-3 max-w-md text-sm text-stone">
          {error ?? "Please try again in a moment."}
        </p>
        <div className="mt-6 flex gap-3">
          <Link href={`/products/${slug}`}>
            <Button>Retry</Button>
          </Link>
          <Link href="/categories">
            <Button variant="outline">Browse Categories</Button>
          </Link>
        </div>
      </div>
    );
  }

  const inStock = product.variants.some((v) => v.available_stock > 0);
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    description: product.short_description ?? product.description ?? undefined,
    image: product.images.map((i) => i.secure_url),
    sku: product.variants[0]?.sku,
    brand: { "@type": "Brand", name: SITE_CONFIG.name },
    offers: {
      "@type": "Offer",
      url: `${SITE_CONFIG.siteUrl}/products/${product.slug}`,
      priceCurrency: product.currency,
      price: (product.base_price_minor / 100).toFixed(2),
      availability: inStock ? "https://schema.org/InStock" : "https://schema.org/OutOfStock",
    },
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <ProductDetailClient product={product} />
    </>
  );
}
