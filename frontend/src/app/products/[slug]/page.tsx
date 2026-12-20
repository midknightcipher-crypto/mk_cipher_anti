import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ProductDetailClient } from "@/components/catalog/product-detail-client";
import { SITE_CONFIG } from "@/lib/constants";
import { fetchProductDetailServer } from "@/lib/storefront-api";

export const dynamic = "force-dynamic";

interface ProductPageProps {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({ params }: ProductPageProps): Promise<Metadata> {
  const { slug } = await params;
  const product = await fetchProductDetailServer(slug);
  if (!product) {
    return { title: "Product Not Found" };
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
  const product = await fetchProductDetailServer(slug);

  if (!product) {
    notFound();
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
